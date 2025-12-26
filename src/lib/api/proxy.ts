import { NextRequest, NextResponse } from 'next/server';
import { z } from 'zod';
import { apiRequest, API_BASE_URL } from './client';
import { checkUserRateLimit, checkIpRateLimit, checkGlobalRateLimit, getRateLimitHeaders } from './rate-limiter';
import { checkIdempotency, storeIdempotencyResult, extractIdempotencyKey } from './idempotency';
import { validateRequest, checkRequestSize, sanitizeBackendError } from './validation';
import { trackCost, checkCostLimit } from './cost-tracker';
import { canExecute, recordSuccess, recordFailure, getServiceName } from './circuit-breaker';
import { checkDedup, storeDedupResult } from './content-dedup';
import { createRequestLogger } from '../logger';
import { extractAuthFromRequest, type AuthContextWithReason } from '../auth';
import { validateParaphraseConfig } from './paraphrase-config';

const IS_DEVELOPMENT = process.env.NODE_ENV === 'development';
const PARAPHRASE_SERVICE_URL = process.env.PARAPHRASE_SERVICE_URL || '';

const FRONTEND_TO_LOCAL_MODE_MAP: Record<string, string> = {
  'fluency': 'fluent',
  'standard': 'standard',
  'formal': 'formal',
  'simple': 'simple',
  'creative': 'creative',
  'academic': 'academic',
  'humanize': 'humanize',
  'shorten': 'simple',
  'expand': 'creative',
};

function transformModeForLocalService(mode: string): string {
  return FRONTEND_TO_LOCAL_MODE_MAP[mode.toLowerCase()] || 'standard';
}

function isLocalParaphraseRequest(targetPath: string): boolean {
  return IS_DEVELOPMENT && 
         PARAPHRASE_SERVICE_URL && 
         (targetPath.includes('paraphraseV2') || targetPath.includes('paraphrase-for-tagging'));
}

export interface ProxyConfig {
  targetPath: string;
  timeout?: number;
  transformRequest?: (body: unknown) => unknown;
  transformResponse?: (data: unknown) => unknown;
  validationSchema?: z.ZodSchema;
  enableRateLimit?: boolean;
  enableIdempotency?: boolean;
  enableCostTracking?: boolean;
  enableContentDedup?: boolean;
  rateLimitConfig?: {
    userMaxRequests?: number;
    globalMaxRequests?: number;
    windowMs?: number;
  };
}

function extractUserId(authContext: AuthContextWithReason): string | null {
  if (!authContext.isAuthenticated || !authContext.user) return null;
  return authContext.user._id || null;
}

function extractClientIp(request: NextRequest): string {
  return request.headers.get('x-forwarded-for')?.split(',')[0]?.trim() 
    || request.headers.get('x-real-ip') 
    || 'unknown';
}

export async function proxyRequest(
  request: NextRequest,
  config: ProxyConfig
): Promise<NextResponse> {
  const requestId = crypto.randomUUID().slice(0, 8);
  const startTime = Date.now();
  const enableRateLimit = config.enableRateLimit !== false;
  const enableIdempotency = config.enableIdempotency !== false && request.method === 'POST';
  const enableContentDedup = config.enableContentDedup === true && request.method === 'POST';
  const serviceName = getServiceName(config.targetPath);
  const log = createRequestLogger(requestId, config.targetPath);

  try {
    if (!checkRequestSize(request.headers.get('content-length'))) {
      log.warn('request_rejected', { reason: 'payload_too_large' });
      return NextResponse.json(
        { success: false, error: 'Request too large', code: 'PAYLOAD_TOO_LARGE', request_id: requestId },
        { status: 413, headers: { 'X-Request-ID': requestId } }
      );
    }

    const isParaphraseRoute = config.targetPath.includes('paraphraseV2') || config.targetPath.includes('paraphrase-for-tagging');
    if (isParaphraseRoute && IS_DEVELOPMENT) {
      const paraphraseConfig = validateParaphraseConfig();
      if (!paraphraseConfig.isValid) {
        log.error('paraphrase_not_configured', {
          environment: paraphraseConfig.environment,
          errorMessage: paraphraseConfig.errorMessage,
        });
        return NextResponse.json(
          { 
            success: false, 
            error: 'Paraphrase service not configured in this environment', 
            code: 'SERVICE_NOT_CONFIGURED', 
            details: paraphraseConfig.errorMessage,
            request_id: requestId 
          },
          { status: 503, headers: { 'X-Request-ID': requestId } }
        );
      }
    }

    const authHeader = request.headers.get('Authorization');
    const authContext = extractAuthFromRequest(request);
    const userId = extractUserId(authContext);
    const clientIp = extractClientIp(request);
    
    if (authContext.isAuthenticated && authContext.user) {
      log.info('authenticated_request', { 
        userId: authContext.user._id, 
        email: authContext.user.email,
        package: authContext.user.package,
      });
    } else if (authContext.failureReason) {
      log.warn('auth_failure', {
        reason: authContext.failureReason,
        path: config.targetPath,
        circuitBreakerAffected: false,
        hasAuthHeader: !!authHeader,
      });
    }

    const canProceed = await canExecute(serviceName);
    if (!canProceed) {
      log.warn('circuit_breaker_open', { service: serviceName });
      return NextResponse.json(
        { success: false, error: 'Service temporarily unavailable', code: 'CIRCUIT_OPEN', request_id: requestId },
        { status: 503, headers: { 'X-Request-ID': requestId } }
      );
    }

    if (enableRateLimit) {
      const userRateLimitConfig = config.rateLimitConfig?.userMaxRequests 
        ? { maxRequests: config.rateLimitConfig.userMaxRequests, windowMs: config.rateLimitConfig.windowMs }
        : { maxRequests: 20 };
      const globalRateLimitConfig = config.rateLimitConfig?.globalMaxRequests
        ? { maxRequests: config.rateLimitConfig.globalMaxRequests, windowMs: config.rateLimitConfig.windowMs }
        : undefined;
        
      const rateLimitCheck = userId 
        ? await checkUserRateLimit(userId, userRateLimitConfig)
        : await checkIpRateLimit(clientIp);

      if (!rateLimitCheck.allowed) {
        log.warn('rate_limited', { userId, clientIp });
        return NextResponse.json(
          { success: false, error: 'Rate limit exceeded', code: 'RATE_LIMITED', request_id: requestId },
          { status: 429, headers: { 'X-Request-ID': requestId, ...getRateLimitHeaders(rateLimitCheck) } }
        );
      }

      const globalCheck = await checkGlobalRateLimit(config.targetPath, globalRateLimitConfig);
      if (!globalCheck.allowed) {
        log.warn('global_rate_limited', { path: config.targetPath });
        return NextResponse.json(
          { success: false, error: 'Service busy. Please try again.', code: 'SERVICE_BUSY', request_id: requestId },
          { status: 503, headers: { 'X-Request-ID': requestId, ...getRateLimitHeaders(globalCheck) } }
        );
      }
    }
    
    const enableCostTracking = config.enableCostTracking !== false;
    if (enableCostTracking) {
      const costCheck = await checkCostLimit(userId || undefined);
      if (!costCheck.allowed) {
        log.warn('cost_limit_exceeded', { userId });
        return NextResponse.json(
          { success: false, error: 'Daily limit reached. Please try again tomorrow.', code: 'COST_LIMIT', request_id: requestId },
          { status: 429, headers: { 'X-Request-ID': requestId } }
        );
      }
    }

    const idempotencyKey = enableIdempotency ? extractIdempotencyKey(request.headers) : null;
    if (idempotencyKey) {
      const idempotencyCheck = await checkIdempotency(idempotencyKey, userId || undefined);
      if (idempotencyCheck.isDuplicate && idempotencyCheck.cachedResponse) {
        log.info('idempotency_hit', { idempotencyKey });
        return NextResponse.json(idempotencyCheck.cachedResponse.data, {
          status: idempotencyCheck.cachedResponse.status,
          headers: { 'X-Request-ID': requestId, 'X-Idempotent-Replay': 'true' },
        });
      }
    }

    const contentType = request.headers.get('Content-Type') || 'application/json';
    let body: unknown = null;
    let parsedBody: { text?: string; mode?: string } | null = null;
    
    if (request.method !== 'GET' && request.method !== 'HEAD') {
      try {
        body = await request.json();
        parsedBody = body as { text?: string; mode?: string };
        
        if (config.validationSchema) {
          const validation = validateRequest(config.validationSchema, body);
          if (!validation.success) {
            log.warn('validation_failed', { errors: validation.errors });
            return NextResponse.json(
              { success: false, error: 'Validation failed', code: 'VALIDATION_ERROR', details: validation.errors, request_id: requestId },
              { status: 400, headers: { 'X-Request-ID': requestId } }
            );
          }
          body = validation.data;
          parsedBody = body as { text?: string; mode?: string };
        }
        if (config.transformRequest) {
          body = config.transformRequest(body);
        }
        
        if (isLocalParaphraseRequest(config.targetPath) && parsedBody?.mode) {
          const transformedMode = transformModeForLocalService(parsedBody.mode);
          log.debug('mode_transformed', { originalMode: parsedBody.mode, transformedMode });
          
          const frontendBody = body as Record<string, unknown>;
          body = { 
            ...frontendBody, 
            mode: transformedMode,
            socket_id: frontendBody.socketId || null,
            event_id: frontendBody.eventId || null,
          };
          parsedBody = body as { text?: string; mode?: string };
        }
      } catch {
        body = null;
      }
    }

    const frontendBodyForDedup = body as Record<string, unknown> | null;
    const hasStreamingRequest = !!(frontendBodyForDedup?.socket_id || frontendBodyForDedup?.socketId);
    
    if (enableContentDedup && parsedBody?.text && !hasStreamingRequest) {
      const dedupCheck = await checkDedup(
        parsedBody.text,
        parsedBody.mode || 'default',
        userId || undefined,
        requestId
      );
      
      if (dedupCheck.isDuplicate && dedupCheck.cachedResponse) {
        const duration = Date.now() - startTime;
        log.info('dedup_cache_hit', { contentHash: dedupCheck.contentHash, durationMs: duration });
        return NextResponse.json(dedupCheck.cachedResponse, {
          headers: { 'X-Request-ID': requestId, 'X-Response-Time': `${duration}ms`, 'X-Dedup-Hit': 'true' },
        });
      }
    } else if (hasStreamingRequest) {
      log.debug('dedup_skipped_streaming', { reason: 'streaming request with socket_id' });
    }

    const headers: Record<string, string> = {
      'Content-Type': contentType,
      'X-Request-ID': requestId,
    };
    if (authHeader) {
      headers['Authorization'] = authHeader;
    }

    const incomingUrl = new URL(request.url);
    const queryString = incomingUrl.search;
    let fullTargetPath = config.targetPath;
    if (queryString && !config.targetPath.includes('?')) {
      fullTargetPath = config.targetPath + queryString;
    } else if (queryString && config.targetPath.includes('?')) {
      fullTargetPath = config.targetPath + '&' + queryString.slice(1);
    }

    log.debug('upstream_request_start', { method: request.method, path: fullTargetPath, service: serviceName });

    const response = await apiRequest(
      fullTargetPath,
      { method: request.method, headers, body: body ? JSON.stringify(body) : undefined },
      { timeout: config.timeout || 30000 }
    );

    const duration = Date.now() - startTime;

    if (!response.success) {
      const errorStatus = response.error?.status || 500;
      const isServerError = errorStatus >= 500 || response.error?.code === 'TIMEOUT' || response.error?.code === 'REQUEST_FAILED';
      
      if (isServerError) {
        await recordFailure(serviceName, {}, requestId);
      }
      
      const sanitizedError = sanitizeBackendError(response.error || {});
      log.error('upstream_request_failed', { 
        service: serviceName, 
        durationMs: duration, 
        errorCode: response.error?.code,
        status: errorStatus,
        circuitBreakerAffected: isServerError,
      });
      
      const errorResponse = {
        success: false,
        error: sanitizedError,
        code: response.error?.code || 'PROXY_ERROR',
        request_id: requestId,
      };

      if (idempotencyKey) {
        await storeIdempotencyResult(idempotencyKey, response.error?.status || 500, errorResponse, userId || undefined);
      }

      return NextResponse.json(errorResponse, { 
        status: response.error?.status || 500,
        headers: { 'X-Request-ID': requestId, 'X-Response-Time': `${duration}ms` },
      });
    }

    await recordSuccess(serviceName, requestId);

    let data = response.data;
    if (config.transformResponse) {
      data = config.transformResponse(data);
    }

    if (idempotencyKey) {
      await storeIdempotencyResult(idempotencyKey, 200, data, userId || undefined);
    }
    
    if (enableContentDedup && parsedBody?.text) {
      const contentHash = (await checkDedup(parsedBody.text, parsedBody.mode || 'default', userId || undefined)).contentHash;
      await storeDedupResult(contentHash, data, requestId);
    }
    
    if (enableCostTracking) {
      await trackCost(config.targetPath, userId || undefined);
    }

    log.info('upstream_request_success', { service: serviceName, durationMs: duration, userId });

    return NextResponse.json(data, {
      headers: { 'X-Request-ID': requestId, 'X-Response-Time': `${duration}ms` },
    });
  } catch (error) {
    const duration = Date.now() - startTime;
    log.error('proxy_error', { 
      service: serviceName, 
      durationMs: duration, 
      errorMessage: error instanceof Error ? error.message : String(error) 
    });

    return NextResponse.json(
      { success: false, error: 'Service temporarily unavailable', code: 'INTERNAL_ERROR', request_id: requestId },
      { status: 500, headers: { 'X-Request-ID': requestId, 'X-Response-Time': `${duration}ms` } }
    );
  }
}

export { API_BASE_URL };

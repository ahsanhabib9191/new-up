import redis from '../../../lib/db/redis';

export interface RateLimitConfig {
  windowMs: number;
  maxRequests: number;
  keyPrefix: string;
}

export interface RateLimitResult {
  allowed: boolean;
  remaining: number;
  resetAt: number;
  retryAfter?: number;
}

const DEFAULT_USER_LIMIT: RateLimitConfig = {
  windowMs: 60 * 1000,
  maxRequests: 30,
  keyPrefix: 'rl:user:',
};

const DEFAULT_GLOBAL_LIMIT: RateLimitConfig = {
  windowMs: 60 * 1000,
  maxRequests: 1000,
  keyPrefix: 'rl:global:',
};

const DEFAULT_IP_LIMIT: RateLimitConfig = {
  windowMs: 60 * 1000,
  maxRequests: 60,
  keyPrefix: 'rl:ip:',
};

async function checkRateLimit(
  identifier: string,
  config: RateLimitConfig
): Promise<RateLimitResult> {
  const key = `${config.keyPrefix}${identifier}`;
  const now = Date.now();
  const windowStart = now - config.windowMs;

  try {
    await redis.zremrangebyscore(key, 0, windowStart);
    const requestCount = await redis.zcard(key);

    if (requestCount >= config.maxRequests) {
      const oldestRequest = await redis.zrange(key, 0, 0, 'WITHSCORES');
      const resetAt = oldestRequest.length >= 2 
        ? parseInt(oldestRequest[1]) + config.windowMs 
        : now + config.windowMs;
      
      return {
        allowed: false,
        remaining: 0,
        resetAt,
        retryAfter: Math.ceil((resetAt - now) / 1000),
      };
    }

    await redis.zadd(key, now, `${now}:${Math.random()}`);
    await redis.pexpire(key, config.windowMs);

    return {
      allowed: true,
      remaining: config.maxRequests - requestCount - 1,
      resetAt: now + config.windowMs,
    };
  } catch (error) {
    console.error('[RateLimiter] Redis error, allowing request:', error);
    return {
      allowed: true,
      remaining: config.maxRequests,
      resetAt: now + config.windowMs,
    };
  }
}

export async function checkUserRateLimit(
  userId: string,
  config: Partial<RateLimitConfig> = {}
): Promise<RateLimitResult> {
  return checkRateLimit(userId, { ...DEFAULT_USER_LIMIT, ...config });
}

export async function checkIpRateLimit(
  ip: string,
  config: Partial<RateLimitConfig> = {}
): Promise<RateLimitResult> {
  return checkRateLimit(ip, { ...DEFAULT_IP_LIMIT, ...config });
}

export async function checkGlobalRateLimit(
  endpoint: string,
  config: Partial<RateLimitConfig> = {}
): Promise<RateLimitResult> {
  return checkRateLimit(endpoint, { ...DEFAULT_GLOBAL_LIMIT, ...config });
}

export function getRateLimitHeaders(result: RateLimitResult): Record<string, string> {
  const headers: Record<string, string> = {
    'X-RateLimit-Remaining': String(result.remaining),
    'X-RateLimit-Reset': String(Math.ceil(result.resetAt / 1000)),
  };

  if (!result.allowed && result.retryAfter) {
    headers['Retry-After'] = String(result.retryAfter);
  }

  return headers;
}

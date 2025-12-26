import { recordRetry } from './retry-budget';
import { logServiceCall } from '../logger';

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL || 'https://prod-api.shothik.ai';
const PARAPHRASE_SERVICE_URL = process.env.PARAPHRASE_SERVICE_URL || '';
const IS_DEVELOPMENT = process.env.NODE_ENV === 'development';

export interface ApiClientConfig {
  baseUrl: string;
  timeout: number;
  retryAttempts: number;
  retryDelay: number;
}

export const defaultConfig: ApiClientConfig = {
  baseUrl: API_BASE_URL,
  timeout: 30000,
  retryAttempts: 3,
  retryDelay: 1000,
};

export interface ApiResponse<T = unknown> {
  data?: T;
  error?: {
    code: string;
    message: string;
    status: number;
  };
  success: boolean;
}

async function sleep(ms: number): Promise<void> {
  return new Promise(resolve => setTimeout(resolve, ms));
}

interface ServiceRouting {
  serviceName: string;
  baseUrl: string;
  transformedEndpoint: string;
}

function getServiceRouting(endpoint: string): ServiceRouting {
  const isParaphraseEndpoint = endpoint.includes('paraphraseV2') || endpoint.includes('paraphrase-for-tagging');
  
  if (isParaphraseEndpoint && IS_DEVELOPMENT && PARAPHRASE_SERVICE_URL) {
    let transformedEndpoint = endpoint;
    if (endpoint.includes('paraphraseV2')) {
      transformedEndpoint = endpoint.replace('/api/paraphraseV2', '/api/v1/paraphrase');
    } else if (endpoint.includes('paraphrase-for-tagging')) {
      transformedEndpoint = endpoint.replace('/api/paraphrase-for-tagging', '/api/v1/paraphrase');
    }
    
    return {
      serviceName: 'paraphrase-local',
      baseUrl: PARAPHRASE_SERVICE_URL,
      transformedEndpoint,
    };
  }
  
  if (isParaphraseEndpoint) {
    return {
      serviceName: 'prod-api-paraphrase',
      baseUrl: API_BASE_URL,
      transformedEndpoint: endpoint,
    };
  }
  
  if (endpoint.includes('humanizerV5')) {
    return {
      serviceName: 'prod-api-humanizer',
      baseUrl: API_BASE_URL,
      transformedEndpoint: endpoint,
    };
  }
  
  if (endpoint.includes('detector')) {
    return {
      serviceName: 'prod-api-detector',
      baseUrl: API_BASE_URL,
      transformedEndpoint: endpoint,
    };
  }
  
  return {
    serviceName: 'prod-api-default',
    baseUrl: API_BASE_URL,
    transformedEndpoint: endpoint,
  };
}

function getServiceNameFromEndpoint(endpoint: string): string {
  return getServiceRouting(endpoint).serviceName;
}

export async function apiRequest<T = unknown>(
  endpoint: string,
  options: RequestInit = {},
  config: Partial<ApiClientConfig> = {}
): Promise<ApiResponse<T>> {
  const mergedConfig = { ...defaultConfig, ...config };
  const routing = getServiceRouting(endpoint);
  const serviceName = routing.serviceName;
  const requestId = options.headers && typeof options.headers === 'object' 
    ? (options.headers as Record<string, string>)['X-Request-ID'] 
    : undefined;

  const effectiveBaseUrl = routing.baseUrl || mergedConfig.baseUrl;
  const effectiveEndpoint = routing.transformedEndpoint;
  const url = `${effectiveBaseUrl}${effectiveEndpoint}`;
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), mergedConfig.timeout);

  let lastError: Error | null = null;

  for (let attempt = 1; attempt <= mergedConfig.retryAttempts; attempt++) {
    try {
      const response = await fetch(url, {
        ...options,
        signal: controller.signal,
        headers: {
          'Content-Type': 'application/json',
          ...options.headers,
        },
      });

      clearTimeout(timeoutId);

      if (!response.ok) {
        if (response.status >= 500) {
          throw new Error(`Server error: ${response.status}`);
        }

        const errorData = await response.json().catch(() => ({}));
        
        logServiceCall(serviceName, 'request_failed', {
          requestId,
          success: false,
          errorCode: errorData.code || 'API_ERROR',
          status: response.status,
        });
        
        return {
          success: false,
          error: {
            code: errorData.code || 'API_ERROR',
            message: errorData.message || response.statusText,
            status: response.status,
          },
        };
      }

      const data = await response.json();

      logServiceCall(serviceName, 'request_success', {
        requestId,
        success: true,
      });

      return {
        success: true,
        data: data as T,
      };
    } catch (error) {
      lastError = error as Error;
      
      if ((error as Error).name === 'AbortError') {
        logServiceCall(serviceName, 'request_timeout', {
          requestId,
          success: false,
          errorCode: 'TIMEOUT',
        });
        
        return {
          success: false,
          error: {
            code: 'TIMEOUT',
            message: 'Request timed out. Please try again.',
            status: 408,
          },
        };
      }

      if (attempt < mergedConfig.retryAttempts) {
        const retryResult = await recordRetry(serviceName, 100, requestId);
        
        if (!retryResult.allowed) {
          logServiceCall(serviceName, 'retry_budget_exhausted', {
            requestId,
            success: false,
            errorCode: 'RETRY_BUDGET_EXHAUSTED',
          });
          
          break;
        }

        const delay = mergedConfig.retryDelay * Math.pow(2, attempt - 1);
        const jitter = Math.random() * 1000;
        await sleep(delay + jitter);
        continue;
      }
    }
  }

  clearTimeout(timeoutId);

  logServiceCall(serviceName, 'request_failed_after_retries', {
    requestId,
    success: false,
    errorCode: 'REQUEST_FAILED',
    errorMessage: lastError?.message,
  });

  return {
    success: false,
    error: {
      code: 'REQUEST_FAILED',
      message: lastError?.message || 'Request failed after retries',
      status: 500,
    },
  };
}

export function getCircuitBreakerStates(): Record<string, string> {
  return {};
}

export { API_BASE_URL, getServiceRouting };

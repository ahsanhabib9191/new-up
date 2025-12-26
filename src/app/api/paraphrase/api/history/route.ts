import { NextRequest } from 'next/server';
import { proxyRequest } from '@/lib/api/proxy';
import { handleHistoryGet, shouldUseLocalHandler } from '@/lib/api/local-handlers';

export async function GET(request: NextRequest) {
  if (shouldUseLocalHandler()) {
    return handleHistoryGet(request);
  }
  
  return proxyRequest(request, {
    targetPath: '/api/history',
    timeout: 10000,
    enableRateLimit: true,
    enableIdempotency: false,
    enableCostTracking: false,
    rateLimitConfig: {
      userMaxRequests: 60,
    },
  });
}

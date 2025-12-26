import { NextRequest } from 'next/server';
import { proxyRequest } from '@/lib/api/proxy';
import { customModeSchema } from '@/lib/api/validation';
import { handleCustomModesGet, handleCustomModesPost, shouldUseLocalHandler } from '@/lib/api/local-handlers';

export async function GET(request: NextRequest) {
  if (shouldUseLocalHandler()) {
    return handleCustomModesGet(request);
  }
  
  return proxyRequest(request, {
    targetPath: '/api/modes/custom-modes',
    timeout: 10000,
    enableRateLimit: true,
    enableIdempotency: false,
    enableCostTracking: false,
  });
}

export async function POST(request: NextRequest) {
  if (shouldUseLocalHandler()) {
    return handleCustomModesPost(request);
  }
  
  return proxyRequest(request, {
    targetPath: '/api/modes/custom-modes',
    timeout: 10000,
    validationSchema: customModeSchema,
    enableRateLimit: true,
    enableIdempotency: true,
    enableCostTracking: false,
  });
}

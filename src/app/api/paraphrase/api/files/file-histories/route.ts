import { NextRequest } from 'next/server';
import { proxyRequest } from '@/lib/api/proxy';
import { handleFileHistoriesGet, shouldUseLocalHandler } from '@/lib/api/local-handlers';

export async function GET(request: NextRequest) {
  if (shouldUseLocalHandler()) {
    return handleFileHistoriesGet(request);
  }
  
  return proxyRequest(request, {
    targetPath: '/api/files/file-histories',
    timeout: 10000,
    enableRateLimit: true,
    enableIdempotency: false,
    enableCostTracking: false,
  });
}

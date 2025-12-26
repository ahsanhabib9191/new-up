import { NextRequest } from 'next/server';
import { proxyRequest } from '@/lib/api/proxy';
import { handleAutoFreezeTermsGet, shouldUseLocalHandler } from '@/lib/api/local-handlers';

export async function GET(request: NextRequest) {
  if (shouldUseLocalHandler()) {
    return handleAutoFreezeTermsGet(request);
  }
  
  return proxyRequest(request, {
    targetPath: '/api/auto-freeze/disabled-terms',
    timeout: 10000,
  });
}

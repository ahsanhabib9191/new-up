import { NextRequest } from 'next/server';
import { proxyRequest } from '@/lib/api/proxy';

export async function POST(request: NextRequest) {
  return proxyRequest(request, {
    targetPath: '/api/auto-freeze/disable',
    timeout: 10000,
  });
}

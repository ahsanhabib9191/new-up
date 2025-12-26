import { NextRequest } from 'next/server';
import { proxyRequest } from '@/lib/api/proxy';
import { humanizerSchema } from '@/lib/api/validation';

export async function POST(request: NextRequest) {
  return proxyRequest(request, {
    targetPath: '/api/humanizerV5',
    timeout: 60000,
    validationSchema: humanizerSchema,
    enableRateLimit: true,
    enableIdempotency: true,
    enableCostTracking: true,
    enableContentDedup: true,
  });
}

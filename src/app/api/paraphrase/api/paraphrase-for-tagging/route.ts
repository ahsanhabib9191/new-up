import { NextRequest } from 'next/server';
import { proxyRequest } from '@/lib/api/proxy';
import { taggingSchema } from '@/lib/api/validation';

export async function POST(request: NextRequest) {
  return proxyRequest(request, {
    targetPath: '/api/paraphrase-for-tagging',
    timeout: 60000,
    validationSchema: taggingSchema,
    enableRateLimit: true,
    enableIdempotency: true,
    enableCostTracking: true,
    enableContentDedup: true,
  });
}

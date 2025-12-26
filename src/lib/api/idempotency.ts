import redis from '../../../lib/db/redis';

export interface IdempotencyResult {
  isDuplicate: boolean;
  cachedResponse?: {
    status: number;
    data: unknown;
  };
}

const IDEMPOTENCY_TTL = 24 * 60 * 60;
const KEY_PREFIX = 'idem:';

export async function checkIdempotency(
  idempotencyKey: string,
  userId?: string
): Promise<IdempotencyResult> {
  if (!idempotencyKey) {
    return { isDuplicate: false };
  }

  const fullKey = userId 
    ? `${KEY_PREFIX}${userId}:${idempotencyKey}` 
    : `${KEY_PREFIX}${idempotencyKey}`;

  try {
    const cached = await redis.get(fullKey);
    
    if (cached) {
      try {
        const parsed = JSON.parse(cached);
        return {
          isDuplicate: true,
          cachedResponse: parsed,
        };
      } catch {
        return { isDuplicate: true };
      }
    }

    return { isDuplicate: false };
  } catch (error) {
    console.error('[Idempotency] Redis error:', error);
    return { isDuplicate: false };
  }
}

export async function storeIdempotencyResult(
  idempotencyKey: string,
  status: number,
  data: unknown,
  userId?: string
): Promise<void> {
  if (!idempotencyKey) return;

  const fullKey = userId 
    ? `${KEY_PREFIX}${userId}:${idempotencyKey}` 
    : `${KEY_PREFIX}${idempotencyKey}`;

  try {
    await redis.setex(
      fullKey,
      IDEMPOTENCY_TTL,
      JSON.stringify({ status, data })
    );
  } catch (error) {
    console.error('[Idempotency] Failed to store result:', error);
  }
}

export function extractIdempotencyKey(headers: Headers): string | null {
  return headers.get('X-Idempotency-Key') || headers.get('x-idempotency-key');
}

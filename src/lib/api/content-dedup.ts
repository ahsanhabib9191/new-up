import redis from '../../../lib/db/redis';
import { logDedup } from '../logger';
import crypto from 'crypto';

const REDIS_PREFIX = 'dedup:';
const DEFAULT_TTL_SECONDS = 3600;

interface DedupEntry {
  response: unknown;
  timestamp: number;
  requestId: string;
}

function computeContentHash(text: string, mode: string, userId?: string): string {
  const input = `${text}|${mode}|${userId || 'anonymous'}`;
  return crypto.createHash('sha256').update(input).digest('hex').slice(0, 32);
}

export async function checkDedup(
  text: string,
  mode: string,
  userId?: string,
  requestId?: string
): Promise<{ isDuplicate: boolean; cachedResponse?: unknown; contentHash: string }> {
  const contentHash = computeContentHash(text, mode, userId);
  const key = `${REDIS_PREFIX}${contentHash}`;

  try {
    const cached = await redis.get(key);

    if (cached) {
      const entry: DedupEntry = JSON.parse(cached);
      logDedup(true, { contentHash, requestId, userId, originalRequestId: entry.requestId });

      return {
        isDuplicate: true,
        cachedResponse: entry.response,
        contentHash,
      };
    }

    logDedup(false, { contentHash, requestId, userId });

    return {
      isDuplicate: false,
      contentHash,
    };
  } catch (error) {
    logDedup(false, { contentHash, requestId, userId, errorMessage: String(error) });

    return {
      isDuplicate: false,
      contentHash,
    };
  }
}

export async function storeDedupResult(
  contentHash: string,
  response: unknown,
  requestId: string,
  ttlSeconds: number = DEFAULT_TTL_SECONDS
): Promise<void> {
  const key = `${REDIS_PREFIX}${contentHash}`;

  try {
    const entry: DedupEntry = {
      response,
      timestamp: Date.now(),
      requestId,
    };

    await redis.setex(key, ttlSeconds, JSON.stringify(entry));
  } catch (error) {
    console.error('[ContentDedup] Failed to store result:', error);
  }
}

export async function invalidateDedup(
  text: string,
  mode: string,
  userId?: string
): Promise<void> {
  const contentHash = computeContentHash(text, mode, userId);
  const key = `${REDIS_PREFIX}${contentHash}`;

  try {
    await redis.del(key);
  } catch (error) {
    console.error('[ContentDedup] Failed to invalidate:', error);
  }
}

export { computeContentHash };

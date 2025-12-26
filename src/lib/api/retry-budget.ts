import redis from '../../../lib/db/redis';
import { logRetryBudget } from '../logger';
import { forceOpen } from './circuit-breaker';

const REDIS_PREFIX = 'retry:';
const DEFAULT_MAX_RETRIES_PER_MINUTE = 100;
const WINDOW_TTL_SECONDS = 120;

function getCurrentWindowKey(serviceName: string): string {
  const now = new Date();
  const minute = now.toISOString().slice(0, 16).replace(/[-:T]/g, '');
  return `${REDIS_PREFIX}${serviceName}:${minute}`;
}

export async function canRetry(
  serviceName: string,
  maxRetriesPerMinute: number = DEFAULT_MAX_RETRIES_PER_MINUTE,
  requestId?: string
): Promise<boolean> {
  const key = getCurrentWindowKey(serviceName);

  try {
    const countStr = await redis.get(key);
    const currentCount = parseInt(countStr || '0', 10);

    if (currentCount >= maxRetriesPerMinute) {
      logRetryBudget(serviceName, {
        currentCount,
        maxCount: maxRetriesPerMinute,
        exhausted: true,
        requestId,
      });
      return false;
    }

    return true;
  } catch (error) {
    logRetryBudget(serviceName, {
      requestId,
      errorMessage: String(error),
    });
    return true;
  }
}

export async function recordRetry(
  serviceName: string,
  maxRetriesPerMinute: number = DEFAULT_MAX_RETRIES_PER_MINUTE,
  requestId?: string
): Promise<{ allowed: boolean; currentCount: number }> {
  const key = getCurrentWindowKey(serviceName);

  try {
    const newCount = await redis.incr(key);
    await redis.expire(key, WINDOW_TTL_SECONDS);

    const exhausted = newCount >= maxRetriesPerMinute;

    logRetryBudget(serviceName, {
      currentCount: newCount,
      maxCount: maxRetriesPerMinute,
      exhausted,
      requestId,
    });

    if (exhausted) {
      await forceOpen(serviceName, requestId);
    }

    return { allowed: !exhausted, currentCount: newCount };
  } catch (error) {
    logRetryBudget(serviceName, {
      requestId,
      errorMessage: String(error),
    });
    return { allowed: true, currentCount: 0 };
  }
}

export async function getRetryBudgetStatus(
  serviceName: string
): Promise<{ currentCount: number; maxCount: number; remaining: number }> {
  const key = getCurrentWindowKey(serviceName);

  try {
    const countStr = await redis.get(key);
    const currentCount = parseInt(countStr || '0', 10);

    return {
      currentCount,
      maxCount: DEFAULT_MAX_RETRIES_PER_MINUTE,
      remaining: Math.max(0, DEFAULT_MAX_RETRIES_PER_MINUTE - currentCount),
    };
  } catch {
    return {
      currentCount: 0,
      maxCount: DEFAULT_MAX_RETRIES_PER_MINUTE,
      remaining: DEFAULT_MAX_RETRIES_PER_MINUTE,
    };
  }
}

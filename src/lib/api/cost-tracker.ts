import redis from '../../../lib/db/redis';

const COST_PREFIX = 'cost:';
const DAILY_KEY_FORMAT = 'YYYYMMDD';

interface CostEntry {
  endpoint: string;
  userId?: string;
  tokens?: number;
  estimatedCost: number;
  timestamp: number;
}

interface CostSummary {
  totalCost: number;
  requestCount: number;
  byEndpoint: Record<string, { count: number; cost: number }>;
  byUser: Record<string, { count: number; cost: number }>;
}

const COST_PER_REQUEST: Record<string, number> = {
  '/api/paraphraseV2': 0.002,
  '/api/humanizerV5': 0.003,
  '/api/paraphrase-for-tagging': 0.001,
  default: 0.001,
};

const DAILY_COST_LIMIT = parseFloat(process.env.DAILY_COST_LIMIT || '100');
const COST_ALERT_THRESHOLD = 0.8;

function getDailyKey(): string {
  const now = new Date();
  const dateStr = now.toISOString().slice(0, 10).replace(/-/g, '');
  return `${COST_PREFIX}daily:${dateStr}`;
}

function getUserDailyKey(userId: string): string {
  const now = new Date();
  const dateStr = now.toISOString().slice(0, 10).replace(/-/g, '');
  return `${COST_PREFIX}user:${userId}:${dateStr}`;
}

export async function trackCost(
  endpoint: string,
  userId?: string,
  tokens?: number
): Promise<void> {
  const estimatedCost = COST_PER_REQUEST[endpoint] || COST_PER_REQUEST.default;
  const dailyKey = getDailyKey();

  try {
    await redis.incrbyfloat(dailyKey, estimatedCost);
    await redis.expire(dailyKey, 86400 * 2);

    if (userId) {
      const userKey = getUserDailyKey(userId);
      await redis.incrbyfloat(userKey, estimatedCost);
      await redis.expire(userKey, 86400 * 2);
    }

    const endpointKey = `${COST_PREFIX}endpoint:${endpoint}:count`;
    await redis.incr(endpointKey);
    await redis.expire(endpointKey, 86400 * 2);
  } catch (error) {
    console.error('[CostTracker] Failed to track cost:', error);
  }
}

export async function checkCostLimit(userId?: string): Promise<{
  allowed: boolean;
  currentCost: number;
  limit: number;
  percentUsed: number;
  warning?: string;
}> {
  try {
    const dailyKey = getDailyKey();
    const currentCostStr = await redis.get(dailyKey);
    const currentCost = parseFloat(currentCostStr || '0');
    const percentUsed = currentCost / DAILY_COST_LIMIT;

    if (currentCost >= DAILY_COST_LIMIT) {
      console.error(`[CostTracker] DAILY LIMIT REACHED: $${currentCost.toFixed(2)} / $${DAILY_COST_LIMIT}`);
      return {
        allowed: false,
        currentCost,
        limit: DAILY_COST_LIMIT,
        percentUsed,
        warning: 'Daily cost limit reached',
      };
    }

    if (percentUsed >= COST_ALERT_THRESHOLD) {
      console.warn(`[CostTracker] Cost warning: ${(percentUsed * 100).toFixed(1)}% of daily limit used ($${currentCost.toFixed(2)})`);
      return {
        allowed: true,
        currentCost,
        limit: DAILY_COST_LIMIT,
        percentUsed,
        warning: `${(percentUsed * 100).toFixed(0)}% of daily limit used`,
      };
    }

    return {
      allowed: true,
      currentCost,
      limit: DAILY_COST_LIMIT,
      percentUsed,
    };
  } catch (error) {
    console.error('[CostTracker] Failed to check cost limit:', error);
    return {
      allowed: true,
      currentCost: 0,
      limit: DAILY_COST_LIMIT,
      percentUsed: 0,
    };
  }
}

export async function getDailyCostSummary(): Promise<CostSummary> {
  try {
    const dailyKey = getDailyKey();
    const totalCostStr = await redis.get(dailyKey);
    const totalCost = parseFloat(totalCostStr || '0');

    const endpoints = ['/api/paraphraseV2', '/api/humanizerV5', '/api/paraphrase-for-tagging'];
    const byEndpoint: Record<string, { count: number; cost: number }> = {};
    let requestCount = 0;

    for (const endpoint of endpoints) {
      const countStr = await redis.get(`${COST_PREFIX}endpoint:${endpoint}:count`);
      const count = parseInt(countStr || '0', 10);
      const cost = count * (COST_PER_REQUEST[endpoint] || COST_PER_REQUEST.default);
      byEndpoint[endpoint] = { count, cost };
      requestCount += count;
    }

    return {
      totalCost,
      requestCount,
      byEndpoint,
      byUser: {},
    };
  } catch (error) {
    console.error('[CostTracker] Failed to get cost summary:', error);
    return {
      totalCost: 0,
      requestCount: 0,
      byEndpoint: {},
      byUser: {},
    };
  }
}

import redis from '../../../lib/db/redis';

const FLAG_PREFIX = 'ff:';
const FLAG_CACHE_TTL = 60;

export interface FeatureFlag {
  name: string;
  enabled: boolean;
  rolloutPercentage?: number;
  allowedUsers?: string[];
  metadata?: Record<string, unknown>;
}

const DEFAULT_FLAGS: Record<string, FeatureFlag> = {
  'paraphrase-v2': { name: 'paraphrase-v2', enabled: true },
  'humanizer-v5': { name: 'humanizer-v5', enabled: true },
  'rate-limiting': { name: 'rate-limiting', enabled: true },
  'idempotency': { name: 'idempotency', enabled: true },
  'cost-tracking': { name: 'cost-tracking', enabled: true },
  'local-fallback': { name: 'local-fallback', enabled: false },
};

export async function getFeatureFlag(
  flagName: string,
  userId?: string
): Promise<boolean> {
  try {
    const key = `${FLAG_PREFIX}${flagName}`;
    const cached = await redis.get(key);

    if (cached) {
      const flag: FeatureFlag = JSON.parse(cached);
      
      if (!flag.enabled) return false;

      if (flag.allowedUsers && userId) {
        if (flag.allowedUsers.includes(userId)) return true;
      }

      if (flag.rolloutPercentage !== undefined && userId) {
        const hash = simpleHash(userId + flagName);
        return hash % 100 < flag.rolloutPercentage;
      }

      return flag.enabled;
    }

    const defaultFlag = DEFAULT_FLAGS[flagName];
    return defaultFlag?.enabled ?? false;
  } catch (error) {
    console.error(`[FeatureFlags] Error checking flag ${flagName}:`, error);
    const defaultFlag = DEFAULT_FLAGS[flagName];
    return defaultFlag?.enabled ?? false;
  }
}

export async function setFeatureFlag(flag: FeatureFlag): Promise<void> {
  try {
    const key = `${FLAG_PREFIX}${flag.name}`;
    await redis.setex(key, FLAG_CACHE_TTL * 60, JSON.stringify(flag));
  } catch (error) {
    console.error(`[FeatureFlags] Error setting flag ${flag.name}:`, error);
  }
}

export async function getAllFlags(): Promise<Record<string, FeatureFlag>> {
  const flags: Record<string, FeatureFlag> = { ...DEFAULT_FLAGS };

  try {
    const keys = await redis.keys(`${FLAG_PREFIX}*`);
    for (const key of keys) {
      const flagName = key.replace(FLAG_PREFIX, '');
      const cached = await redis.get(key);
      if (cached) {
        flags[flagName] = JSON.parse(cached);
      }
    }
  } catch (error) {
    console.error('[FeatureFlags] Error getting all flags:', error);
  }

  return flags;
}

function simpleHash(str: string): number {
  let hash = 0;
  for (let i = 0; i < str.length; i++) {
    const char = str.charCodeAt(i);
    hash = ((hash << 5) - hash) + char;
    hash = hash & hash;
  }
  return Math.abs(hash);
}

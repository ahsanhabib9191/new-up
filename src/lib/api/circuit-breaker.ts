import redis from '../../../lib/db/redis';
import { logCircuitBreaker } from '../logger';

export type CircuitState = 'CLOSED' | 'OPEN' | 'HALF_OPEN';

interface CircuitBreakerState {
  state: CircuitState;
  failureCount: number;
  lastFailureAt: number;
  resetAt: number;
}

interface CircuitBreakerConfig {
  failureThreshold: number;
  cooldownMs: number;
  serviceName: string;
}

const DEFAULT_CONFIG: Omit<CircuitBreakerConfig, 'serviceName'> = {
  failureThreshold: 5,
  cooldownMs: 30000,
};

const REDIS_PREFIX = 'cb:';
const LOCAL_CACHE: Map<string, CircuitBreakerState> = new Map();

function getDefaultState(): CircuitBreakerState {
  return {
    state: 'CLOSED',
    failureCount: 0,
    lastFailureAt: 0,
    resetAt: 0,
  };
}

async function loadStateFromRedis(serviceName: string): Promise<CircuitBreakerState> {
  try {
    const key = `${REDIS_PREFIX}${serviceName}`;
    const data = await redis.get(key);
    if (data) {
      const parsed = JSON.parse(data) as CircuitBreakerState;
      LOCAL_CACHE.set(serviceName, parsed);
      return parsed;
    }
  } catch (error) {
    logCircuitBreaker(serviceName, 'redis_error', { action: 'load', errorMessage: String(error) });
  }
  return getDefaultState();
}

async function saveStateToRedis(serviceName: string, state: CircuitBreakerState): Promise<void> {
  try {
    const key = `${REDIS_PREFIX}${serviceName}`;
    await redis.setex(key, 300, JSON.stringify(state));
    LOCAL_CACHE.set(serviceName, state);
  } catch (error) {
    logCircuitBreaker(serviceName, 'redis_error', { action: 'save', errorMessage: String(error) });
  }
}

export async function getCircuitState(serviceName: string): Promise<CircuitBreakerState> {
  const cached = LOCAL_CACHE.get(serviceName);
  if (cached) {
    return cached;
  }
  return loadStateFromRedis(serviceName);
}

export async function canExecute(
  serviceName: string,
  config: Partial<CircuitBreakerConfig> = {}
): Promise<boolean> {
  const { cooldownMs } = { ...DEFAULT_CONFIG, ...config };
  const state = await getCircuitState(serviceName);

  if (state.state === 'CLOSED') {
    return true;
  }

  if (state.state === 'OPEN') {
    const elapsed = Date.now() - state.lastFailureAt;
    if (elapsed >= cooldownMs) {
      const newState: CircuitBreakerState = { ...state, state: 'HALF_OPEN' };
      await saveStateToRedis(serviceName, newState);
      logCircuitBreaker(serviceName, 'HALF_OPEN', { action: 'transition', failureCount: state.failureCount });
      return true;
    }
    return false;
  }

  return true;
}

export async function recordSuccess(serviceName: string, requestId?: string): Promise<void> {
  const state = await getCircuitState(serviceName);
  if (state.state !== 'CLOSED' || state.failureCount > 0) {
    const newState: CircuitBreakerState = getDefaultState();
    await saveStateToRedis(serviceName, newState);
    logCircuitBreaker(serviceName, 'CLOSED', { action: 'success_reset', requestId });
  }
}

export async function recordFailure(
  serviceName: string,
  config: Partial<CircuitBreakerConfig> = {},
  requestId?: string
): Promise<void> {
  const { failureThreshold, cooldownMs } = { ...DEFAULT_CONFIG, ...config };
  const state = await getCircuitState(serviceName);

  const newFailureCount = state.failureCount + 1;
  const now = Date.now();

  let newStateValue: CircuitState = state.state;
  if (newFailureCount >= failureThreshold) {
    newStateValue = 'OPEN';
  }

  const newState: CircuitBreakerState = {
    state: newStateValue,
    failureCount: newFailureCount,
    lastFailureAt: now,
    resetAt: now + cooldownMs,
  };

  await saveStateToRedis(serviceName, newState);
  logCircuitBreaker(serviceName, newStateValue, { 
    action: 'failure_recorded', 
    failureCount: newFailureCount, 
    requestId 
  });
}

export async function forceOpen(serviceName: string, requestId?: string): Promise<void> {
  const state = await getCircuitState(serviceName);
  const now = Date.now();

  const newState: CircuitBreakerState = {
    state: 'OPEN',
    failureCount: state.failureCount,
    lastFailureAt: now,
    resetAt: now + DEFAULT_CONFIG.cooldownMs,
  };

  await saveStateToRedis(serviceName, newState);
  logCircuitBreaker(serviceName, 'OPEN', { action: 'force_open', requestId });
}

export async function getAllCircuitStates(): Promise<Record<string, CircuitBreakerState>> {
  const states: Record<string, CircuitBreakerState> = {};
  
  try {
    const keys = await redis.keys(`${REDIS_PREFIX}*`);
    for (const key of keys) {
      const serviceName = key.replace(REDIS_PREFIX, '');
      const data = await redis.get(key);
      if (data) {
        states[serviceName] = JSON.parse(data);
      }
    }
  } catch (error) {
    LOCAL_CACHE.forEach((state, name) => {
      states[name] = state;
    });
  }

  return states;
}

const IS_DEVELOPMENT = process.env.NODE_ENV === 'development';
const PARAPHRASE_SERVICE_URL = process.env.PARAPHRASE_SERVICE_URL || '';

export function getServiceName(endpoint: string): string {
  const isParaphraseEndpoint = endpoint.includes('paraphraseV2') || endpoint.includes('paraphrase-for-tagging');
  
  if (isParaphraseEndpoint) {
    if (IS_DEVELOPMENT && PARAPHRASE_SERVICE_URL) {
      return 'paraphrase-local';
    }
    return 'prod-api-paraphrase';
  }
  if (endpoint.includes('humanizerV5')) {
    return 'prod-api-humanizer';
  }
  if (endpoint.includes('detector')) {
    return 'prod-api-detector';
  }
  return 'prod-api-default';
}

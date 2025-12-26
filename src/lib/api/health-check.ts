import redis from '../../../lib/db/redis';
import { API_BASE_URL } from './client';

interface ServiceHealth {
  name: string;
  status: 'healthy' | 'degraded' | 'unhealthy';
  latencyMs?: number;
  lastChecked: string;
  error?: string;
}

interface HealthCheckResult {
  status: 'healthy' | 'degraded' | 'unhealthy';
  services: ServiceHealth[];
  timestamp: string;
}

const HEALTH_CACHE_KEY = 'health:upstream';
const HEALTH_CACHE_TTL = 30;

async function checkRedisHealth(): Promise<ServiceHealth> {
  const start = Date.now();
  try {
    await redis.ping();
    return {
      name: 'redis',
      status: 'healthy',
      latencyMs: Date.now() - start,
      lastChecked: new Date().toISOString(),
    };
  } catch (error) {
    return {
      name: 'redis',
      status: 'unhealthy',
      latencyMs: Date.now() - start,
      lastChecked: new Date().toISOString(),
      error: error instanceof Error ? error.message : 'Connection failed',
    };
  }
}

async function checkUpstreamHealth(): Promise<ServiceHealth> {
  const start = Date.now();
  try {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 5000);

    const response = await fetch(`${API_BASE_URL}/api/paraphraseV2`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text: 'health check' }),
      signal: controller.signal,
    });

    clearTimeout(timeout);
    const latencyMs = Date.now() - start;

    if (response.status === 401) {
      return {
        name: 'upstream-api',
        status: 'healthy',
        latencyMs,
        lastChecked: new Date().toISOString(),
      };
    }

    if (response.status >= 500) {
      return {
        name: 'upstream-api',
        status: 'unhealthy',
        latencyMs,
        lastChecked: new Date().toISOString(),
        error: `Server error: ${response.status}`,
      };
    }

    return {
      name: 'upstream-api',
      status: 'healthy',
      latencyMs,
      lastChecked: new Date().toISOString(),
    };
  } catch (error) {
    return {
      name: 'upstream-api',
      status: 'unhealthy',
      latencyMs: Date.now() - start,
      lastChecked: new Date().toISOString(),
      error: error instanceof Error ? error.message : 'Connection failed',
    };
  }
}

export async function performHealthCheck(): Promise<HealthCheckResult> {
  const [redisHealth, upstreamHealth] = await Promise.all([
    checkRedisHealth(),
    checkUpstreamHealth(),
  ]);

  const services = [redisHealth, upstreamHealth];
  const unhealthyCount = services.filter(s => s.status === 'unhealthy').length;
  const degradedCount = services.filter(s => s.status === 'degraded').length;

  let status: 'healthy' | 'degraded' | 'unhealthy' = 'healthy';
  if (unhealthyCount > 0) {
    status = unhealthyCount === services.length ? 'unhealthy' : 'degraded';
  } else if (degradedCount > 0) {
    status = 'degraded';
  }

  return {
    status,
    services,
    timestamp: new Date().toISOString(),
  };
}

export async function getCachedHealth(): Promise<HealthCheckResult | null> {
  try {
    const cached = await redis.get(HEALTH_CACHE_KEY);
    if (cached) {
      return JSON.parse(cached);
    }
  } catch {
  }
  return null;
}

export async function cacheHealthResult(result: HealthCheckResult): Promise<void> {
  try {
    await redis.setex(HEALTH_CACHE_KEY, HEALTH_CACHE_TTL, JSON.stringify(result));
  } catch {
  }
}

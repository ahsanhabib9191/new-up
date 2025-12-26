import { NextResponse } from 'next/server';
import { performHealthCheck, getCachedHealth, cacheHealthResult } from '@/lib/api/health-check';
import { getDailyCostSummary } from '@/lib/api/cost-tracker';
import { getAllFlags } from '@/lib/api/feature-flags';
import { getAllCircuitStates } from '@/lib/api/circuit-breaker';

export async function GET() {
  try {
    let health = await getCachedHealth();
    
    if (!health) {
      health = await performHealthCheck();
      await cacheHealthResult(health);
    }

    const [costSummary, featureFlags, circuitBreakers] = await Promise.all([
      getDailyCostSummary(),
      getAllFlags(),
      getAllCircuitStates(),
    ]);

    return NextResponse.json({
      ...health,
      costs: {
        today: costSummary.totalCost.toFixed(4),
        requestCount: costSummary.requestCount,
        byEndpoint: costSummary.byEndpoint,
      },
      featureFlags: Object.fromEntries(
        Object.entries(featureFlags).map(([k, v]) => [k, v.enabled])
      ),
      circuitBreakers: Object.fromEntries(
        Object.entries(circuitBreakers).map(([k, v]) => [k, v.state])
      ),
    }, {
      status: health.status === 'unhealthy' ? 503 : 200,
    });
  } catch (error) {
    console.error('[Health] Check failed:', error);
    return NextResponse.json({
      status: 'unhealthy',
      error: 'Health check failed',
      timestamp: new Date().toISOString(),
    }, { status: 503 });
  }
}

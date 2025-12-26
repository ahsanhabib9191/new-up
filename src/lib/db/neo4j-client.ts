import neo4j, { Driver, Session } from 'neo4j-driver';

const NEO4J_URI = process.env.NEO4J_URI;
const NEO4J_USER = process.env.NEO4J_USER || 'neo4j';
const NEO4J_PASSWORD = process.env.NEO4J_PASSWORD;

interface Neo4jCache {
  driver: Driver | null;
}

declare global {
  var neo4jCache: Neo4jCache | undefined;
}

const cached: Neo4jCache = global.neo4jCache || { driver: null };

if (!global.neo4jCache) {
  global.neo4jCache = cached;
}

function getDriver(): Driver | null {
  if (!NEO4J_URI || !NEO4J_PASSWORD) {
    console.warn('[Neo4j] Not configured - NEO4J_URI or NEO4J_PASSWORD missing');
    return null;
  }

  if (cached.driver) {
    return cached.driver;
  }

  try {
    cached.driver = neo4j.driver(
      NEO4J_URI,
      neo4j.auth.basic(NEO4J_USER, NEO4J_PASSWORD),
      {
        maxConnectionLifetime: 3600000,
        maxConnectionPoolSize: 50,
        connectionAcquisitionTimeout: 30000,
      }
    );
    console.log('[Neo4j] Driver initialized');
    return cached.driver;
  } catch (error) {
    console.error('[Neo4j] Failed to create driver:', error);
    return null;
  }
}

export async function getSession(): Promise<Session | null> {
  const driver = getDriver();
  if (!driver) return null;
  return driver.session();
}

function convertNeo4jValue(value: unknown): unknown {
  if (value === null || value === undefined) {
    return value;
  }
  if (neo4j.isInt(value)) {
    return (value as { toNumber: () => number }).toNumber();
  }
  if (value && typeof value === 'object' && 'properties' in value) {
    const node = value as { properties: Record<string, unknown> };
    const props: Record<string, unknown> = {};
    for (const [k, v] of Object.entries(node.properties)) {
      props[k] = convertNeo4jValue(v);
    }
    return props;
  }
  if (Array.isArray(value)) {
    return value.map(convertNeo4jValue);
  }
  if (typeof value === 'object') {
    const obj: Record<string, unknown> = {};
    for (const [k, v] of Object.entries(value)) {
      obj[k] = convertNeo4jValue(v);
    }
    return obj;
  }
  return value;
}

const INTEGER_PARAMS = new Set(['skip', 'limit', 'topK', 'top_k', 'offset', 'count']);

function convertParamsToNeo4j(params: Record<string, unknown>): Record<string, unknown> {
  const converted: Record<string, unknown> = {};
  for (const [key, value] of Object.entries(params)) {
    if (INTEGER_PARAMS.has(key) && typeof value === 'number') {
      converted[key] = neo4j.int(Math.floor(value));
    } else {
      converted[key] = value;
    }
  }
  return converted;
}

export async function runQuery<T = unknown>(
  cypher: string,
  params: Record<string, unknown> = {}
): Promise<T[]> {
  const session = await getSession();
  if (!session) return [];

  try {
    const convertedParams = convertParamsToNeo4j(params);
    const result = await session.run(cypher, convertedParams);
    return result.records.map((record) => {
      const obj: Record<string, unknown> = {};
      record.keys.forEach((key) => {
        obj[key] = convertNeo4jValue(record.get(key));
      });
      return obj as T;
    });
  } finally {
    await session.close();
  }
}

export async function runSingleQuery<T = unknown>(
  cypher: string,
  params: Record<string, unknown> = {}
): Promise<T | null> {
  const results = await runQuery<T>(cypher, params);
  return results[0] || null;
}

export async function healthCheck(): Promise<{ healthy: boolean; reason?: string }> {
  const driver = getDriver();
  if (!driver) {
    return { healthy: false, reason: 'not_configured' };
  }

  const session = driver.session();
  try {
    await session.run('RETURN 1 as health');
    return { healthy: true };
  } catch (error) {
    return { healthy: false, reason: String(error) };
  } finally {
    await session.close();
  }
}

export async function closeConnection(): Promise<void> {
  if (cached.driver) {
    await cached.driver.close();
    cached.driver = null;
    console.log('[Neo4j] Connection closed');
  }
}

export const neo4jClient = {
  getDriver,
  getSession,
  runQuery,
  runSingleQuery,
  healthCheck,
  closeConnection,
};

export default neo4jClient;

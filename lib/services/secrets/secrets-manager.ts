import { getInfisicalClient, InfisicalSecretsClient, InfisicalConfig } from './infisical-client';
import { logger } from '../../utils/logger';

interface CacheEntry {
  value: string;
  timestamp: number;
}

export interface SecretsManagerConfig {
  cacheTTL?: number;
  useEnvFallback?: boolean;
  infisicalConfig?: Partial<InfisicalConfig>;
  apiTimeout?: number;
}

export interface UpdateResult {
  success: string[];
  failed: string[];
  rolledBack: boolean;
}

const DEFAULT_API_TIMEOUT = 5000;

function withTimeout<T>(promise: Promise<T>, timeoutMs: number, operation: string): Promise<T> {
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => {
      reject(new Error(`${operation} timed out after ${timeoutMs}ms`));
    }, timeoutMs);

    promise
      .then((result) => {
        clearTimeout(timer);
        resolve(result);
      })
      .catch((error) => {
        clearTimeout(timer);
        reject(error);
      });
  });
}

export class SecretsManager {
  private infisical: InfisicalSecretsClient | null = null;
  private infisicalConfig?: Partial<InfisicalConfig>;
  private cache: Map<string, CacheEntry> = new Map();
  private pendingFetches: Map<string, Promise<string>> = new Map();
  private cacheTTL: number;
  private useEnvFallback: boolean;
  private infisicalAvailable: boolean = true;
  private initPromise: Promise<void> | null = null;
  private apiTimeout: number;

  constructor(config?: SecretsManagerConfig) {
    this.cacheTTL = config?.cacheTTL || 5 * 60 * 1000;
    this.useEnvFallback = config?.useEnvFallback !== false;
    this.infisicalConfig = config?.infisicalConfig;
    this.apiTimeout = config?.apiTimeout || DEFAULT_API_TIMEOUT;
  }

  private async ensureInitialized(): Promise<void> {
    if (this.infisical && this.infisicalAvailable) {
      return;
    }

    if (this.initPromise) {
      return this.initPromise;
    }

    this.initPromise = this.doInitialize();

    try {
      await this.initPromise;
    } finally {
      this.initPromise = null;
    }
  }

  private async doInitialize(): Promise<void> {
    try {
      this.infisical = getInfisicalClient(this.infisicalConfig);
      await withTimeout(
        this.infisical.authenticate(),
        this.apiTimeout,
        'Infisical authentication'
      );
      this.infisicalAvailable = true;
      logger.info('SecretsManager initialized with Infisical');
    } catch (error: any) {
      if (error.message?.includes('credentials missing')) {
        logger.info('Infisical not configured, using environment variables only');
        this.infisicalAvailable = false;
      } else if (error.message?.includes('timed out')) {
        logger.warn('Infisical authentication timed out, falling back to env');
        this.infisicalAvailable = false;
      } else {
        logger.warn('Infisical initialization failed, falling back to env', { error: error.message });
        this.infisicalAvailable = false;
      }
    }
  }

  async get(key: string, options?: { 
    skipCache?: boolean;
    environment?: string;
  }): Promise<string> {
    const cacheKey = `${options?.environment || 'default'}:${key}`;
    
    if (!options?.skipCache) {
      const cached = this.cache.get(cacheKey);
      if (cached && Date.now() - cached.timestamp < this.cacheTTL) {
        logger.debug('Secret retrieved from cache', { key });
        return cached.value;
      }
    }

    const pending = this.pendingFetches.get(cacheKey);
    if (pending) {
      logger.debug('Waiting for in-flight fetch', { key });
      return pending;
    }

    const fetchPromise = this.doFetch(key, cacheKey, options);
    this.pendingFetches.set(cacheKey, fetchPromise);

    try {
      return await fetchPromise;
    } finally {
      this.pendingFetches.delete(cacheKey);
    }
  }

  private async doFetch(
    key: string, 
    cacheKey: string, 
    options?: { environment?: string }
  ): Promise<string> {
    await this.ensureInitialized();

    if (!this.infisicalAvailable || !this.infisical) {
      return this.getFromEnvOrThrow(key, cacheKey);
    }

    try {
      const value = await withTimeout(
        this.infisical.getSecret(key, { environment: options?.environment }),
        this.apiTimeout,
        `getSecret(${key})`
      );
      
      this.cache.set(cacheKey, { value, timestamp: Date.now() });
      return value;
    } catch (error: any) {
      if (error.message?.includes('timed out')) {
        logger.warn(`Infisical timeout for ${key}, checking env fallback`);
      }

      if (this.useEnvFallback) {
        const envValue = process.env[key];
        if (envValue) {
          logger.warn(`Secret ${key} fallback to env (Infisical error: ${error.message})`);
          this.cache.set(cacheKey, { value: envValue, timestamp: Date.now() });
          return envValue;
        }
      }

      logger.error(`Secret ${key} not found in Infisical or env`, { key });
      throw new Error(`Required secret ${key} is missing`);
    }
  }

  private getFromEnvOrThrow(key: string, cacheKey: string): string {
    if (this.useEnvFallback) {
      const envValue = process.env[key];
      if (envValue) {
        logger.debug(`Secret ${key} retrieved from environment`);
        this.cache.set(cacheKey, { value: envValue, timestamp: Date.now() });
        return envValue;
      }
    }
    throw new Error(`Required secret ${key} is missing (Infisical not available, env fallback not found)`);
  }

  async getMultiple(keys: string[], options?: {
    environment?: string;
  }): Promise<Record<string, string>> {
    const results: Record<string, string> = {};
    
    await Promise.all(
      keys.map(async (key) => {
        try {
          results[key] = await this.get(key, options);
        } catch (error) {
          logger.warn(`Failed to get secret: ${key}`);
        }
      })
    );

    return results;
  }

  async getAll(options?: {
    environment?: string;
  }): Promise<Record<string, string>> {
    await this.ensureInitialized();

    if (!this.infisicalAvailable || !this.infisical) {
      logger.warn('getAll not available without Infisical - use individual get() calls for env vars');
      return {};
    }

    try {
      const secrets = await withTimeout(
        this.infisical.listSecrets({ environment: options?.environment }),
        this.apiTimeout * 2,
        'listSecrets'
      );

      Object.entries(secrets).forEach(([key, value]) => {
        const cacheKey = `${options?.environment || 'default'}:${key}`;
        this.cache.set(cacheKey, { value, timestamp: Date.now() });
      });

      return secrets;
    } catch (error) {
      logger.error('Failed to get all secrets from Infisical', { error });
      throw error;
    }
  }

  async update(
    key: string, 
    value: string, 
    options?: {
      environment?: string;
      allEnvironments?: boolean;
    }
  ): Promise<UpdateResult> {
    await this.ensureInitialized();

    if (!this.infisicalAvailable || !this.infisical) {
      throw new Error('Cannot update secrets without Infisical configured');
    }

    if (!options?.allEnvironments) {
      await withTimeout(
        this.infisical.updateSecret(key, value, { environment: options?.environment }),
        this.apiTimeout,
        `updateSecret(${key})`
      );
      
      const cacheKey = `${options?.environment || 'default'}:${key}`;
      this.cache.delete(cacheKey);
      
      logger.info(`Secret ${key} updated successfully`);
      return { success: [options?.environment || 'default'], failed: [], rolledBack: false };
    }

    const environments = ['development', 'staging', 'production'];
    const oldValues = new Map<string, string>();

    for (const env of environments) {
      try {
        const oldValue = await withTimeout(
          this.infisical.getSecret(key, { environment: env }),
          this.apiTimeout,
          `getSecret(${key}) for backup`
        );
        oldValues.set(env, oldValue);
      } catch {
        logger.debug(`Secret ${key} doesn't exist in ${env} yet`);
      }
    }

    const results = await Promise.allSettled(
      environments.map(env => 
        withTimeout(
          this.infisical!.updateSecret(key, value, { environment: env }),
          this.apiTimeout,
          `updateSecret(${key}) in ${env}`
        )
      )
    );

    const success: string[] = [];
    const failed: string[] = [];

    results.forEach((result, idx) => {
      const env = environments[idx];
      if (result.status === 'fulfilled') {
        success.push(env);
        this.cache.delete(`${env}:${key}`);
      } else {
        failed.push(env);
        logger.error(`Failed to update ${key} in ${env}`, { 
          reason: result.reason?.message || result.reason 
        });
      }
    });

    if (failed.length > 0 && success.length > 0) {
      logger.warn(`Partial failure updating ${key} - rolling back ${success.length} envs`);
      
      const rollbackResults = await Promise.allSettled(
        success.map(env => {
          const oldValue = oldValues.get(env);
          if (oldValue) {
            return this.infisical!.updateSecret(key, oldValue, { environment: env });
          }
          return this.infisical!.deleteSecret(key, { environment: env });
        })
      );

      const rollbackFailed = rollbackResults.filter(r => r.status === 'rejected').length;
      if (rollbackFailed > 0) {
        logger.error(`Rollback partially failed for ${key}`, { rollbackFailed });
      }

      success.forEach(env => this.cache.delete(`${env}:${key}`));

      return { 
        success: [], 
        failed: [...failed, ...success], 
        rolledBack: true 
      };
    }

    if (failed.length === 0) {
      logger.info(`Secret ${key} updated in all environments`);
    }

    return { success, failed, rolledBack: false };
  }

  async delete(key: string, options?: {
    environment?: string;
  }): Promise<void> {
    await this.ensureInitialized();

    if (!this.infisicalAvailable || !this.infisical) {
      throw new Error('Cannot delete secrets without Infisical configured');
    }

    try {
      await withTimeout(
        this.infisical.deleteSecret(key, { environment: options?.environment }),
        this.apiTimeout,
        `deleteSecret(${key})`
      );

      const cacheKey = `${options?.environment || 'default'}:${key}`;
      this.cache.delete(cacheKey);
      
      logger.info(`Secret ${key} deleted successfully`);
    } catch (error) {
      logger.error(`Failed to delete secret ${key}`, { error });
      throw error;
    }
  }

  clearCache(key?: string): void {
    if (key) {
      for (const cacheKey of this.cache.keys()) {
        if (cacheKey.endsWith(`:${key}`)) {
          this.cache.delete(cacheKey);
        }
      }
      logger.debug('Specific secret cache cleared', { key });
    } else {
      this.cache.clear();
      logger.debug('All secrets cache cleared');
    }
  }

  async healthCheck(): Promise<{
    infisical: boolean;
    envFallback: boolean;
    cacheSize: number;
    pendingFetches: number;
    mode: 'infisical' | 'env-only';
  }> {
    await this.ensureInitialized();

    let infisicalHealth = false;
    
    if (this.infisicalAvailable && this.infisical) {
      try {
        infisicalHealth = await withTimeout(
          this.infisical.healthCheck(),
          this.apiTimeout,
          'healthCheck'
        );
      } catch {
        infisicalHealth = false;
      }
    }
    
    const envFallback = !!(process.env.MONGODB_URI || process.env.ENCRYPTION_KEY);

    return {
      infisical: infisicalHealth,
      envFallback,
      cacheSize: this.cache.size,
      pendingFetches: this.pendingFetches.size,
      mode: this.infisicalAvailable ? 'infisical' : 'env-only'
    };
  }

  getCacheStats(): {
    size: number;
    keys: string[];
    ttl: number;
    pendingFetches: number;
  } {
    return {
      size: this.cache.size,
      keys: Array.from(this.cache.keys()),
      ttl: this.cacheTTL,
      pendingFetches: this.pendingFetches.size
    };
  }

  isInitialized(): boolean {
    return this.infisical !== null || !this.infisicalAvailable;
  }

  getMode(): 'infisical' | 'env-only' | 'uninitialized' {
    if (this.infisical === null && this.initPromise === null) {
      return 'uninitialized';
    }
    return this.infisicalAvailable ? 'infisical' : 'env-only';
  }
}

let secretsManager: SecretsManager | null = null;

export const getSecretsManager = (config?: SecretsManagerConfig): SecretsManager => {
  if (!secretsManager) {
    secretsManager = new SecretsManager(config);
  }
  return secretsManager;
};

export const resetSecretsManager = (): void => {
  secretsManager = null;
};

export const getMetaAPIToken = () => getSecretsManager().get('MARKETING_API_ACCESS_TOKEN');
export const getMongoURI = () => getSecretsManager().get('MONGODB_URI');
export const getRedisURL = () => getSecretsManager().get('REDIS_URL');
export const getEncryptionKey = () => getSecretsManager().get('ENCRYPTION_KEY');
export const getMetaAppId = () => getSecretsManager().get('META_APP_ID');
export const getMetaAppSecret = () => getSecretsManager().get('META_APP_SECRET');
export const getNextAuthSecret = () => getSecretsManager().get('NEXTAUTH_SECRET');

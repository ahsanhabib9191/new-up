import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';

describe('Paraphrase Service Routing', () => {
  beforeEach(() => {
    vi.resetModules();
  });

  afterEach(() => {
    vi.unstubAllEnvs();
  });

  describe('getServiceRouting', () => {
    it('routes to local FastAPI in development with PARAPHRASE_SERVICE_URL set', async () => {
      vi.stubEnv('NODE_ENV', 'development');
      vi.stubEnv('PARAPHRASE_SERVICE_URL', 'http://localhost:8000');
      
      const { getServiceRouting } = await import('../../src/lib/api/client');
      
      const routing = getServiceRouting('/api/paraphraseV2');
      
      expect(routing.serviceName).toBe('paraphrase-local');
      expect(routing.baseUrl).toBe('http://localhost:8000');
      expect(routing.transformedEndpoint).toBe('/api/v1/paraphrase');
    });

    it('routes to prod-api in production', async () => {
      vi.stubEnv('NODE_ENV', 'production');
      vi.stubEnv('PARAPHRASE_SERVICE_URL', '');
      
      const { getServiceRouting } = await import('../../src/lib/api/client');
      
      const routing = getServiceRouting('/api/paraphraseV2');
      
      expect(routing.serviceName).toBe('prod-api-paraphrase');
      expect(routing.baseUrl).toBe('https://prod-api.shothik.ai');
      expect(routing.transformedEndpoint).toBe('/api/paraphraseV2');
    });

    it('routes to prod-api in development when PARAPHRASE_SERVICE_URL is not set', async () => {
      vi.stubEnv('NODE_ENV', 'development');
      vi.stubEnv('PARAPHRASE_SERVICE_URL', '');
      
      const { getServiceRouting } = await import('../../src/lib/api/client');
      
      const routing = getServiceRouting('/api/paraphraseV2');
      
      expect(routing.serviceName).toBe('prod-api-paraphrase');
      expect(routing.baseUrl).toBe('https://prod-api.shothik.ai');
    });

    it('transforms paraphrase-for-tagging endpoint correctly in dev', async () => {
      vi.stubEnv('NODE_ENV', 'development');
      vi.stubEnv('PARAPHRASE_SERVICE_URL', 'http://localhost:8000');
      
      const { getServiceRouting } = await import('../../src/lib/api/client');
      
      const routing = getServiceRouting('/api/paraphrase-for-tagging');
      
      expect(routing.serviceName).toBe('paraphrase-local');
      expect(routing.transformedEndpoint).toBe('/api/v1/paraphrase');
    });
  });

  describe('validateParaphraseConfig', () => {
    it('returns valid config in development with PARAPHRASE_SERVICE_URL', async () => {
      vi.stubEnv('NODE_ENV', 'development');
      vi.stubEnv('PARAPHRASE_SERVICE_URL', 'http://localhost:8000');
      
      const { validateParaphraseConfig, clearConfigCache } = await import('../../src/lib/api/paraphrase-config');
      clearConfigCache();
      
      const config = validateParaphraseConfig();
      
      expect(config.isValid).toBe(true);
      expect(config.environment).toBe('development');
      expect(config.serviceName).toBe('paraphrase-local');
      expect(config.serviceUrl).toBe('http://localhost:8000');
      expect(config.errorMessage).toBeNull();
    });

    it('returns invalid config in development without PARAPHRASE_SERVICE_URL', async () => {
      vi.stubEnv('NODE_ENV', 'development');
      vi.stubEnv('PARAPHRASE_SERVICE_URL', '');
      
      const { validateParaphraseConfig, clearConfigCache } = await import('../../src/lib/api/paraphrase-config');
      clearConfigCache();
      
      const config = validateParaphraseConfig();
      
      expect(config.isValid).toBe(false);
      expect(config.environment).toBe('development');
      expect(config.errorMessage).toContain('PARAPHRASE_SERVICE_URL is required');
    });

    it('returns invalid config with malformed URL', async () => {
      vi.stubEnv('NODE_ENV', 'development');
      vi.stubEnv('PARAPHRASE_SERVICE_URL', 'not-a-valid-url');
      
      const { validateParaphraseConfig, clearConfigCache } = await import('../../src/lib/api/paraphrase-config');
      clearConfigCache();
      
      const config = validateParaphraseConfig();
      
      expect(config.isValid).toBe(false);
      expect(config.errorMessage).toContain('not a valid URL');
    });

    it('returns valid config in production (defaults to prod-api)', async () => {
      vi.stubEnv('NODE_ENV', 'production');
      vi.stubEnv('PARAPHRASE_SERVICE_URL', '');
      
      const { validateParaphraseConfig, clearConfigCache } = await import('../../src/lib/api/paraphrase-config');
      clearConfigCache();
      
      const config = validateParaphraseConfig();
      
      expect(config.isValid).toBe(true);
      expect(config.environment).toBe('production');
      expect(config.serviceName).toBe('prod-api-paraphrase');
      expect(config.serviceUrl).toBe('https://prod-api.shothik.ai');
    });
  });

  describe('getParaphraseConfigStatus', () => {
    it('returns LOCAL target in dev with valid config', async () => {
      vi.stubEnv('NODE_ENV', 'development');
      vi.stubEnv('PARAPHRASE_SERVICE_URL', 'http://localhost:8000');
      
      const { getParaphraseConfigStatus, clearConfigCache } = await import('../../src/lib/api/paraphrase-config');
      clearConfigCache();
      
      const status = getParaphraseConfigStatus();
      
      expect(status.available).toBe(true);
      expect(status.target).toBe('LOCAL');
    });

    it('returns PROD target in production', async () => {
      vi.stubEnv('NODE_ENV', 'production');
      vi.stubEnv('PARAPHRASE_SERVICE_URL', '');
      
      const { getParaphraseConfigStatus, clearConfigCache } = await import('../../src/lib/api/paraphrase-config');
      clearConfigCache();
      
      const status = getParaphraseConfigStatus();
      
      expect(status.available).toBe(true);
      expect(status.target).toBe('PROD');
    });
  });
});

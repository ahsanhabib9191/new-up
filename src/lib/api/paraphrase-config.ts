import { z } from 'zod';
import { createRequestLogger } from '../logger';

const ParaphraseEnvSchema = z.object({
  NODE_ENV: z.enum(['development', 'production', 'test']).default('development'),
  PARAPHRASE_SERVICE_URL: z.string().url().optional(),
});

export interface ParaphraseConfigResult {
  isValid: boolean;
  environment: 'development' | 'production' | 'test';
  serviceUrl: string | null;
  serviceName: 'paraphrase-local' | 'prod-api-paraphrase';
  errorMessage: string | null;
}

let configCache: ParaphraseConfigResult | null = null;
let validationLogged = false;

export function validateParaphraseConfig(): ParaphraseConfigResult {
  if (configCache) {
    return configCache;
  }

  const log = createRequestLogger('config', '/paraphrase-config');
  const nodeEnv = process.env.NODE_ENV || 'development';
  const paraphraseUrl = process.env.PARAPHRASE_SERVICE_URL;

  const isDevelopment = nodeEnv === 'development';
  const isProduction = nodeEnv === 'production';

  if (isDevelopment) {
    if (!paraphraseUrl || paraphraseUrl.trim() === '') {
      const result: ParaphraseConfigResult = {
        isValid: false,
        environment: 'development',
        serviceUrl: null,
        serviceName: 'paraphrase-local',
        errorMessage: 'PARAPHRASE_SERVICE_URL is required in development. Set it to http://localhost:8000 to enable local paraphrase service.',
      };
      
      if (!validationLogged) {
        log.error('paraphrase_config_invalid', {
          reason: 'missing_service_url',
          environment: 'development',
          fix: 'Set PARAPHRASE_SERVICE_URL=http://localhost:8000 in your environment',
        });
        validationLogged = true;
      }
      
      configCache = result;
      return result;
    }

    const urlValidation = z.string().url().safeParse(paraphraseUrl);
    if (!urlValidation.success) {
      const result: ParaphraseConfigResult = {
        isValid: false,
        environment: 'development',
        serviceUrl: paraphraseUrl,
        serviceName: 'paraphrase-local',
        errorMessage: `PARAPHRASE_SERVICE_URL is not a valid URL: ${paraphraseUrl}. Expected format: http://localhost:8000`,
      };
      
      if (!validationLogged) {
        log.error('paraphrase_config_invalid', {
          reason: 'invalid_service_url',
          environment: 'development',
          providedUrl: paraphraseUrl,
          fix: 'Set PARAPHRASE_SERVICE_URL to a valid URL like http://localhost:8000',
        });
        validationLogged = true;
      }
      
      configCache = result;
      return result;
    }

    const result: ParaphraseConfigResult = {
      isValid: true,
      environment: 'development',
      serviceUrl: paraphraseUrl,
      serviceName: 'paraphrase-local',
      errorMessage: null,
    };
    
    if (!validationLogged) {
      log.info('paraphrase_config_valid', {
        environment: 'development',
        serviceUrl: paraphraseUrl,
        serviceName: 'paraphrase-local',
      });
      validationLogged = true;
    }
    
    configCache = result;
    return result;
  }

  if (isProduction) {
    const result: ParaphraseConfigResult = {
      isValid: true,
      environment: 'production',
      serviceUrl: 'https://prod-api.shothik.ai',
      serviceName: 'prod-api-paraphrase',
      errorMessage: null,
    };
    
    if (!validationLogged) {
      log.info('paraphrase_config_valid', {
        environment: 'production',
        serviceUrl: 'https://prod-api.shothik.ai',
        serviceName: 'prod-api-paraphrase',
      });
      validationLogged = true;
    }
    
    configCache = result;
    return result;
  }

  const result: ParaphraseConfigResult = {
    isValid: true,
    environment: nodeEnv as 'test',
    serviceUrl: paraphraseUrl || 'https://prod-api.shothik.ai',
    serviceName: paraphraseUrl ? 'paraphrase-local' : 'prod-api-paraphrase',
    errorMessage: null,
  };
  
  configCache = result;
  return result;
}

export function isParaphraseAvailable(): boolean {
  return validateParaphraseConfig().isValid;
}

export function getParaphraseConfigStatus(): {
  available: boolean;
  target: 'LOCAL' | 'PROD';
  serviceUrl: string | null;
  errorMessage: string | null;
} {
  const config = validateParaphraseConfig();
  return {
    available: config.isValid,
    target: config.serviceName === 'paraphrase-local' ? 'LOCAL' : 'PROD',
    serviceUrl: config.serviceUrl,
    errorMessage: config.errorMessage,
  };
}

export function clearConfigCache(): void {
  configCache = null;
  validationLogged = false;
}

import { InfisicalSDK } from '@infisical/sdk';
import { logger } from '../../utils/logger';

export interface InfisicalConfig {
  clientId: string;
  clientSecret: string;
  projectId: string;
  siteUrl?: string;
  environment?: string;
}

export class InfisicalSecretsClient {
  private client: InfisicalSDK;
  private projectId: string;
  private environment: string;
  private isAuthenticated: boolean = false;
  private authPromise: Promise<void> | null = null;
  private clientId: string;
  private clientSecret: string;

  constructor(config?: Partial<InfisicalConfig>) {
    this.clientId = config?.clientId || process.env.INFISICAL_CLIENT_ID || '';
    this.clientSecret = config?.clientSecret || process.env.INFISICAL_CLIENT_SECRET || '';
    
    if (!this.clientId || !this.clientSecret) {
      throw new Error('Infisical credentials missing. Set INFISICAL_CLIENT_ID and INFISICAL_CLIENT_SECRET');
    }

    this.projectId = config?.projectId || process.env.INFISICAL_PROJECT_ID || '';
    this.environment = config?.environment || process.env.NODE_ENV || 'development';

    const siteUrl = config?.siteUrl || process.env.INFISICAL_SITE_URL || 'https://app.infisical.com';

    this.client = new InfisicalSDK({
      siteUrl
    });

    logger.info('Infisical client initialized', {
      environment: this.environment,
      projectId: this.projectId ? `${this.projectId.substring(0, 8)}...` : 'not set',
      siteUrl
    });
  }

  async authenticate(): Promise<void> {
    if (this.isAuthenticated) {
      return;
    }

    if (this.authPromise) {
      return this.authPromise;
    }

    this.authPromise = this._doAuthenticate();
    
    try {
      await this.authPromise;
    } finally {
      this.authPromise = null;
    }
  }

  private async _doAuthenticate(): Promise<void> {
    try {
      await this.client.auth().universalAuth.login({
        clientId: this.clientId,
        clientSecret: this.clientSecret
      });

      this.isAuthenticated = true;
      logger.info('Infisical authentication successful');
    } catch (error) {
      logger.error('Infisical authentication failed', { error });
      throw new Error('Failed to authenticate with Infisical');
    }
  }

  async getSecret(secretName: string, options?: {
    environment?: string;
    path?: string;
  }): Promise<string> {
    await this.authenticate();

    const env = options?.environment || this.environment;
    const path = options?.path || '/';

    try {
      const secret = await this.client.secrets().getSecret({
        secretName,
        projectId: this.projectId,
        environment: env,
        secretPath: path
      });

      logger.debug('Secret retrieved from Infisical', { secretName, environment: env });
      return secret.secretValue;
    } catch (error) {
      logger.error('Failed to retrieve secret from Infisical', { secretName, error });
      throw new Error(`Secret ${secretName} not found in Infisical`);
    }
  }

  async listSecrets(options?: {
    environment?: string;
    path?: string;
  }): Promise<Record<string, string>> {
    await this.authenticate();

    const env = options?.environment || this.environment;
    const path = options?.path || '/';

    try {
      const secrets = await this.client.secrets().listSecrets({
        projectId: this.projectId,
        environment: env,
        secretPath: path
      });

      const secretsMap: Record<string, string> = {};
      secrets.secrets.forEach((secret: { secretKey: string; secretValue: string }) => {
        secretsMap[secret.secretKey] = secret.secretValue;
      });

      logger.info('All secrets retrieved from Infisical', { 
        count: Object.keys(secretsMap).length,
        environment: env 
      });
      return secretsMap;
    } catch (error) {
      logger.error('Failed to list secrets from Infisical', { error });
      throw new Error('Failed to load secrets from Infisical');
    }
  }

  async updateSecret(
    secretName: string,
    secretValue: string,
    options?: {
      environment?: string;
      path?: string;
    }
  ): Promise<void> {
    await this.authenticate();

    const env = options?.environment || this.environment;
    const path = options?.path || '/';

    try {
      await this.client.secrets().updateSecret(secretName, {
        secretValue,
        projectId: this.projectId,
        environment: env,
        secretPath: path
      });

      logger.info('Secret updated in Infisical', { secretName, environment: env });
    } catch (error: any) {
      if (error?.statusCode === 404 || error?.message?.includes('not found')) {
        try {
          await this.client.secrets().createSecret(secretName, {
            secretValue,
            projectId: this.projectId,
            environment: env,
            secretPath: path
          });

          logger.info('Secret created in Infisical', { secretName, environment: env });
        } catch (createError) {
          logger.error('Failed to create secret in Infisical', { secretName, error: createError });
          throw new Error(`Failed to save secret ${secretName} to Infisical`);
        }
      } else {
        logger.error('Failed to update secret in Infisical', { secretName, error });
        throw new Error(`Failed to update secret ${secretName} in Infisical`);
      }
    }
  }

  async deleteSecret(
    secretName: string,
    options?: {
      environment?: string;
      path?: string;
    }
  ): Promise<void> {
    await this.authenticate();

    const env = options?.environment || this.environment;
    const path = options?.path || '/';

    try {
      await this.client.secrets().deleteSecret(secretName, {
        projectId: this.projectId,
        environment: env,
        secretPath: path
      });

      logger.info('Secret deleted from Infisical', { secretName, environment: env });
    } catch (error) {
      logger.error('Failed to delete secret from Infisical', { secretName, error });
      throw new Error(`Failed to delete secret ${secretName} from Infisical`);
    }
  }

  async healthCheck(): Promise<boolean> {
    try {
      await this.authenticate();
      return true;
    } catch {
      return false;
    }
  }

  getEnvironment(): string {
    return this.environment;
  }

  getProjectId(): string {
    return this.projectId;
  }
}

let infisicalClient: InfisicalSecretsClient | null = null;

export const getInfisicalClient = (config?: Partial<InfisicalConfig>): InfisicalSecretsClient => {
  if (!infisicalClient) {
    infisicalClient = new InfisicalSecretsClient(config);
  }
  return infisicalClient;
};

export const resetInfisicalClient = (): void => {
  infisicalClient = null;
};

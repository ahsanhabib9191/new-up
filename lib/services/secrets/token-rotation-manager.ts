import crypto from 'crypto';
import { getSecretsManager, SecretsManager } from './secrets-manager';
import { logger } from '../../utils/logger';

export interface TokenRotationConfig {
  businessId: string;
  systemUserId: string;
  appId: string;
  appSecret: string;
  rotationIntervalDays?: number;
  graphApiVersion?: string;
}

export interface TokenInfo {
  token: string;
  createdAt: Date;
  expiresAt: Date | null;
  isExpiring: boolean;
  daysUntilExpiry: number | null;
}

export class MetaTokenRotationManager {
  private config: TokenRotationConfig;
  private secretsManager: SecretsManager;
  private graphApiVersion: string;
  private primaryTokenKey = 'MARKETING_API_ACCESS_TOKEN';
  private secondaryTokenKey = 'MARKETING_API_ACCESS_TOKEN_SECONDARY';
  private tokenMetadataKey = 'META_TOKEN_METADATA';

  constructor(config: TokenRotationConfig) {
    this.config = {
      ...config,
      rotationIntervalDays: config.rotationIntervalDays || 55
    };
    this.graphApiVersion = config.graphApiVersion || 'v18.0';
    this.secretsManager = getSecretsManager();
  }

  calculateAppsecretProof(accessToken: string): string {
    return crypto
      .createHmac('sha256', this.config.appSecret)
      .update(accessToken)
      .digest('hex');
  }

  async getCurrentToken(): Promise<string> {
    try {
      const primaryToken = await this.secretsManager.get(this.primaryTokenKey);
      
      if (await this.validateToken(primaryToken)) {
        return primaryToken;
      }
      
      logger.warn('Primary token invalid, checking secondary');
      
      try {
        const secondaryToken = await this.secretsManager.get(this.secondaryTokenKey);
        if (secondaryToken && await this.validateToken(secondaryToken)) {
          logger.info('Using secondary token');
          return secondaryToken;
        }
      } catch {
        logger.debug('No secondary token available');
      }
      
      throw new Error('No valid tokens available');
    } catch (error) {
      logger.error('Failed to get current token', { error });
      throw error;
    }
  }

  async validateToken(token: string): Promise<boolean> {
    try {
      const response = await fetch(
        `https://graph.facebook.com/${this.graphApiVersion}/me?access_token=${token}`
      );
      
      if (!response.ok) {
        const error = await response.json();
        logger.warn('Token validation failed', { error });
        return false;
      }
      
      return true;
    } catch (error) {
      logger.error('Token validation error', { error });
      return false;
    }
  }

  async getTokenInfo(token: string): Promise<TokenInfo | null> {
    try {
      const appsecretProof = this.calculateAppsecretProof(token);
      
      const response = await fetch(
        `https://graph.facebook.com/${this.graphApiVersion}/debug_token?` +
        `input_token=${token}&access_token=${this.config.appId}|${this.config.appSecret}&` +
        `appsecret_proof=${appsecretProof}`
      );
      
      if (!response.ok) {
        logger.warn('Failed to get token info');
        return null;
      }
      
      const data = await response.json() as { data: { expires_at?: number; issued_at: number } };
      const tokenData = data.data;
      
      const expiresAt = tokenData.expires_at 
        ? new Date(tokenData.expires_at * 1000) 
        : null;
      
      const isExpiring = !!(expiresAt && expiresAt.getTime() > 0);
      const daysUntilExpiry = expiresAt 
        ? Math.floor((expiresAt.getTime() - Date.now()) / (1000 * 60 * 60 * 24))
        : null;
      
      return {
        token: token.substring(0, 20) + '...',
        createdAt: new Date(tokenData.issued_at * 1000),
        expiresAt,
        isExpiring,
        daysUntilExpiry
      };
    } catch (error) {
      logger.error('Failed to get token info', { error });
      return null;
    }
  }

  async generateNewToken(
    adminToken: string,
    scopes: string[],
    expiring: boolean = true
  ): Promise<string> {
    const appsecretProof = this.calculateAppsecretProof(adminToken);
    
    const params = new URLSearchParams({
      business_app: this.config.appId,
      scope: scopes.join(','),
      appsecret_proof: appsecretProof,
      access_token: adminToken
    });
    
    if (expiring) {
      params.append('set_token_expires_in_60_days', 'true');
    }
    
    try {
      const response = await fetch(
        `https://graph.facebook.com/${this.graphApiVersion}/${this.config.systemUserId}/access_tokens`,
        {
          method: 'POST',
          body: params
        }
      );
      
      if (!response.ok) {
        const error = await response.json();
        logger.error('Failed to generate new token', { error });
        throw new Error(`Token generation failed: ${JSON.stringify(error)}`);
      }
      
      const data = await response.json() as { access_token: string };
      logger.info('New token generated successfully');
      
      return data.access_token;
    } catch (error) {
      logger.error('Token generation error', { error });
      throw error;
    }
  }

  async rotateToken(
    adminToken: string,
    scopes: string[]
  ): Promise<{ success: boolean; newToken: string }> {
    logger.info('Starting token rotation...');
    
    let oldToken: string | null = null;
    try {
      oldToken = await this.secretsManager.get(this.primaryTokenKey);
    } catch {
      logger.info('No existing primary token');
    }
    
    logger.info('Step 1: Generating new token...');
    const newToken = await this.generateNewToken(adminToken, scopes, true);
    
    logger.info('Step 2: Validating new token...');
    const isValid = await this.validateToken(newToken);
    if (!isValid) {
      throw new Error('New token validation failed');
    }
    logger.info('New token validated successfully');
    
    logger.info('Step 3: Storing new token as secondary...');
    await this.secretsManager.update(this.secondaryTokenKey, newToken);
    
    logger.info('Step 4: Promoting new token to primary...');
    await this.secretsManager.update(this.primaryTokenKey, newToken);
    
    const metadata = JSON.stringify({
      rotatedAt: new Date().toISOString(),
      expiresAt: new Date(Date.now() + 60 * 24 * 60 * 60 * 1000).toISOString(),
      nextRotation: new Date(Date.now() + this.config.rotationIntervalDays! * 24 * 60 * 60 * 1000).toISOString()
    });
    await this.secretsManager.update(this.tokenMetadataKey, metadata);
    
    if (oldToken && oldToken !== newToken) {
      logger.info('Step 5: Revoking old token...');
      await this.revokeToken(oldToken, adminToken);
    }
    
    await this.secretsManager.delete(this.secondaryTokenKey).catch(() => {});
    
    logger.info('Token rotation completed successfully');
    
    return { success: true, newToken };
  }

  async revokeToken(tokenToRevoke: string, adminToken: string): Promise<void> {
    try {
      const params = new URLSearchParams({
        client_id: this.config.appId,
        client_secret: this.config.appSecret,
        revoke_token: tokenToRevoke,
        access_token: adminToken
      });
      
      const response = await fetch(
        `https://graph.facebook.com/${this.graphApiVersion}/oauth/revoke?${params}`,
        { method: 'GET' }
      );
      
      if (!response.ok) {
        const error = await response.json();
        logger.warn('Token revocation failed', { error });
        return;
      }
      
      logger.info('Old token revoked successfully');
    } catch (error) {
      logger.warn('Token revocation error (non-critical)', { error });
    }
  }

  async invalidateAllTokens(adminToken: string): Promise<void> {
    logger.warn('EMERGENCY: Invalidating ALL tokens for system user');
    
    try {
      const response = await fetch(
        `https://graph.facebook.com/${this.graphApiVersion}/${this.config.systemUserId}/access_tokens`,
        {
          method: 'DELETE',
          body: new URLSearchParams({
            access_token: adminToken
          })
        }
      );
      
      if (!response.ok) {
        const error = await response.json();
        throw new Error(`Token invalidation failed: ${JSON.stringify(error)}`);
      }
      
      this.secretsManager.clearCache();
      
      logger.warn('All tokens invalidated successfully');
    } catch (error) {
      logger.error('Token invalidation error', { error });
      throw error;
    }
  }

  async shouldRotate(): Promise<boolean> {
    try {
      const metadataStr = await this.secretsManager.get(this.tokenMetadataKey);
      const metadata = JSON.parse(metadataStr);
      
      const nextRotation = new Date(metadata.nextRotation);
      const shouldRotate = Date.now() >= nextRotation.getTime();
      
      if (shouldRotate) {
        logger.info('Token rotation is due');
      }
      
      return shouldRotate;
    } catch {
      logger.debug('No token metadata found, rotation may be needed');
      return true;
    }
  }

  async getRotationStatus(): Promise<{
    hasToken: boolean;
    tokenValid: boolean;
    expiresAt: Date | null;
    daysUntilExpiry: number | null;
    nextRotation: Date | null;
    needsRotation: boolean;
  }> {
    let hasToken = false;
    let tokenValid = false;
    let expiresAt: Date | null = null;
    let daysUntilExpiry: number | null = null;
    let nextRotation: Date | null = null;
    
    try {
      const token = await this.secretsManager.get(this.primaryTokenKey);
      hasToken = !!token;
      
      if (token) {
        tokenValid = await this.validateToken(token);
        const tokenInfo = await this.getTokenInfo(token);
        if (tokenInfo) {
          expiresAt = tokenInfo.expiresAt;
          daysUntilExpiry = tokenInfo.daysUntilExpiry;
        }
      }
      
      const metadataStr = await this.secretsManager.get(this.tokenMetadataKey);
      const metadata = JSON.parse(metadataStr);
      nextRotation = new Date(metadata.nextRotation);
    } catch {
      // Defaults are fine
    }
    
    const needsRotation = !hasToken || !tokenValid || 
      (daysUntilExpiry !== null && daysUntilExpiry < 7);
    
    return {
      hasToken,
      tokenValid,
      expiresAt,
      daysUntilExpiry,
      nextRotation,
      needsRotation
    };
  }
}

let tokenRotationManager: MetaTokenRotationManager | null = null;

export const getTokenRotationManager = (config?: TokenRotationConfig): MetaTokenRotationManager => {
  if (!tokenRotationManager && config) {
    tokenRotationManager = new MetaTokenRotationManager(config);
  }
  if (!tokenRotationManager) {
    throw new Error('TokenRotationManager not initialized. Provide config on first call.');
  }
  return tokenRotationManager;
};

export const initTokenRotationManager = (config: TokenRotationConfig): MetaTokenRotationManager => {
  tokenRotationManager = new MetaTokenRotationManager(config);
  return tokenRotationManager;
};

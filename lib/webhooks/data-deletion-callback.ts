import crypto from 'crypto';
import { logger } from '../utils/logger';

interface DataDeletionRequest {
  signed_request: string;
}

interface DataDeletionPayload {
  user_id: string;
  algorithm: string;
  issued_at: number;
}

interface DataDeletionResponse {
  url: string;
  confirmation_code: string;
}

interface DeletionResult {
  success: boolean;
  connectionsDeleted: number;
  alreadyDeleted: boolean;
}

const processedDeletions = new Map<string, { code: string; timestamp: number }>();
const DEDUP_WINDOW_MS = 24 * 60 * 60 * 1000;

function hashUserId(userId: string): string {
  return crypto.createHash('sha256').update(userId).digest('hex').substring(0, 16);
}

function cleanupOldDeletions(): void {
  const now = Date.now();
  for (const [key, value] of processedDeletions.entries()) {
    if (now - value.timestamp > DEDUP_WINDOW_MS) {
      processedDeletions.delete(key);
    }
  }
}

export function parseSignedRequest(
  signedRequest: string,
  appSecret: string
): DataDeletionPayload | null {
  try {
    const [encodedSig, payload] = signedRequest.split('.', 2);
    
    if (!encodedSig || !payload) {
      logger.warn('Data deletion: Invalid signed_request format - missing signature or payload');
      return null;
    }

    const sig = Buffer.from(
      encodedSig.replace(/-/g, '+').replace(/_/g, '/'),
      'base64'
    );

    const data = JSON.parse(
      Buffer.from(
        payload.replace(/-/g, '+').replace(/_/g, '/'),
        'base64'
      ).toString('utf-8')
    ) as DataDeletionPayload;

    if (data.algorithm?.toUpperCase() !== 'HMAC-SHA256') {
      logger.warn('Data deletion: Unknown algorithm', { 
        algorithm: data.algorithm,
        expected: 'HMAC-SHA256'
      });
      return null;
    }

    const expectedSig = crypto
      .createHmac('sha256', appSecret)
      .update(payload)
      .digest();

    if (sig.length !== expectedSig.length) {
      logger.warn('Data deletion: Signature length mismatch');
      return null;
    }

    if (!crypto.timingSafeEqual(sig, expectedSig)) {
      logger.warn('Data deletion: Invalid signature - request may be tampered');
      return null;
    }

    return data;
  } catch (error) {
    logger.error('Data deletion: Error parsing signed_request', { 
      error: error instanceof Error ? error.message : 'Unknown error'
    });
    return null;
  }
}

export function generateConfirmationCode(): string {
  return crypto.randomBytes(16).toString('hex');
}

export async function handleDataDeletionRequest(
  request: DataDeletionRequest,
  appSecret: string,
  baseUrl: string,
  deleteUserData: (facebookUserId: string) => Promise<DeletionResult>
): Promise<DataDeletionResponse | null> {
  const payload = parseSignedRequest(request.signed_request, appSecret);
  
  if (!payload) {
    return null;
  }

  const { user_id } = payload;
  const userIdHash = hashUserId(user_id);

  cleanupOldDeletions();
  const existingDeletion = processedDeletions.get(user_id);
  if (existingDeletion) {
    logger.info('Data deletion: Idempotent request - already processed', {
      userIdHash,
      existingCode: existingDeletion.code,
    });
    return {
      url: `${baseUrl}/deletion-status?code=${existingDeletion.code}`,
      confirmation_code: existingDeletion.code,
    };
  }

  const confirmationCode = generateConfirmationCode();

  logger.info('Data deletion: Processing request', {
    userIdHash,
    confirmationCode,
    issuedAt: new Date(payload.issued_at * 1000).toISOString(),
  });

  try {
    const result = await deleteUserData(user_id);
    
    processedDeletions.set(user_id, { 
      code: confirmationCode, 
      timestamp: Date.now() 
    });

    if (result.alreadyDeleted) {
      logger.info('Data deletion: User data was already deleted', {
        userIdHash,
        confirmationCode,
      });
    } else {
      logger.info('Data deletion: Successfully completed', {
        userIdHash,
        confirmationCode,
        connectionsDeleted: result.connectionsDeleted,
      });
    }
  } catch (error) {
    logger.error('Data deletion: Failed to delete user data', {
      userIdHash,
      confirmationCode,
      error: error instanceof Error ? error.message : 'Unknown error',
    });
  }

  return {
    url: `${baseUrl}/deletion-status?code=${confirmationCode}`,
    confirmation_code: confirmationCode,
  };
}

export async function deleteUserDataByFacebookId(facebookUserId: string): Promise<DeletionResult> {
  const { MetaConnectionModel } = await import('../db/models/MetaConnection');
  const { CampaignModel } = await import('../db/models/campaign');
  const { AdSetModel } = await import('../db/models/ad-set');
  const { AdModel } = await import('../db/models/ad');
  const { PerformanceSnapshotModel } = await import('../db/models/performance-snapshot');
  const { OptimizationLogModel } = await import('../db/models/optimization-log');

  const userIdHash = hashUserId(facebookUserId);
  const connections = await MetaConnectionModel.find({ metaUserId: facebookUserId });
  
  if (connections.length === 0) {
    logger.info('Data deletion: No connections found for user', { userIdHash });
    return { success: true, connectionsDeleted: 0, alreadyDeleted: true };
  }

  let deletedCount = 0;

  for (const connection of connections) {
    const tenantId = connection.tenantId;
    const adAccountId = connection.adAccountId;

    const deleteResults = await Promise.allSettled([
      AdModel.deleteMany({ tenantId, adAccountId }),
      AdSetModel.deleteMany({ tenantId, adAccountId }),
      CampaignModel.deleteMany({ tenantId, adAccountId }),
      PerformanceSnapshotModel.deleteMany({ tenantId, adAccountId }),
      OptimizationLogModel.deleteMany({ tenantId }),
    ]);

    const failedDeletes = deleteResults.filter(r => r.status === 'rejected');
    if (failedDeletes.length > 0) {
      logger.warn('Data deletion: Some deletions failed', {
        userIdHash,
        failedCount: failedDeletes.length,
      });
    }

    await MetaConnectionModel.deleteOne({ _id: connection._id });
    deletedCount++;

    logger.info('Data deletion: Removed connection data', {
      userIdHash,
      tenantIdHash: hashUserId(tenantId.toString()),
      adAccountIdHash: hashUserId(adAccountId),
    });
  }

  return { success: true, connectionsDeleted: deletedCount, alreadyDeleted: false };
}

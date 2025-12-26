import dotenv from 'dotenv';
dotenv.config();

import { getSecretsManager, resetSecretsManager } from '../lib/services/secrets';
import { logger } from '../lib/utils/logger';

async function testInfisicalIntegration() {
  console.log('\n' + '='.repeat(60));
  console.log('INFISICAL INTEGRATION TEST');
  console.log('='.repeat(60) + '\n');

  const requiredEnvVars = [
    'INFISICAL_CLIENT_ID',
    'INFISICAL_CLIENT_SECRET',
    'INFISICAL_PROJECT_ID'
  ];

  console.log('1. Checking required environment variables...');
  const missingVars = requiredEnvVars.filter(v => !process.env[v]);
  
  if (missingVars.length > 0) {
    console.log('\n[SKIP] Missing Infisical credentials:');
    missingVars.forEach(v => console.log(`  - ${v}`));
    console.log('\nTo test Infisical integration:');
    console.log('1. Sign up at https://app.infisical.com');
    console.log('2. Create a project and machine identity');
    console.log('3. Set the following environment variables:');
    console.log('   - INFISICAL_CLIENT_ID');
    console.log('   - INFISICAL_CLIENT_SECRET');
    console.log('   - INFISICAL_PROJECT_ID');
    console.log('\nFalling back to .env test...\n');
    
    await testEnvFallback();
    return;
  }

  console.log('   All required variables present\n');

  try {
    console.log('2. Initializing SecretsManager...');
    resetSecretsManager();
    const secrets = getSecretsManager();
    console.log('   SecretsManager initialized\n');

    console.log('3. Testing health check...');
    const health = await secrets.healthCheck();
    console.log(`   Infisical connected: ${health.infisical}`);
    console.log(`   Env fallback available: ${health.envFallback}`);
    console.log(`   Cache size: ${health.cacheSize}\n`);

    if (!health.infisical) {
      console.log('[WARN] Infisical not connected, testing env fallback...\n');
      await testEnvFallback();
      return;
    }

    console.log('4. Testing secret retrieval...');
    const testSecrets = [
      'MONGODB_URI',
      'ENCRYPTION_KEY',
      'META_APP_ID'
    ];

    for (const secretName of testSecrets) {
      try {
        const value = await secrets.get(secretName);
        const maskedValue = value.length > 10 
          ? `${value.substring(0, 10)}...${value.substring(value.length - 4)}`
          : '***';
        console.log(`   ${secretName}: ${maskedValue}`);
      } catch (error: any) {
        console.log(`   ${secretName}: [NOT FOUND] ${error.message}`);
      }
    }

    console.log('\n5. Testing cache...');
    const cacheStats = secrets.getCacheStats();
    console.log(`   Cache size: ${cacheStats.size}`);
    console.log(`   Cache TTL: ${cacheStats.ttl / 1000}s`);
    console.log(`   Cached keys: ${cacheStats.keys.join(', ') || 'none'}\n`);

    console.log('6. Testing cache hit...');
    const startTime = Date.now();
    await secrets.get('MONGODB_URI');
    const cachedTime = Date.now() - startTime;
    console.log(`   Cached retrieval time: ${cachedTime}ms\n`);

    console.log('='.repeat(60));
    console.log('INFISICAL INTEGRATION TEST COMPLETE');
    console.log('='.repeat(60) + '\n');

  } catch (error) {
    console.error('\n[ERROR] Test failed:', error);
    process.exit(1);
  }
}

async function testEnvFallback() {
  console.log('Testing .env fallback mode...\n');

  const envSecrets = [
    'MONGODB_URI',
    'REDIS_URL',
    'ENCRYPTION_KEY',
    'META_APP_ID'
  ];

  console.log('Environment variables status:');
  for (const key of envSecrets) {
    const value = process.env[key];
    if (value) {
      const masked = value.length > 10 
        ? `${value.substring(0, 10)}...` 
        : '***';
      console.log(`   ${key}: ${masked}`);
    } else {
      console.log(`   ${key}: [NOT SET]`);
    }
  }

  console.log('\n[INFO] When Infisical is not configured, SecretsManager');
  console.log('       will automatically fall back to process.env values.\n');

  console.log('='.repeat(60));
  console.log('ENV FALLBACK TEST COMPLETE');
  console.log('='.repeat(60) + '\n');
}

testInfisicalIntegration().catch(console.error);

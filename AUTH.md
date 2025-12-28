# Shothik AI - Authentication Flow

This document describes the authentication flow for the BFF (Backend-for-Frontend) proxy layer.

## Overview

The BFF proxy acts as a secure gateway between the frontend and production backend (`prod-api.shothik.ai`). All authenticated requests flow through this layer, which validates JWTs, enriches logs, and forwards requests to upstream services.

## Auth Flow Sequence

```
┌──────────┐      ┌─────────────┐      ┌───────────────┐      ┌──────────────┐
│ Frontend │      │  BFF Proxy  │      │ Auth Module   │      │ prod-api     │
│          │      │ (Next.js)   │      │ (src/lib/auth)│      │ (upstream)   │
└────┬─────┘      └──────┬──────┘      └───────┬───────┘      └──────┬───────┘
     │                   │                     │                     │
     │ 1. Request with   │                     │                     │
     │    Authorization: │                     │                     │
     │    Bearer <JWT>   │                     │                     │
     ├──────────────────►│                     │                     │
     │                   │                     │                     │
     │                   │ 2. Extract token    │                     │
     │                   ├────────────────────►│                     │
     │                   │                     │                     │
     │                   │ 3. Verify JWT       │                     │
     │                   │    (JWT_SECRET)     │                     │
     │                   │◄────────────────────┤                     │
     │                   │                     │                     │
     │                   │ 4. AuthContext      │                     │
     │                   │    {user, isAuth}   │                     │
     │                   │◄────────────────────┤                     │
     │                   │                     │                     │
     │                   │ 5. Log authenticated│                     │
     │                   │    request context  │                     │
     │                   │    (userId, email)  │                     │
     │                   │                     │                     │
     │                   │ 6. Forward request  │                     │
     │                   │    with same token  │                     │
     │                   ├─────────────────────┼────────────────────►│
     │                   │                     │                     │
     │                   │ 7. Upstream response│                     │
     │                   │◄─────────────────────────────────────────┤
     │                   │                     │                     │
     │ 8. Response       │                     │                     │
     │◄──────────────────┤                     │                     │
     │                   │                     │                     │
```

## Headers

### Required for Authenticated Requests

| Header | Value | Description |
|--------|-------|-------------|
| `Authorization` | `Bearer <JWT>` | JWT token issued by shothik-auth-service |
| `Content-Type` | `application/json` | Required for POST requests |

### Optional Headers

| Header | Value | Description |
|--------|-------|-------------|
| `X-Request-ID` | UUID | Client-provided request ID for tracing |
| `X-Idempotency-Key` | UUID | Prevents duplicate processing (24h window) |

## Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `JWT_SECRET` | Yes (primary) | Secret key for JWT verification |
| `NEXTAUTH_SECRET` | Fallback | Used if JWT_SECRET not set |
| `NODE_ENV` | Yes | Set to `development` for dev helpers |
| `LOG_LEVEL` | No | Log verbosity: `debug`, `info`, `warn`, `error` |

## JWT Claims (Expected Payload)

The JWT payload from `shothik-auth-service` contains:

```typescript
interface AuthUser {
  _id: string;        // User's MongoDB ObjectId
  email: string;      // User's email address
  package: string;    // Subscription tier (e.g., "free", "pro", "enterprise")
  is_verified: boolean; // Email verification status
  role: string;       // User role: "user" | "admin"
}
```

### Example Decoded Token

```json
{
  "_id": "507f1f77bcf86cd799439011",
  "email": "user@example.com",
  "package": "pro",
  "is_verified": true,
  "role": "user",
  "iat": 1735123456,
  "exp": 1735209856
}
```

## Error Responses

### 401 Unauthorized

Returned when authentication fails. The response includes:

```json
{
  "success": false,
  "error": "Please log in to continue",
  "code": "AUTH_ERROR",
  "request_id": "ba6e6e37"
}
```

### Auth Failure Reasons (Logged, Not Exposed)

| Reason | Logged As | Description |
|--------|-----------|-------------|
| Missing token | `missing_token` | No Authorization header |
| Invalid format | `invalid_format` | Not `Bearer <token>` format |
| Malformed JWT | `malformed_token` | Cannot decode token |
| Invalid signature | `invalid_signature` | JWT_SECRET mismatch |
| Expired token | `token_expired` | Token past expiry time |

**Security Note**: Raw tokens are never logged. Only the failure reason and request metadata are recorded.

## Circuit Breaker Behavior

The circuit breaker explicitly **excludes 401 errors** from failure counting:

- 401 (Unauthorized) → `circuitBreakerAffected: false`
- 5xx (Server errors) → Circuit breaker failure count incremented
- Timeout → Circuit breaker failure count incremented

This ensures client authentication mistakes don't trigger circuit breaker protection for healthy upstream services.

---

## Local Development Testing

### Option 1: Dev-Only Test Token Endpoint

In development (`NODE_ENV=development`), a test token endpoint is available:

```bash
# Generate a test JWT
curl http://localhost:5000/api/dev/auth/test-token \
  -H "Content-Type: application/json" \
  -d '{"email": "test@example.com", "package": "pro"}'

# Response:
{
  "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "expiresIn": "24h",
  "user": { "_id": "dev-user-123", "email": "test@example.com", ... }
}
```

Then use the token:

```bash
curl http://localhost:5000/api/paraphrase/api/paraphraseV2 \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"text": "Test authenticated request", "mode": "fluency"}'
```

**Warning**: This endpoint is disabled in production and protected by a feature flag.

### Option 2: Use Production Auth Service

1. Login via the production auth flow to get a real JWT
2. Copy the token from browser DevTools → Network → Request Headers
3. Use the token in local API calls

---

## Frontend Integration Guide

### Attaching JWT to BFF Calls

The frontend should attach the JWT to all authenticated BFF calls:

```typescript
// Example: Using fetch with JWT
const response = await fetch('/api/paraphrase/api/paraphraseV2', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
    'Authorization': `Bearer ${authToken}`, // JWT from login
  },
  body: JSON.stringify({
    text: 'Your text here',
    mode: 'fluency',
  }),
});
```

### Using with React Query or Axios

```typescript
// Axios interceptor example
import axios from 'axios';

const api = axios.create({ baseURL: '/api' });

api.interceptors.request.use((config) => {
  const token = getAuthToken(); // From your auth state/storage
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});
```

### Verifying Authenticated Calls

1. **Network Inspector**: Open DevTools → Network tab
2. **Check Request Headers**: Verify `Authorization: Bearer ...` is present
3. **Check Response**: 
   - 200 → Authenticated successfully
   - 401 → Token missing/invalid/expired
4. **Check Server Logs**: Look for `authenticated_request` log entry with `userId`

### Where to Plug In Login Flow

The frontend login flow should:
1. Call the auth-service `/login` endpoint
2. Store the returned JWT (localStorage, cookie, or state)
3. Attach JWT to all subsequent BFF API calls
4. Handle 401 responses by redirecting to login

---

## Dev vs Prod Routing

### Environment-Aware Service Routing

The BFF proxy uses **environment-aware routing** to direct requests to different backend services based on `NODE_ENV`.

| Environment | Paraphrase Requests | Other Requests |
|-------------|---------------------|----------------|
| `development` | Local FastAPI service (`http://localhost:8000`) | Production API (`prod-api.shothik.ai`) |
| `production` | Production API (`prod-api.shothik.ai`) | Production API (`prod-api.shothik.ai`) |

### How It Works

```
Development Mode (NODE_ENV=development + PARAPHRASE_SERVICE_URL set):
┌──────────┐      ┌─────────────┐      ┌────────────────────┐
│ Frontend │─────►│  BFF Proxy  │─────►│ Local FastAPI      │
│          │      │             │      │ (localhost:8000)   │
└──────────┘      │  Transforms │      │ /api/v1/paraphrase │
                  │  endpoint   │      └────────────────────┘
                  └─────────────┘

Production Mode (NODE_ENV=production):
┌──────────┐      ┌─────────────┐      ┌────────────────────┐
│ Frontend │─────►│  BFF Proxy  │─────►│ prod-api.shothik.ai│
│          │      │             │      │ /api/paraphraseV2  │
└──────────┘      │  Validates  │      └────────────────────┘
                  │  prod token │
                  └─────────────┘
```

### Environment Variables for Routing

| Variable | Environment | Value | Description |
|----------|-------------|-------|-------------|
| `PARAPHRASE_SERVICE_URL` | development | `http://localhost:8000` | Routes paraphrase to local FastAPI |
| `NEXT_PUBLIC_API_BASE_URL` | production | `https://prod-api.shothik.ai` | Default production API |

### Endpoint Transformation (Dev Only)

When routing to the local FastAPI service, the BFF transforms endpoints:

| BFF Endpoint | Local FastAPI Endpoint |
|--------------|------------------------|
| `/api/paraphraseV2` | `/api/v1/paraphrase` |
| `/api/paraphrase-for-tagging` | `/api/v1/paraphrase` |

### Service Names in Logs

The logs reflect which service is being used:

| Log Field | Development | Production |
|-----------|-------------|------------|
| `service` | `paraphrase-local` | `prod-api-paraphrase` |

### Config Validation (Soft Failure)

In **development mode**, if `PARAPHRASE_SERVICE_URL` is missing or invalid:
- Paraphrase routes return **503 Service Not Configured** (not a crash)
- Logs emit an `error` level message: `paraphrase_config_invalid`
- Other routes and the app continue working normally

This prevents a mis-set env var from blocking all development work.

### Contract Tests

Run the routing contract tests to verify correct behavior:

```bash
npm run test:contract
```

Tests verify:
- Dev config → routes to `paraphrase-local`
- Prod config → routes to `prod-api-paraphrase`
- Invalid config → returns clear error message

Test file: `tests/contract/paraphrase-routing.test.ts`

### Important: Token Validation Differences

- **Development Mode**: Local FastAPI service trusts dev tokens. No production auth required.
- **Production/Staging Mode**: Production API requires production-issued tokens. Dev tokens will be rejected with 401.

### When to Use Each Mode

| Mode | Use Case |
|------|----------|
| **Development** (`NODE_ENV=development`) | Local development, fast iteration, testing new features |
| **Production** (`NODE_ENV=production`) | Production deployments, staging environments that talk to prod API |

### Configuring Staging Environment

For staging environments that point at production API:
1. Set `NODE_ENV=production` (or remove `PARAPHRASE_SERVICE_URL`)
2. Disable dev auto-login: `NEXT_PUBLIC_DEV_AUTO_LOGIN=false`
3. Users must log in with real production credentials

---

## Known Assumptions & Open Questions

### Assumptions

1. **JWT Algorithm**: HS256 (HMAC with SHA-256)
2. **Token Lifetime**: Set by auth-service (assumed 24h)
3. **Claim Names**: `_id`, `email`, `package`, `is_verified`, `role`
4. **No Refresh Tokens**: Currently expecting full re-auth on expiry

### Open Questions for Auth Team

1. What is the exact token lifetime/expiry policy?
2. Is there a refresh token flow we should implement?
3. Should the BFF cache decoded tokens briefly for performance?
4. Are there additional claims (permissions, org_id) to expect?
5. What's the logout/token revocation strategy?

---

## Files Reference

| File | Purpose |
|------|---------|
| `src/lib/auth/types.ts` | AuthUser, AuthContext type definitions |
| `src/lib/auth/verify-token.ts` | JWT verification logic |
| `src/lib/auth/index.ts` | Clean exports |
| `src/lib/api/proxy.ts` | BFF proxy with auth integration |
| `src/lib/api/client.ts` | Environment-aware service routing |
| `src/lib/api/circuit-breaker.ts` | Circuit breaker with environment-aware service names |
| `src/app/api/dev/auth/test-token/route.ts` | Dev-only test token generator |
| `src/lib/db/connection.ts` | MongoDB connection utility |
| `src/lib/db/models/` | Mongoose models for paraphrase features |
| `src/lib/api/local-handlers.ts` | Dev-only local API handlers |

---

## Local Handlers (Dev Only)

In development mode, certain paraphrase supporting APIs use **local MongoDB handlers** instead of proxying to production. This allows the paraphrase page to work without relying on production APIs.

### Endpoints with Local Handlers

| Endpoint | Handler | Fallback Behavior |
|----------|---------|-------------------|
| `/api/paraphrase/api/files/file-histories` | `handleFileHistoriesGet` | Returns empty `{ files: [], total: 0 }` |
| `/api/paraphrase/api/modes/custom-modes` | `handleCustomModesGet/Post` | Returns empty `{ modes: [] }` |
| `/api/auto-freeze/disabled-terms` | `handleAutoFreezeTermsGet` | Returns empty `{ terms: [] }` |
| `/api/paraphrase/api/history` | `handleHistoryGet` | Returns empty `{ history: [], total: 0 }` |

### How It Works

```
Development Mode (shouldUseLocalHandler() = true):
┌──────────┐      ┌─────────────┐      ┌────────────────────┐
│ Frontend │─────►│  BFF Route  │─────►│ Local Handler      │
│          │      │             │      │ (MongoDB or empty) │
└──────────┘      │  Checks env │      └────────────────────┘
                  └─────────────┘

Production Mode:
┌──────────┐      ┌─────────────┐      ┌────────────────────┐
│ Frontend │─────►│  BFF Route  │─────►│ prod-api.shothik.ai│
│          │      │             │      │ (Production API)   │
└──────────┘      │  Proxies    │      └────────────────────┘
                  └─────────────┘
```

### Graceful Degradation

The local handlers are designed to **never crash**:

1. **No MongoDB configured**: Returns empty data with 200 status
2. **Invalid MongoDB URI**: Logs error, returns empty data with 200 status
3. **No authentication**: Returns empty data with 200 status (allows page to load)

### MongoDB Configuration

To enable data persistence in development, set `MONGODB_URI`:

```bash
# Format: mongodb+srv://YOUR_USERNAME:YOUR_PASSWORD@YOUR_CLUSTER.mongodb.net/database
MONGODB_URI=mongodb+srv://YOUR_USERNAME:YOUR_PASSWORD@YOUR_CLUSTER.mongodb.net/YOUR_DATABASE
```

If `MONGODB_URI` is missing or invalid, the handlers return empty data instead of failing.

### Mongoose Models

| Model | Collection | Purpose |
|-------|------------|---------|
| `ParaphraseHistory` | `paraphrasehistories` | User paraphrase history |
| `FileHistory` | `filehistories` | Uploaded file history |
| `CustomMode` | `custommodes` | User custom paraphrase modes |
| `AutoFreezeTerm` | `autofreezeterms` | Disabled auto-freeze terms |

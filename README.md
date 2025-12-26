# Shothik AI - Meta Ads Optimization Backend

A TypeScript backend library for Meta (Facebook) ads optimization, providing MongoDB and Redis database layer with models, middleware, and utilities. Designed for B2B marketing agencies in South Asia (Bangladesh, Pakistan, India) with local currency support.

## Features

- **Multi-tenant architecture** for marketing agencies managing multiple client accounts
- **Meta OAuth integration** with encrypted token storage (AES-256-GCM)
- **Campaign sync** from Meta Marketing API
- **AI optimization engine** with decision logic and statistical analysis
- **Local currency support** for BDT, PKR, INR
- **Data deletion callback** for Meta app compliance
- **Legal pages server** for Meta App Review submission

## Project Structure

```
lib/
├── db/           # Database layer (MongoDB/Mongoose models, Redis client)
│   ├── models/   # Mongoose models: Tenant, Campaign, AdSet, Ad, etc.
│   ├── client.ts # MongoDB connection management
│   ├── redis.ts  # Redis client
│   └── index.ts  # Database initialization
├── middleware/   # Express middleware (auth, rate-limit, error-handler)
├── services/     # Meta API services (OAuth, sync)
│   └── secrets/  # Infisical secrets management
├── optimization/ # Decision engine and statistical analysis
├── utils/        # Validators, crypto, logger
└── webhooks/     # Meta webhook handlers (data-deletion-callback.ts)

public/           # Static legal pages
├── privacy-policy.html
├── terms-of-service.html
├── data-deletion.html
└── app-icon.png  # 1024x1024 app icon for Meta

docs/             # Documentation
├── meta-app-review-submission.md  # Complete submission guide
└── testing-instructions.md        # For Meta reviewers

examples/         # API route examples (Next.js reference implementations)
scripts/          # Test and utility scripts
server.ts         # Legal pages HTTP server
```

## Quick Start

### Prerequisites

- Node.js 20+
- MongoDB Atlas account (or local MongoDB)
- Redis/Upstash account (or local Redis)

### Installation

```bash
npm install
```

### Environment Variables

Copy `.env.example` to `.env` and configure:

```env
MONGODB_URI=mongodb+srv://...
REDIS_URL=rediss://...
ENCRYPTION_KEY=<64-char-hex-key>
META_APP_ID=<your-meta-app-id>
META_APP_SECRET=<your-meta-app-secret>
NEXTAUTH_SECRET=<jwt-secret>
APP_BASE_URL=https://shothik.ai  # For production
```

### Run Legal Pages Server

```bash
npm run server
```

Available at:
- `/privacy-policy` - Privacy policy
- `/terms-of-service` - Terms of service
- `/data-deletion` - Data deletion instructions
- `POST /api/facebook/data-deletion` - Meta data deletion callback

### Run Tests

```bash
npm run test:all        # All tests
npm run test:validators # Validation utilities only
npm run test:db         # Database connectivity
```

## Database Models

| Model | Purpose |
|-------|---------|
| Tenant | Multi-tenant organization |
| MetaConnection | Facebook OAuth connections (encrypted tokens) |
| Campaign | Ad campaigns |
| AdSet | Ad sets with targeting |
| Ad | Individual ads with creative |
| OptimizationLog | Optimization history |
| PerformanceSnapshot | Performance metrics |
| GeneratedCopy | AI-generated ad copy |
| WebsiteAudit | Website analysis |

## Meta App Review

See `docs/meta-app-review-submission.md` for complete guide including:
- Use case descriptions
- Permission justifications
- Screencast script
- Pre-submission checklist

### Production URLs

| Setting | URL |
|---------|-----|
| Privacy Policy URL | `https://shothik.ai/privacy-policy` |
| Terms of Service URL | `https://shothik.ai/terms-of-service` |
| Data Deletion Callback | `https://shothik.ai/api/facebook/data-deletion` |
| Data Deletion Instructions | `https://shothik.ai/data-deletion` |

## Security

- OAuth tokens encrypted with AES-256-GCM
- All data transmitted over HTTPS/TLS
- Data deletion callback with 24h idempotency
- Hashed user IDs in logs (not raw Facebook IDs)

## Scripts

| Command | Description |
|---------|-------------|
| `npm run build` | Compile TypeScript |
| `npm run server` | Run legal pages server |
| `npm run test:all` | Run all tests |
| `npm run test:validators` | Test validation utilities |
| `npm run test:db` | Test database connectivity |
| `npm run list:tasks` | Validate model implementations |

## API Examples

See `examples/api/` for Next.js API route reference implementations.

## Contributing

See `CONTRIBUTING.md` for guidelines.

## License

Proprietary - Shothik AI

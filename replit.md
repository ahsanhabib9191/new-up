# Shothik AI - Full Stack Platform

## Overview
Shothik AI is a comprehensive AI-powered marketing automation and content creation platform. It integrates advanced AI capabilities for optimizing Meta (Facebook) ad campaigns and offers a suite of content tools for generating, refining, and analyzing text. The platform aims to provide a full-stack solution for marketers and content creators, leveraging a modern tech stack for scalability and performance.

## User Preferences
I prefer simple language and clear, concise explanations. I want iterative development with frequent, small updates rather than large, infrequent ones. Please ask for my approval before implementing any major changes or architectural shifts. Do not make changes to the `lib/db/models` folder, and do not modify the `public/legal/privacy.md` file. I value detailed explanations of complex features but prefer high-level summaries for routine tasks.

## System Architecture
The platform is built with Next.js 16 (App Router) and TypeScript, utilizing a Backend-for-Frontend (BFF) proxy pattern for secure and resilient communication with production services.

### UI/UX Decisions
- **Styling**: Tailwind CSS v4, Radix UI, Shadcn/ui for components, and Framer Motion for animations.
- **Design Approach**: Focus on a clean, intuitive interface for visual campaign building and content editing.

### Technical Implementations
- **State Management**: Redux Toolkit for global state, React Query for server state.
- **Database**: MongoDB with Mongoose for ORM, Redis for caching and real-time data.
- **Authentication**: JWT-based authentication, integrated with Meta OAuth for Facebook Business accounts.
- **Microservices**: A Python FastAPI microservice (Paraphrase Service) handles advanced natural language processing tasks.
- **API Client Features**: Implements circuit breakers, retry logic with exponential backoff, request timeouts, and UUID-based request tracking for robustness.
- **Security Middleware**: Includes Redis-backed rate limiting (per-user, per-IP, global), idempotency checks, Zod-based input validation, cost tracking with daily limits, and feature flags for controlled rollouts.
- **Production Infrastructure**: Features structured JSON logging, Redis-persistent circuit breakers, retry budget tracking, and content-based deduplication for efficiency and observability.

### Feature Specifications
- **Marketing Automation**: AI-powered URL analysis, visual campaign builder for Meta ads, AI media generation, and Meta ads account integration.
- **Content Tools**: AI humanizer, plagiarism detection, grammar checker, multi-language translator, and text summarizer.

### System Design Choices
- **BFF Proxy**: Centralizes API communication, enhances security, and provides a single point of entry for frontend requests.
- **Scalability**: Designed for autoscaling deployments with Redis for shared state across instances.
- **Resilience**: Incorporates circuit breakers, retry mechanisms, and health checks at multiple levels (client, microservice, proxy).
- **Observability**: Comprehensive structured logging and request tracing facilitate debugging and monitoring.

## External Dependencies
- **MongoDB**: Primary NoSQL database (via MongoDB Atlas).
- **Neo4j**: Graph database (via Neo4j Aura) for vector-based semantic similarity search and user data (history, custom modes, auto-freeze terms).
- **Redis**: Caching, rate limiting, idempotency, circuit breaker state, cost tracking, and embedding cache.
- **Meta (Facebook) Graph API**: For marketing automation and ad campaign management.
- **GitHub Models**: Primary LLM provider for the Paraphrase Service (Llama 3.1 8B).
- **Ollama Cloud**: Secondary LLM provider for text generation.
- **OpenRouter**: Fallback LLM provider and embedding provider (text-embedding-3-small).

## LLM Provider Chain
The Paraphrase Service uses a fallback chain for resilience:

| Priority | Provider | Model | Use Case |
|----------|----------|-------|----------|
| 1 | GitHub Models | Llama 3.1 8B | Primary text generation |
| 2 | Ollama Cloud | llama3.2:8b | Secondary text generation |
| 3 | OpenRouter | meta-llama/llama-3.1-8b-instruct | Fallback text generation |

## Embedding Provider Chain
For semantic similarity and vector search:

| Priority | Provider | Model | Dimensions |
|----------|----------|-------|------------|
| 1 | GitHub Models | text-embedding-3-small | 1536 |
| 2 | Ollama Cloud | all-minilm | 384 |
| 3 | OpenRouter | openai/text-embedding-3-small | 1536 |

Embeddings are cached in Redis with 24-hour TTL for performance.

## Neo4j Integration

### Architecture
- **FastAPI (Paraphrase Service)**: Uses Neo4j for vector similarity search via `VectorRetriever` class
- **Next.js BFF**: Uses Neo4j for user data (history, custom modes, auto-freeze terms) with MongoDB fallback

### Vector Search Configuration
- **Index**: `sentence_embedding_index` on `Sentence` nodes
- **Embedding Property**: `embedding` (1536 dimensions from OpenAI text-embedding-3-small)
- **Similarity Metric**: Cosine similarity

### Neo4j Node Types
- `User`: Platform users with `id` property
- `Sentence`: Paraphrase candidates with `text`, `embedding`, `mode` properties
- `ParaphraseHistory`: User paraphrase history linked via `HAS_HISTORY`
- `CustomMode`: User-defined paraphrase modes linked via `HAS_MODE`
- `AutoFreezeTerm`: Terms to preserve during paraphrasing linked via `HAS_FREEZE_TERM`
- `FileHistory`: Uploaded file history linked via `HAS_FILE`

### Key Files
- `services/paraphrase/core/neo4j_client.py`: FastAPI Neo4j client with vector retriever
- `src/lib/db/neo4j-client.ts`: Next.js BFF Neo4j driver wrapper
- `src/lib/db/neo4j-repositories.ts`: Repository pattern for Neo4j data access
- `src/lib/api/local-handlers.ts`: BFF handlers with Neo4j primary, MongoDB fallback

## Dev vs Prod Routing

The BFF uses environment-aware routing for paraphrase endpoints:

| Environment | Paraphrase Routes | Service Name in Logs |
|-------------|-------------------|----------------------|
| `development` | Local FastAPI (`localhost:8000`) | `paraphrase-local` |
| `production` | `prod-api.shothik.ai` | `prod-api-paraphrase` |

**Key Environment Variables:**
- `PARAPHRASE_SERVICE_URL=http://localhost:8000` - Enables local routing in development
- `NODE_ENV=development` - Must be set for local routing

Mode mapping transforms frontend modes (e.g., `fluency`) to backend modes (e.g., `fluent`).

## Socket.IO Real-Time Streaming

The paraphrase service supports real-time streaming via Socket.IO for progressive UI updates.

### Architecture
- **Backend**: Python-socketio AsyncServer wrapped around FastAPI ASGI app
- **Frontend**: socket.io-client connects to `NEXT_PUBLIC_PARAPHRASE_SOCKET_URL` in development
- **BFF Proxy**: Transforms `socketId`/`eventId` to snake_case for Python backend

### Socket Events
| Event | Payload | Description |
|-------|---------|-------------|
| `paraphrase-plain` | string chunk or `:end:` | Streamed text chunks |
| `paraphrase-tagging` | JSON with index/eventId/data | Word-level change tagging |
| `paraphrase-synonyms` | JSON with index/eventId/data | Synonym suggestions |
| `paraphrase-error` | JSON with error/eventId | Error notifications |

### Key Files
- `services/paraphrase/core/socket_manager.py`: Socket.IO server and event emitters
- `services/paraphrase/core/stream_processor.py`: Orchestrates streaming of text, tagging, and synonyms
- `services/paraphrase/routes/paraphrase.py`: Triggers streaming via background task

### Environment Variables
- `NEXT_PUBLIC_PARAPHRASE_SOCKET_URL=http://localhost:8000` - Socket.IO server URL in development

For complete authentication and routing documentation, see [AUTH.md](./AUTH.md).
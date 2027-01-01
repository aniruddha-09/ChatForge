# ⚡ ChatForge — Multi-Model AI Chat Platform

A full-stack platform for chatting with multiple AI models, comparing responses side-by-side, and tracking usage analytics. Supports OpenAI, Anthropic, Google Gemini, Mistral, and local Ollama models through a unified interface.

## Features

### Core Chat
- **Multi-model support** — Switch between 15+ models from 5 providers on the fly
- **Real-time streaming** — SSE-based token streaming for all providers
- **Conversation management** — Create, search, archive, pin conversations
- **Markdown rendering** — Full markdown with syntax-highlighted code blocks
- **Message rating** — Rate AI responses with a 5-star system

### Model Comparison
- **Side-by-side comparison** — Query 2-5 models simultaneously with the same prompt
- **Streaming comparison** — Watch models respond in real-time
- **Performance metrics** — Compare latency, token usage, and cost per response

### Prompt Templates
- **Built-in templates** — Code Review, ELI5, Blog Writer, Debug Helper, Summarizer, Translator
- **Custom templates** — Create, edit, and organize your own prompt templates
- **Usage tracking** — See which templates you use most

### Analytics & Cost Tracking
- **Usage dashboard** — Messages per day, provider distribution, top models
- **Cost estimation** — Per-model pricing with real-time cost tracking
- **Latency monitoring** — Track response times across providers

### API Key Management
- **Per-user keys** — Store your own API keys for each provider
- **Encrypted storage** — Keys encrypted at rest
- **Fallback system** — User keys override environment defaults

### Export
- **Multi-format export** — JSON, Markdown, CSV
- **Full conversation history** — Export all conversations with metadata

## Tech Stack

### Backend
- **FastAPI** — Async Python web framework
- **SQLite + aiosqlite** — Lightweight async database
- **Redis** — Caching with graceful fallback
- **JWT Auth** — Secure authentication with passlib + python-jose
- **slowapi** — Rate limiting (60 req/min)
- **httpx** — Async HTTP client for LLM API calls

### Frontend
- **React 18** — UI framework
- **Vite** — Build tool
- **TailwindCSS** — Utility-first styling (dark mode)
- **Zustand** — State management
- **Recharts** — Analytics charts
- **Framer Motion** — Animations
- **react-markdown** — Markdown rendering with syntax highlighting

### Infrastructure
- **Docker** — Multi-container deployment
- **GitHub Actions** — CI/CD pipeline
- **Nginx** — Frontend serving with API proxy

## Quick Start

### Prerequisites
- Python 3.11+
- Node.js 20+
- Redis (optional, for caching)

### Backend Setup
```bash
cd backend
pip install -r requirements.txt

# Set environment variables
export CHATFORGE_JWT_SECRET="your-secret-key"
export CHATFORGE_OPENAI_API_KEY="sk-..."      # Optional
export CHATFORGE_ANTHROPIC_API_KEY="sk-ant-..." # Optional
export CHATFORGE_GOOGLE_API_KEY="AIza..."      # Optional

# Run
uvicorn app.main:app --reload --port 8000
```

### Frontend Setup
```bash
cd frontend
npm install
npm run dev
```

### Docker Deployment
```bash
# Set your API keys in .env file
cp .env.example .env

# Build and run
docker compose up -d
```

Access the app at `http://localhost:3000`

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/auth/register` | Create account |
| POST | `/api/auth/login` | Sign in |
| GET | `/api/providers` | List available providers |
| GET | `/api/models` | List all models |
| POST | `/api/chat` | Send message (non-streaming) |
| POST | `/api/chat/stream` | Send message (streaming SSE) |
| POST | `/api/compare` | Compare models (non-streaming) |
| POST | `/api/compare/stream` | Compare models (streaming SSE) |
| GET | `/api/conversations` | List conversations |
| POST | `/api/conversations` | Create conversation |
| GET | `/api/templates` | List prompt templates |
| POST | `/api/templates` | Create template |
| GET | `/api/analytics` | Usage statistics |
| POST | `/api/export` | Export conversations |
| GET/PUT | `/api/settings` | User settings |
| GET/POST/DELETE | `/api/keys` | API key management |

## Supported Models

| Provider | Models |
|----------|--------|
| OpenAI | GPT-4o, GPT-4o Mini, GPT-4 Turbo, GPT-3.5 Turbo |
| Anthropic | Claude Sonnet 4, Claude Haiku 3.5, Claude Opus 4 |
| Google | Gemini 1.5 Pro, Gemini 1.5 Flash |
| Mistral | Mistral Large, Mistral Small, Mistral Nemo |
| Ollama | Llama 3, Mistral, Gemma 2, Qwen 2.5, Phi-3 |

## Running Tests

```bash
cd backend
python -m pytest tests/ -v
```

## Project Structure

```
ChatForge/
├── backend/
│   ├── app/
│   │   ├── api/routes.py          # All API endpoints
│   │   ├── core/
│   │   │   ├── auth.py            # JWT authentication
│   │   │   ├── cache.py           # Redis caching
│   │   │   ├── config.py          # Settings management
│   │   │   └── database.py        # SQLite setup
│   │   ├── models/schemas.py      # Pydantic models
│   │   ├── services/
│   │   │   ├── analytics.py       # Usage statistics
│   │   │   ├── chat.py            # Chat with streaming
│   │   │   ├── comparison.py      # Side-by-side comparison
│   │   │   ├── export.py          # Multi-format export
│   │   │   └── providers.py       # LLM provider abstraction
│   │   └── utils/
│   │       ├── crypto.py          # API key encryption
│   │       └── logger.py          # Logging setup
│   ├── tests/
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/client.js          # API client with SSE streaming
│   │   ├── components/
│   │   │   ├── Layout.jsx         # Sidebar + navigation
│   │   │   ├── MessageBubble.jsx  # Chat message rendering
│   │   │   └── ModelSelector.jsx  # Model picker dropdown
│   │   ├── pages/
│   │   │   ├── ChatPage.jsx       # Main chat interface
│   │   │   ├── ComparePage.jsx    # Side-by-side comparison
│   │   │   ├── TemplatesPage.jsx  # Prompt template management
│   │   │   ├── AnalyticsPage.jsx  # Usage analytics dashboard
│   │   │   └── SettingsPage.jsx   # API keys & preferences
│   │   └── store/useStore.js      # Zustand state management
│   └── package.json
├── docker-compose.yml
├── Dockerfile.backend
├── Dockerfile.frontend
└── README.md
```

## License

MIT

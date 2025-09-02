# Grogu v1 — Intelligent Scheduling Copilot

An AI-powered personal scheduling assistant backend built with FastAPI, MongoDB, and OpenAI function calling. Grogu integrates with Apple Calendar and Reminders via CalDAV to manage your schedule through natural language.

---

## Architecture

```
grogu/
├── api/                  # FastAPI routes, dependencies, error handlers
├── ai/
│   ├── engine.py         # Conversation engine (OpenAI + tool loop)
│   ├── tool_registry.py  # Abstract BaseTool + ToolRegistry
│   └── tools.py          # Concrete tool implementations
├── core/
│   ├── config.py         # Pydantic Settings (env-based)
│   ├── database.py       # Motor async MongoDB connection
│   └── exceptions.py     # Typed exception hierarchy
├── domain/
│   └── entities.py       # Pure dataclass domain objects
├── integrations/
│   ├── protocols.py      # CalendarClient / RemindersClient protocols
│   ├── apple_calendar.py # CalDAV calendar client
│   └── apple_reminders.py# CalDAV reminders client
├── models/
│   └── schemas.py        # Pydantic v2 request/response schemas
├── repositories/         # Async MongoDB CRUD (Motor)
├── services/
│   ├── auth_service.py   # JWT auth + bcrypt passwords
│   ├── chat_service.py   # Orchestrates engine + memory
│   └── scheduling_service.py # Smart time-slot algorithm
├── tests/
│   ├── unit/             # Scheduling, tools, auth, registry tests
│   └── integration/      # End-to-end chat flow tests
└── main.py               # App factory + lifespan bootstrap
```

**Design principles:** Clean architecture with dependency injection via Protocol-based interfaces. Domain entities are pure dataclasses with zero framework dependencies. Repositories are async-first with Motor. All Apple CalDAV calls run in `asyncio.to_thread()` so the event loop never blocks. The AI layer uses a tool registry pattern — tools are independently testable and contain no LLM logic. Integration clients inherit from a shared `_BaseCalDAVClient` to eliminate duplication.

---

## How Tool Calling Works

1. User sends a message to `POST /api/v1/chat/`
2. The `ConversationEngine` builds a system prompt (with user preferences from memory) and sends the conversation to OpenAI with all registered tools
3. If OpenAI returns `tool_calls`, the engine executes each tool via `ToolRegistry.get(name).execute(**args)`
4. Tool results are fed back into OpenAI for a follow-up response
5. This loop repeats up to 5 iterations until OpenAI returns a plain text reply
6. All messages (user, assistant, tool) are persisted to MongoDB

**Registered tools:**

| Tool | Description |
|------|-------------|
| `create_calendar_event` | Creates an event on Apple Calendar |
| `get_calendar_events` | Reads events within a date range |
| `create_reminder` | Creates an Apple Reminder |
| `get_reminders` | Lists current reminders |
| `suggest_time_slots` | Finds optimal free slots using the scheduling algorithm |

---

## Scheduling Algorithm

When the user asks to schedule something (e.g., "Schedule gym this week"), the `SuggestTimeSlotsTool` calls `SchedulingService.find_available_slots()`:

1. **Fetch** all existing calendar events for the requested date range
2. **Generate** candidate time slots at 30-minute intervals within configured working hours
3. **Filter** out any slot that overlaps with an existing event
4. **Score** remaining slots based on:
   - Morning preference (9 AM–12 PM scores highest)
   - Buffer time — slots with 30+ minutes of free time before/after score higher
   - Earlier-in-day tiebreaker
5. **Return** the top 5 slots sorted by score

The user confirms which slot they want, and Grogu books it.

---

## Apple CalDAV Setup

Grogu connects to iCloud Calendar and Reminders using CalDAV (no native macOS APIs required — works from any server).

1. Go to [appleid.apple.com](https://appleid.apple.com) → Sign-In and Security → App-Specific Passwords
2. Generate a new app-specific password for "Grogu"
3. Set these environment variables:

```bash
APPLE_CALDAV_URL=https://caldav.icloud.com
APPLE_CALDAV_USERNAME=your-apple-id@icloud.com
APPLE_CALDAV_APP_PASSWORD=xxxx-xxxx-xxxx-xxxx
```

The app will attempt to connect at startup. If CalDAV is unreachable, Grogu starts in offline mode with calendar features disabled.

---

## API Endpoints

### Auth
| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/v1/auth/register` | Register user → JWT token |
| POST | `/api/v1/auth/login` | Login → JWT token |
| GET | `/api/v1/auth/me` | Current user info |

### Chat (AI)
| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/v1/chat/` | Send message → AI response + tool calls |

### Calendar (Direct)
| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/v1/calendar/events?start=...&end=...` | List events |
| POST | `/api/v1/calendar/events` | Create event |

### Reminders (Direct)
| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/v1/reminders/` | List reminders |
| POST | `/api/v1/reminders/` | Create reminder |

### Health
| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Service health check |

---

## Example Requests

**Register:**
```bash
curl -X POST http://localhost:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"dheemanth@example.com","name":"Dheemanth","password":"securepass123","timezone":"America/Los_Angeles"}'
```

**Chat:**
```bash
curl -X POST http://localhost:8000/api/v1/chat/ \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"message":"Schedule a workout tomorrow morning"}'
```

**Response:**
```json
{
  "reply": "I found 3 available slots for your workout tomorrow morning:\n1. 7:00 AM – 8:00 AM\n2. 8:00 AM – 9:00 AM\n3. 9:30 AM – 10:30 AM\nWhich one works for you?",
  "conversation_id": "67b4a1c2e3f4d5a6b7c8d9e0",
  "tool_calls": [
    {
      "tool_name": "suggest_time_slots",
      "arguments": {"activity_name": "workout", "duration_minutes": 60, "date_range_start": "2026-02-21", "date_range_end": "2026-02-21"},
      "result": "Found 3 available slots..."
    }
  ]
}
```

---

## Quick Start

### With Docker (recommended)

```bash
cp .env.example .env
# Edit .env with your OpenAI key and Apple credentials
docker compose up --build
```

### Without Docker

```bash
# Requires Python 3.10+ and a running MongoDB instance
cp .env.example .env
pip install -e ".[dev]"
uvicorn grogu.main:app --reload
```

### Run Tests

```bash
pip install -e ".[dev]"
pytest grogu/tests/ -v --cov=grogu --cov-report=term-missing
```

---

## Tech Stack

- **Python 3.10+** / FastAPI / Pydantic v2
- **MongoDB** via Motor (async)
- **OpenAI** function calling (gpt-4o)
- **CalDAV** (caldav + icalendar libraries)
- **JWT** auth (python-jose + passlib/bcrypt)
- **Docker** + docker-compose

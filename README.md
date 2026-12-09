# SupportX AI

**Multi-agent customer support for a campus e-commerce store: deterministic intent routing, sentiment-aware responses, and LLM fallback over WebSocket.**

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-2.3-000000?logo=flask&logoColor=white)
![Socket.IO](https://img.shields.io/badge/Socket.IO-5.x-010101?logo=socket.io&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![Gemini](https://img.shields.io/badge/Google_Gemini-LLM-4285F4)

Campus store support queues are dominated by a handful of repetitive intents — where is my order, how do I return this, why was I charged twice — arriving at all hours. Generic chatbots answer these poorly because they lack store data, forget the conversation between turns, and respond identically whether the student is calm or furious.

SupportX AI is a full-stack assistant that fixes each of those gaps deliberately: store intents are answered deterministically from a real order database, every turn is stored in a persistent session, and the response tone adapts to detected sentiment — with a Gemini LLM as the fallback layer for everything the rules do not cover.

![SupportX AI chat widget embedded in the RVCE campus storefront](docs/screenshots/chat-widget.png)
*The assistant embedded in the storefront: quick actions, voice input/mute, live connection status.*

**Contents:** [Problem](#the-problem) · [Highlights](#highlights) · [Architecture](#architecture) · [Conversation pipeline](#conversation-pipeline) · [Sentiment and escalation](#sentiment-and-escalation) · [Data](#data) · [Voice](#voice) · [Setup](#getting-started) · [Testing](#running-the-test-suite) · [Project structure](#project-structure) · [Limitations](#scope-and-limitations)

## The problem

| Weakness of a naive chatbot | SupportX AI's response |
|---|---|
| No access to real order data | Live lookup of 50 customers and 100+ orders from PostgreSQL, with a JSON dataset fallback |
| Same answer regardless of mood | Rules-based sentiment engine classifies each message and switches tone; strong negativity triggers escalation and a support ticket |
| Forgets the previous turn | Persistent session storage keeps conversation history, extracted entities, and tracked tone across turns |
| Cannot answer anything outside scripted intents | Gemini LLM handles open-ended queries, invoked only when rules do not match |
| One monolithic response function | Five specialised agents behind a router with confidence-based selection |
| Page refresh to see replies | Socket.IO streams responses, typing indicators, and status in real time |

### Storefront
![Shop @RVCE storefront](docs/screenshots/storefront.png)
*The campus-store frontend the assistant serves, with an unread-message badge on the chat launcher.*

## Highlights

- **Hybrid routing.** Rule-based intent classification answers store queries deterministically in under 100 ms; anything unmatched is routed to the Gemini LLM with conversation context. The system degrades gracefully to rules-only if the API key is absent or the network is down.
- **Multi-agent decomposition.** A `RouterAgent` scores each message and delegates to `OrderAgent`, `SupportAgent`, `ProductAgent`, or `GeneralAgent`. Agents share session context and a dialogue-state manager resolves follow-ups such as "what is its status?" after an order ID was already mentioned.
- **Sentiment-aware responses.** A local, zero-dependency engine classifies each message as positive, negative, neutral, or mixed, with insult detection and weighted strong-negative scoring. Negative sentiment prepends empathetic framing; repeated failures or urgent negativity auto-escalate and open a ticket.
- **Dual storage.** PostgreSQL for orders, customers, tickets, and sessions; automatic fallback to JSON files when no database is configured, so a fresh clone runs with zero infrastructure.
- **Voice in and out.** Browser Web Speech API for input; pyttsx3 (server) and SpeechSynthesis (client) for spoken replies, with working mute/unmute state.
- **Real-time frontend.** A storefront with the assistant embedded as a chat widget: quick actions, typing indicators, connection status, and a sentiment dashboard for the admin.

## Architecture

```mermaid
flowchart LR
    UI["Browser storefront<br/>+ chat widget"] -->|Socket.IO| SRV["Flask + Socket.IO"]
    SRV --> RT["RouterAgent<br/>intent + confidence"]
    RT -->|order / customer| OA["OrderAgent"]
    RT -->|returns / billing / escalation| SA["SupportAgent"]
    RT -->|catalogue| PA["ProductAgent"]
    RT -->|everything else| GA["GeneralAgent"]
    GA -->|unmatched| LLM["Gemini LLM<br/>with session context"]
    SRV --> SEN["Sentiment engine<br/>tone + escalation"]
    SRV --> MEM["SessionManager<br/>JSON / PostgreSQL"]
    OA --> DB[("PostgreSQL<br/>orders · customers · tickets")]
    OA -.fallback.-> DS["JSON datasets"]
```

### Why rules first, LLM second

Deterministic routing keeps the 80% of queries that are store-specific fast, free, and reproducible — the same input always yields the same answer, which matters for support. The LLM is reserved for the genuinely open-ended remainder, where it adds value instead of adding latency and cost to every message. When the API is unreachable the system still functions; the fallback chain is a first-class design element, not an afterthought.

## Conversation pipeline

1. **Message received** over Socket.IO with the session ID.
2. **Session recall** — `SessionManager` loads prior history, entities, and tone (JSON file or PostgreSQL row).
3. **Entity extraction** — regex patterns pull `ORDxxxxx` order IDs, `CUSTxxxx` customer IDs, and contextually inferred numeric IDs.
4. **Intent classification** — `NLPProcessor` scores rule matches; `RouterAgent` selects an agent by confidence (direct route above 0.7, context-assisted above 0.4, general agent below).
5. **Agent execution** — the specialist resolves the query against live data (or its knowledge domain).
6. **Sentiment analysis** — the message is scored; tone adjustment wraps the response (empathetic prefix, clarification suffix, priority flag).
7. **Persistence** — the exchange, entities, and tone are written back to the session.
8. **Delivery** — the response streams to the client, optionally spoken via TTS.

### Dialogue state

A state machine tracks order lifecycle (In Transit, Delivered, Returned) and a dialogue-state manager carries open questions — when a student says "track my order" without an ID, the bot asks, and the next turn's bare ID is resolved against that pending request.

## Sentiment and escalation

| Signal | Action |
|---|---|
| Negative sentiment | Empathetic prefix, careful wording |
| Strong negative words (weighted 2x) | Priority-support note appended |
| Repeated failed bot responses | Escalation counter increments |
| Escalation threshold (5 failures or 0.85 sentiment score) | Ticket created, human-agent handoff offered |
| Insult detection | Immediate empathetic de-escalation, no argumentative replies |

An admin panel lists open tickets, and a sentiment dashboard shows per-session emotional trajectory.

### Admin panel
![Admin overview: conversation KPIs, sentiment counters and resolution-rate chart](docs/screenshots/admin-overview.png)
*Overview: total conversations, bot-resolved vs escalated, open tickets, live users and a resolution-rate chart, backed by PostgreSQL.*

![Admin conversations list with escalation badges](docs/screenshots/admin-conversations.png)
*Conversations: searchable session history with per-session sentiment and escalation badges.*

![Admin ticket queue](docs/screenshots/admin-tickets.png)
*Tickets: escalations created automatically (reason, agent, timestamps) with View Chat and Resolve actions for human agents.*

![Admin escalation settings](docs/screenshots/admin-settings.png)
*Settings: configurable escalation thresholds (failed responses, sentiment confidence) and immediate-handoff phrases.*

## Data

| Dataset | Contents |
|---|---|
| `customer_order_dataset.json` | 50 customers, 100+ orders across six categories with statuses, payment modes, and platforms |
| `ai_customer_support_data.json` | ~50 FAQ pairs for exact and fuzzy keyword matching |
| `customer_support_tickets.csv` | Labelled support scenarios used for intent and escalation testing |
| PostgreSQL schema | 6 tables (customers, orders, sessions, agents, tickets, escalation config) with indexes and seeded demo agents |

## Voice

- **Input:** Web Speech API recognition in the chat widget.
- **Output:** client-side SpeechSynthesis (preferred voices: Karen, Samantha, Veena, Zira; rate 0.95, pitch 1.1) with a pyttsx3 server-side fallback.
- **Controls:** mute/unmute with correct state management, and a speaking indicator.

## Getting started

**Prerequisites:** Python 3.11+ (tested on 3.13). PostgreSQL 16 is optional — the app falls back to JSON storage automatically.

```bash
git clone https://github.com/kanav-rvce/SupportX-AI.git
cd SupportX-AI

python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env          # add your GEMINI_API_KEY (optional — rules work without it)

python3 app_simple.py
```

Open http://localhost:5002 — the storefront loads with the SupportX AI chat widget in the corner.

<details>
<summary><b>What to try</b></summary>

| Input | Expected |
|---|---|
| `Track ORD54582` | Live order status, product, amount, payment mode |
| `Details of CUST0001` | Customer profile with recent orders |
| `This is terrible, my order is late!` | Empathetic tone, priority-support flag, escalation path |
| `How does GoPro work?` | Step-by-step tech support guide |
| `What is machine learning?` | Handled by Gemini (no store keywords) |
| `I want to return an item` | Return flow: asks for order ID, checks eligibility |

</details>

<details>
<summary><b>PostgreSQL setup (optional)</b></summary>

```bash
createdb supportx_ai
# set DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD in .env
python3 data/migrate_to_postgres.py   # loads datasets into the schema
```

The schema (tables, indexes, seed agents) is created automatically on first run when a database is reachable.

</details>

### Environment variables

| Variable | Required | Purpose |
|---|---|---|
| `GEMINI_API_KEY` | No | Enables LLM responses; rules-only otherwise |
| `STORAGE_TYPE` | No | `json` (default) or `postgresql` |
| `STORAGE_PATH` | No | Session file directory (default `data/sessions`) |
| `DB_HOST` `DB_PORT` `DB_NAME` `DB_USER` `DB_PASSWORD` | No | PostgreSQL connection; JSON fallback if unreachable |
| `DATABASE_URL` | No | Railway/Render-style connection string, takes precedence |

## Running the test suite

Run from the repository root (the scripts resolve `datasets/` relative to the working directory):

```bash
PYTHONPATH=. .venv/bin/python tests/comprehensive_system_test.py      # full integration sweep
PYTHONPATH=. .venv/bin/python tests/test_order_id_extraction_fix.py  # entity extraction
PYTHONPATH=. .venv/bin/python tests/test_sentiment_insults.py        # sentiment and escalation
PYTHONPATH=. .venv/bin/python tests/test_conversation_memory.py      # session persistence
```

The suite verifies order tracking, customer lookup, memory continuity, sentiment thresholds, and the escalation flow across 30+ scenario scripts in `tests/`.

## Project structure

```
app_simple.py        Flask entry point, routes, Socket.IO handlers
agents/              Router, Order, Support, Product, General agents
                     + NLP processor, LLM service, dialogue state, state machine
services/            Local rules-based sentiment engine
memory/              SessionManager — JSON and PostgreSQL persistence
data/                DB layer, order access, ticket service, migration
datasets/            Customers, orders, FAQs, labelled tickets
templates/           Storefront, admin, sentiment dashboard
static/              Chat widget JS, storefront CSS
tests/               Scenario scripts and integration suite
scripts/             Deploy helpers and one-off utilities
docs/dev-notes/      Development logs from each build phase
```

## Scope and limitations

- The order and customer data is synthetic, built for a campus-store simulation.
- Sentiment analysis is rules-based, not a trained model — it misses sarcasm and non-English phrasing.
- Session storage is file-per-session; there is no horizontal scaling story for the JSON mode.
- The Gemini key is a plain environment variable; no rate limiting or key rotation is implemented.
- Voice input depends on browser support (Chrome/Edge); Safari and Firefox vary.
- The LLM layer sends conversation context to Google's API — privacy-sensitive deployments should keep it disabled.

Built as an Experiential Learning project for the RVCE Campus Store domain.

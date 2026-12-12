# SupportX AI

**Agentic customer-support platform for businesses: an AI agent that resolves orders, refunds and billing from real data, answers general questions like ChatGPT, and hands off to a human when it matters.**

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-2.3-000000?logo=flask&logoColor=white)
![Socket.IO](https://img.shields.io/badge/Socket.IO-5.x-010101?logo=socket.io&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![Gemini](https://img.shields.io/badge/Google_Gemini-LLM-4285F4)

Support queues are dominated by a handful of repetitive intents — where is my order, how do I return this, why was I charged twice — arriving at all hours. Generic chatbots answer these poorly because they lack store data, forget the conversation between turns, and respond identically whether the customer is calm or furious.

SupportX AI is a full-stack assistant that fixes each of those gaps deliberately: store intents are answered deterministically from a real order database, every turn is stored in a persistent session, and the response tone adapts to detected sentiment — with a Gemini LLM as the fallback layer for everything the rules do not cover.

![SupportX AI landing page](docs/screenshots/landing-hero.png)
*The landing page: a B2B product site with the SupportX AI chat widget on every screen.*

![SupportX AI chat widget](docs/screenshots/chat-widget.png)
*The chat widget: connect to an agent, quick actions for store and general questions, voice input, mute control.*

![SupportX AI answering a general question](docs/screenshots/chat-conversation.png)
*A general question answered like ChatGPT, alongside store features such as order lookup.*

**Contents:** [Problem](#the-problem) · [Highlights](#highlights) · [Architecture](#architecture) · [Conversation pipeline](#conversation-pipeline) · [Sentiment and escalation](#sentiment-and-escalation) · [Data](#data) · [Voice](#voice) · [Setup](#getting-started) · [Try it](#try-it-sample-prompts) · [Troubleshooting](#troubleshooting) · [Testing](#running-the-test-suite) · [Project structure](#project-structure) · [Limitations](#scope-and-limitations)

## The problem

| Weakness of a naive chatbot | SupportX AI's response |
|---|---|
| No access to real order data | Live lookup of 201 customers and ~590 orders from PostgreSQL, with a JSON dataset fallback |
| Same answer regardless of mood | Rules-based sentiment engine classifies each message and switches tone; strong negativity triggers escalation and a support ticket |
| Forgets the previous turn | Persistent session storage keeps conversation history, extracted entities, and tracked tone across turns |
| Cannot answer anything outside scripted intents | Everything that is not a store query goes to an LLM (Gemini, with Groq as automatic failover) and is answered like a general-purpose assistant |
| One monolithic response function | Five specialised agents behind a router with confidence-based selection |
| Page refresh to see replies | Socket.IO streams responses, typing indicators, and status in real time |

## Highlights

- **Hybrid routing.** Store queries (orders, refunds, customers, returns, billing, tech support) are answered deterministically from the database in under 100 ms. Everything else (general knowledge, coding help, small talk) goes to an LLM with conversation memory and answers like ChatGPT would, without a store sales pitch. Gemini is the primary provider, and Groq or xAI take over automatically if it fails. With no API key the store features still work; only general answers are limited.
- **Multi-agent decomposition.** A `RouterAgent` scores each message and delegates to `OrderAgent`, `SupportAgent`, `ProductAgent`, or `GeneralAgent`. Agents share session context and a dialogue-state manager resolves follow-ups such as "what is its status?" after an order ID was already mentioned.
- **Sentiment-aware responses.** A local, zero-dependency engine classifies each message as positive, negative, neutral, or mixed, with insult detection and weighted strong-negative scoring. Negative sentiment prepends empathetic framing.
- **Escalation only when it matters.** A ticket is opened when a customer keeps pressing for help on an order (insisting, repeating, urgent follow-ups) or repeatedly asks for a human (the bot gets a few turns to help first), never because a general question went unanswered.
- **Dual storage.** PostgreSQL for orders, customers, tickets, and sessions; automatic fallback to JSON files when no database is configured, so a fresh clone runs with zero infrastructure.
- **Voice in and out.** Browser Web Speech API for input; pyttsx3 (server) and SpeechSynthesis (client) for spoken replies, with working mute/unmute state.
- **Landing page and chat widget.** A B2B landing page with the assistant embedded as a floating chat widget: quick actions, typing indicators, voice input, and an admin console with sentiment and ticket views.

## Architecture

```mermaid
flowchart LR
    UI["Landing page<br/>+ chat widget"] -->|Socket.IO| SRV["Flask + Socket.IO"]
    SRV --> RT["RouterAgent<br/>intent + confidence"]
    RT -->|order / customer| OA["OrderAgent"]
    RT -->|returns / billing / escalation| SA["SupportAgent"]
    RT -->|catalogue| PA["ProductAgent"]
    RT -->|everything else| GA["GeneralAgent"]
    SRV -->|general questions| LLM["LLM: Gemini, failover Groq<br/>with session context"]
    SRV --> SEN["Sentiment engine<br/>tone + escalation"]
    SRV --> MEM["SessionManager<br/>JSON / PostgreSQL"]
    OA --> DB[("PostgreSQL<br/>orders · customers · tickets")]
    OA -.fallback.-> DS["JSON datasets"]
```

### Why rules for store data, LLM for the rest

Order status, refunds and customer details must be exact, so they are answered deterministically from the database: the same input always yields the same answer, and the model can never invent an order. The LLM handles the open-ended remainder, where it adds value, and is given the real order details whenever a conversation mentions an order ID, so follow-ups like "I still haven't got it" get grounded answers. When a provider is unreachable the next one takes over, and with no key at all the store features keep working.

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
| Customer keeps pressing for help on an order (insisting, repeating, urgent follow-ups, strongly negative) | Pressure counter increments; any normal message resets it |
| Counter reaches the limit (default 3 in a row, editable in admin Settings) | Ticket created, human-agent handoff offered |
| Explicit request ("speak to a human", "real person"...) | Immediate ticket |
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
| `customer_order_dataset.json` | 201 customers, ~590 orders with statuses (In Transit, Delivered, Returnable, Returned, Refunded, Cancelled), payment modes, and platforms |
| `ai_customer_support_data.json` | 15 FAQ pairs for exact and fuzzy keyword matching |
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

cp .env.example .env          # add GEMINI_API_KEY (optional: store features work without it)

python3 app_simple.py
```

Open http://localhost:5002 — the landing page loads; click **Talk to our AI** (or the chat bubble) to open the assistant.

**API keys (both optional).** Order, refund, customer and escalation features work with no key at all. For general questions, paste a free key into `.env`: [Google AI Studio](https://aistudio.google.com/apikey) for `GEMINI_API_KEY`, and optionally [Groq](https://console.groq.com/keys) for `GROQ_API_KEY` as an automatic backup. `.env` is gitignored, so your keys are never committed.

## Admin dashboard

Open `http://localhost:5002/admin` and sign in with:

- **Username:** `admin`
- **Password:** `admin123`

Login is checked on the server. To change the credentials, set the `ADMIN_USERNAME` and `ADMIN_PASSWORD` environment variables (the values above are the defaults).

**Live demo:** https://supportx-ai.vercel.app. The chat bot works there, but the admin console is read-only and mostly empty (no database, no WebSockets on serverless; an info icon in the console explains this). Run the app locally for conversations, tickets, live agents and takeover.

## Try it: sample prompts

Start the app, open http://localhost:5002, click the chat bubble, and paste any of these. Every order and customer ID below exists in the bundled dataset.

**Orders and refunds (answered from the database)**

| You type | You get |
|---|---|
| `Track ORD54582` | Groceries, **In Transit**, ₹42,310, COD, customer Isha |
| `Where is my order ORD63640?` | Shoes, **Delivered** |
| `What is the refund status of ORD96616?` | Headphones, **Refunded**: the refund of ₹15,468 has been processed |
| `Is ORD53682 cancelled?` | Groceries, **Cancelled** |
| `ORD82776 status` | Burger, **Returned** |
| `Track ORD00000` | A friendly "order not found" with valid examples |
| `Details of CUST0001` | Customer profile with their recent orders |
| `I want to return an item` | Return flow: asks for an order ID and explains the policy |

**General questions (answered by the LLM, like ChatGPT)**

| You type | You get |
|---|---|
| `What is machine learning?` | A clear explanation |
| `Write a Python one-liner to reverse a string` | Code with a short explanation |
| `Explain recursion with an example` | A worked example |
| `What's the weather in Bangalore?` | It says it cannot see live weather, then gives typical conditions and where to check |
| `Who wrote Hamlet?` then `When was he born?` | The follow-up works because the chat remembers context |

**Support and menus**

| You type | You get |
|---|---|
| `Hello` | The store welcome and what it can do |
| `What can you do?` | The capability menu |
| `How does GoPro work?` | Step-by-step tech support guide |
| `Laptop won't turn on` | Troubleshooting steps |

**Follow-ups that use the real order data**

1. `Where is my order ORD54582?`
2. `I still haven't got it, when will it come?` The reply knows the order is In Transit and answers from that.

**Escalation: see it create a ticket**

Send these in one chat, one after another:

1. `Where is my order ORD54582?`
2. `I still haven't got it`
3. `I need help with my order now`
4. `This is urgent, nobody is helping me with my order`

The 4th message (the 3rd pressing one in a row) opens a support ticket, which then appears in the admin panel at http://localhost:5002/admin. Asking general questions in between resets the count, and a one-off complaint never escalates. To skip straight to a human, type `I want to speak to a human agent`.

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
| `GEMINI_API_KEY` | No | Enables LLM answers for general questions (primary provider) |
| `GROQ_API_KEY` | No | Failover LLM (Groq). A `gsk_…` key is also accepted under `GROK_API_KEY`; an `xai-…` key there is treated as xAI |
| `GEMINI_MODEL` | No | Overrides the default Gemini model (`gemini-2.5-flash`) |
| `STORAGE_TYPE` | No | `json` (default) or `postgresql` |
| `STORAGE_PATH` | No | Session file directory (default `data/sessions`) |
| `DB_HOST` `DB_PORT` `DB_NAME` `DB_USER` `DB_PASSWORD` | No | PostgreSQL connection; JSON fallback if unreachable |
| `DATABASE_URL` | No | Railway/Render-style connection string, takes precedence |

## Troubleshooting

| Symptom | Fix |
|---|---|
| Chat widget says **Disconnected** | Hard-refresh the page (Cmd/Ctrl+Shift+R) and make sure the server is running. The Socket.IO client is bundled in `static/vendor/`, so no CDN access is needed. |
| General questions reply "add `GEMINI_API_KEY` to your `.env`" | No working LLM key. Add `GEMINI_API_KEY` (or `GROQ_API_KEY`) to `.env`, restart, and look for `LLM Status: ✅` in the startup log. |
| Weather, news or scores are not live | By design: the LLM has no internet access, so it explains that and gives general information. |
| No voice replies | `pip install pyttsx3` (included in `requirements.txt`). Browser SpeechSynthesis still works without it. |
| `could not connect to server` for PostgreSQL | Optional. The app falls back to the JSON datasets automatically. |

## Running the test suite

Run from the repository root (the scripts resolve `datasets/` relative to the working directory):

```bash
PYTHONPATH=. .venv/bin/python tests/comprehensive_system_test.py      # full integration sweep
PYTHONPATH=. .venv/bin/python tests/test_order_id_extraction_fix.py  # entity extraction
PYTHONPATH=. .venv/bin/python tests/test_sentiment_insults.py        # sentiment and escalation
```

`comprehensive_system_test.py` should report 52/52 passing. The suite covers order tracking, customer lookup, memory continuity, sentiment thresholds, and the escalation flow across the scenario scripts in `tests/`.

## Project structure

```
app_simple.py        Flask entry point, routes, Socket.IO handlers
agents/              Router, Order, Support, Product, General agents
                     + NLP processor, LLM service, dialogue state, state machine
services/            Local rules-based sentiment engine
memory/              SessionManager — JSON and PostgreSQL persistence
data/                DB layer, order access, ticket service, migration
datasets/            Customers, orders, FAQs, labelled tickets
templates/           Landing page, admin console, sentiment dashboard
static/              Landing and widget CSS, chat widget JS, admin JS
api/                 Vercel serverless entry point
tests/               Scenario scripts and integration suite
scripts/             Dataset utilities and demo scripts
docs/dev-notes/      Development logs from each build phase
```

## Scope and limitations

- The order and customer data is synthetic, built for a demo store.
- Sentiment analysis is rules-based, not a trained model — it misses sarcasm and non-English phrasing.
- Session storage is file-per-session; there is no horizontal scaling story for the JSON mode.
- The app runs locally with `python3 app_simple.py`. A Vercel configuration is included, but serverless has no WebSockets or shared memory, so chat falls back to HTTP and live agent takeover needs the local Socket.IO server.
- The Gemini key is a plain environment variable; no rate limiting or key rotation is implemented.
- Voice input depends on browser support (Chrome/Edge); Safari and Firefox vary.
- The LLM layer sends conversation context to Google's API (or Groq/xAI on failover), so privacy-sensitive deployments should keep it disabled.
- The LLM cannot browse the web, so live data such as weather, news and prices is not available.

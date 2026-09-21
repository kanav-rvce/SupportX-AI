# SupportX AI — RVCE Campus Store Assistant

An AI-powered customer support system built for the RVCE Campus Store. It combines a multi-agent architecture, a large language model, rule-based NLP, sentiment analysis, and real-time communication to handle student queries about orders, products, billing, returns, and technical support.

---

## Problem Statement

E-commerce platforms serving academic campuses face a high volume of repetitive support queries — order tracking, return requests, billing issues, and product information — that overwhelm human support staff and lead to slow response times. Students expect instant, accurate, and contextually aware responses around the clock. Existing generic chatbot solutions lack domain specificity, cannot maintain conversation context across turns, and do not adapt their tone based on customer sentiment.

---

## Objectives

- Build a domain-specific AI assistant tailored to the RVCE Campus Store context
- Implement a multi-agent system where specialized agents handle distinct query categories
- Integrate a large language model (Gemini) for open-ended and general queries while keeping deterministic rule-based routing for store-specific intents
- Add real-time sentiment detection to adjust response tone and flag escalations
- Maintain persistent conversation memory across a session
- Deliver a professional, embedded chat widget within a full e-commerce frontend
- Support voice input and text-to-speech output for accessibility

---

## Tech Stack

### Backend
| Component | Technology |
|---|---|
| Web framework | Flask 2.3.3 |
| Real-time communication | Flask-SocketIO 5.3.6, python-socketio 5.8.0 |
| Language | Python 3.13 |
| LLM integration | Google Gemini (`google-generativeai 0.8.3`) |
| Database | PostgreSQL (psycopg2-binary) with JSON file fallback |
| Session persistence | JSON files (`data/sessions/`) |
| TTS (server-side fallback) | pyttsx3 2.99 |
| Environment management | python-dotenv |
| Production server | Gunicorn + Eventlet |

### Frontend
| Component | Technology |
|---|---|
| Markup and styling | HTML5, CSS3 |
| Logic | Vanilla JavaScript |
| Real-time client | Socket.IO 4.5 |
| Voice input/output | Web Speech API (browser-native) |
| Icons | Font Awesome 6.0 |
| Typography | Google Fonts (Inter) |

### AI and NLP
| Component | Approach |
|---|---|
| Intent classification | Rule-based keyword and pattern matching |
| Entity extraction | Regex patterns (order IDs, customer IDs) |
| Sentiment analysis | Local rules-based engine (no external API) |
| General query handling | Google Gemini LLM |
| Agent coordination | Custom RouterAgent with confidence scoring |

---

## Architecture

The system uses a hybrid routing strategy: rule-based handlers process all store-specific intents deterministically, while the Gemini LLM handles general or open-ended queries that fall outside the rule coverage.

```
User Message
     |
     v
RouterAgent  (intent classification + confidence scoring)
     |
     +---> OrderAgent       (order tracking, status lookup)
     +---> SupportAgent     (returns, refunds, escalations)
     +---> ProductAgent     (product info, categories, pricing)
     +---> GeneralAgent     (greetings, fallback, Gemini LLM)
     |
     v
Sentiment Analyzer  (tone detection, escalation flag)
     |
     v
Session Manager     (persist conversation context)
     |
     v
Response to User    (text + optional TTS)
```

### Agent Responsibilities

- **RouterAgent** — classifies intent, scores confidence, delegates to the appropriate specialist agent
- **OrderAgent** — looks up orders and customers from PostgreSQL/JSON, returns structured status responses
- **SupportAgent** — handles return and refund flows, ticket creation, escalation
- **ProductAgent** — answers questions about product categories, availability, and campus essentials
- **GeneralAgent** — manages greetings, capability queries, and routes unmatched inputs to Gemini

---

## Methodology

### 1. Intent Classification
Each incoming message is scored against a set of keyword and regex rules. A confidence score between 0.0 and 1.0 is computed. Messages above a high-confidence threshold are routed directly; ambiguous messages fall through to the LLM.

### 2. Entity Extraction
Regular expressions extract structured entities from free text — order IDs in the format `ORDxxxxx`, customer IDs in the format `CUSTxxxx`, and numeric identifiers with contextual hints.

### 3. Sentiment Analysis
A local rules-based engine evaluates each message for positive, negative, neutral, or mixed sentiment using weighted keyword lists. Strong negative signals or repeated frustration triggers automatic escalation and switches the response tone to empathetic.

### 4. Conversation Memory
A `SessionManager` stores the full conversation history, extracted entities, and detected user tone in a JSON file per session. This allows agents to resolve follow-up questions (e.g., "what is its status?" after an order ID was mentioned earlier).

### 5. LLM Integration
For queries that do not match any rule-based handler, the system calls Gemini with the conversation context, session history, and a structured prompt. If the API is unavailable, the system falls back to rule-based responses gracefully.

### 6. Real-time Communication
Flask-SocketIO handles bidirectional WebSocket communication between the browser and the server, enabling typing indicators, live status updates, and streamed responses.

---

## Project Structure

```
SupportX-AI/
|
|-- app_simple.py               Main Flask application
|-- tts_engine.py               Server-side TTS wrapper
|-- requirements.txt            Python dependencies
|
|-- agents/
|   |-- router_agent.py         Central coordinator and intent router
|   |-- order_agent.py          Order and customer lookup
|   |-- support_agent.py        Returns, refunds, ticket handling
|   |-- product_agent.py        Product information responses
|   |-- general_agent.py        Fallback and LLM delegation
|   |-- nlp_processor.py        Intent classification and entity extraction
|   |-- llm_service.py          Gemini API wrapper
|   |-- state_machine.py        Order status state management
|   |-- deterministic_resolver.py   Complete-request handler
|   |-- dialogue_state_manager.py   Multi-turn dialogue tracking
|   |-- base_agent.py           Shared agent base class
|   |-- response_templates.py   Reusable response strings
|
|-- services/
|   |-- local_sentiment.py      Rules-based sentiment analysis engine
|   |-- sentiment_analyzer.py   AWS Comprehend stub (optional, inactive)
|
|-- memory/
|   |-- session_manager.py      Session persistence and retrieval
|
|-- data/
|   |-- db.py                   PostgreSQL connection and schema setup
|   |-- order_data_access.py    Order and customer data access layer
|   |-- ticket_service.py       Support ticket creation and management
|   |-- sessions/               Runtime session files (gitignored)
|
|-- datasets/
|   |-- ai_customer_support_data.json       FAQ database (~50 entries)
|   |-- customer_order_dataset.json         50 customers, 100+ orders
|   |-- customer_support_tickets.csv        Labelled support scenarios
|
|-- templates/
|   |-- ecommerce_simple.html   Main storefront and chat widget UI
|   |-- admin.html              Admin panel
|   |-- sentiment_dashboard.html    Sentiment monitoring view
|
|-- static/
|   |-- ecommerce_simple.css    Storefront styling
|   |-- ecommerce_simple.js     Client-side chat and voice logic
|
|-- .env.example                Environment variable template
|-- .gitignore                  Excludes secrets, venvs, session data
|-- Dockerfile                  Container build configuration
|-- render.yaml                 Render deployment config
|-- Procfile                    Heroku/gunicorn process definition
```

---

## Outcomes

- A fully functional AI support assistant embedded in a campus e-commerce storefront
- Sub-100ms response times for all rule-based intents
- Accurate order and customer lookup across 50 customers and 100+ orders
- Sentiment-adjusted responses with automatic escalation for high-distress inputs
- Persistent session memory enabling coherent multi-turn conversations
- Voice input and TTS output for hands-free interaction
- Graceful degradation — the system operates fully without the Gemini API using rule-based fallback
- Deployable on Render, Heroku, or any Docker-compatible host

---

## Setup and Installation

**Requirements:** Python 3.11 or higher, pip

```bash
# Clone the repository
git clone https://github.com/kanav-rvce/SupportX-AI.git
cd SupportX-AI

# Create and activate a virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Copy environment template and add your Gemini API key
cp .env.example .env
# Edit .env and set GEMINI_API_KEY

# Run the application
python3 app_simple.py
```

The application starts at `http://localhost:5002`.

PostgreSQL is optional — the system defaults to JSON file storage if no database is configured.

---

## Environment Variables

| Variable | Description | Required |
|---|---|---|
| `GEMINI_API_KEY` | Google Gemini API key | Recommended |
| `DB_HOST` | PostgreSQL host | Optional |
| `DB_PORT` | PostgreSQL port | Optional |
| `DB_NAME` | Database name | Optional |
| `DB_PASSWORD` | Database password | Optional |
| `STORAGE_TYPE` | `json` or `postgresql` | Optional (default: `json`) |
| `STORAGE_PATH` | Path for JSON session files | Optional |

---

## Data

The system ships with three datasets:

- **FAQ dataset** — ~50 question-answer pairs covering common RVCE Campus Store queries
- **Order dataset** — 50 synthetic customers (CUST0001–CUST0050) with 100+ orders across categories including electronics, books, food, fashion, and campus essentials
- **Support ticket dataset** — labelled scenarios used for intent and escalation testing

---

## License

MIT License. See [LICENSE](LICENSE) for details.

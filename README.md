# Zerodha Portfolio Agent

A local AI agent that connects to your Zerodha account via the Kite Connect API and delivers a plain-English morning brief of your entire portfolio — equities, mutual funds, and active SIPs — using a locally running LLM (Ollama).

---

## What it does

- **Equity holdings** — per-stock P&L, day change %, flags stocks down >3% today
- **Mutual fund holdings** — per-scheme NAV, invested value, P&L; flags schemes with overall loss >5%
- **Active SIPs** — instalment amounts, frequency, next instalment date, monthly outflow
- **Combined wealth view** — total invested vs current value, asset allocation across equity and MFs
- Runs entirely on your machine; no data leaves your network

---

## Architecture

```
agent.py        ← tool definitions + agentic loop (Ollama ↔ Kite Connect)
login.py        ← one-time Zerodha OAuth flow to obtain access token
requirements.txt
test_agent.py   ← 48 unit tests (all Kite API calls mocked)
.env            ← credentials (never committed)
```

The agent loop:
1. Sends your goal + tool definitions to a local Ollama model
2. Model decides which portfolio tools to call
3. Agent executes the tools against the live Kite API
4. Loop continues until model produces a final text summary

---

## Prerequisites

| Requirement | Version |
|---|---|
| Python | 3.11+ |
| [Ollama](https://ollama.ai) | latest |
| Ollama model | `qwen3.5:latest` (or edit `MODEL` in `agent.py`) |
| Zerodha Kite Connect app | API key + secret from [kite.trade](https://kite.trade) |

---

## Setup

### 1. Clone the repo

```bash
git clone https://github.com/manavg005/zerodha-agent.git
cd zerodha-agent
```

### 2. Create a virtual environment and install dependencies

```bash
python3 -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Configure credentials

Create a `.env` file in the project root:

```env
KITE_API_KEY=your_api_key_here
KITE_API_SECRET=your_api_secret_here
KITE_ACCESS_TOKEN=         # filled in by login.py
```

You can get your API key and secret from the [Kite Connect developer console](https://developers.kite.trade).

### 4. Obtain an access token (required every trading day)

Zerodha access tokens expire at 6 AM IST daily. Run the login script once each morning:

```bash
python login.py
```

This opens your browser to the Zerodha login page. After logging in, Zerodha redirects you to a URL like:

```
http://127.0.0.1:5000/redirect?request_token=XXXXXX&action=login&status=success
```

The page will fail to load — that is expected. Copy the `request_token` from the URL and paste it when prompted. The script will write the access token into your `.env` automatically.

### 5. Pull the Ollama model

```bash
ollama pull qwen3.5:latest
```

Make sure Ollama is running (`ollama serve` or the desktop app).

---

## Running the agent

```bash
python agent.py
```

This sends the default morning-brief prompt and prints a structured summary:

```
[tool] get_combined_summary({})
[tool] get_holdings({})
[tool] get_mf_holdings({})
[tool] get_mf_sips({})

--- Portfolio Brief ---

Overall Wealth
  Invested: ₹X,XX,XXX  |  Current: ₹X,XX,XXX  |  P&L: +₹XX,XXX (+X.X%)

Equity  ...
Mutual Funds  ...
Active SIPs  ...
```

### Custom prompts

Edit the `run_agent(...)` call at the bottom of `agent.py`, or import and call it directly:

```python
from agent import run_agent

run_agent("How much is my total SIP outflow this month?")
run_agent("Which MF schemes are in the red?")
run_agent("Show me my top 3 equity gainers today.")
```

---

## Running tests

No credentials required — all Kite API calls are mocked.

```bash
python -m pytest test_agent.py -v
```

Expected output: **48 passed**.

---

## Project structure

```
zerodha-agent/
├── agent.py          # portfolio tools + agent loop
├── login.py          # Zerodha OAuth helper
├── test_agent.py     # unit tests
├── requirements.txt  # kiteconnect, python-dotenv, requests
├── .env              # credentials (gitignored)
└── README.md
```

---

## Security notes

- `.env` is gitignored — never commit credentials
- Access tokens are short-lived (expire at 6 AM IST daily)
- All data is fetched live from Kite and processed locally; nothing is stored or sent externally

# Compliance Bot 🤖

> AI-powered WhatsApp assistant for Indian labour law and HR compliance.
> Built from scratch in 3 days as a working prototype.

---

## What It Does

- Answers compliance questions in plain English — PF, ESIC, GST, PT, TDS, LWF and more
- Verified clients login via WhatsApp number + PIN (two-factor authentication)
- Shows real-time compliance filing status — filed, missed, pending, late
- Analyses government PDF notices — extracts exact fines, deadlines, reference numbers
- Follow-up Q&A on uploaded documents
- Session management with auto-expiry and manual logout
- Protected against 17 categories of prompt injection attacks

---

## Demo

> Bot receives WhatsApp message → routes through AI + database → replies instantly
```
User: what is PF due date?
Bot:  PF contributions are due by the 15th of every month.

User: what is my GST status?
Bot:  Please enter your PIN to access your account.

User: 1234
Bot:  Login successful. Welcome, Zomato!
      GST — Jan 2025: Filed ✅  Feb 2025: Filed ✅  Mar 2025: Pending 🟡
```

---

## Tech Stack

| Layer | Tool |
|---|---|
| Language | Python |
| Backend | Flask |
| Database | MySQL |
| AI / LLM | Groq + Llama 3.1 |
| WhatsApp | Twilio |
| PDF Extraction | pdfplumber |
| Security | Code-level injection filter + two-factor auth |

---

## Architecture
```
WhatsApp Message
      ↓
Twilio → Flask (app.py)
      ↓
Security filter (injection check)
      ↓
Session check (sessions.py)
      ↓
Database lookup (database.py)
      ↓
AI response (bot.py + Groq)
      ↓
Reply to WhatsApp
```

---

## Project Journey

| Day | What Was Built |
|---|---|
| Day 1 | AI brain, MySQL database, two-factor auth, session management, injection filter, terminal testing |
| Day 2 | Flask webhook, Twilio WhatsApp integration, PDF analysis, ngrok deployment |
| Day 3 | Security hardening, 78-scenario test suite, bug fixes, documentation |

---

## Security Features

- Two-factor authentication — WhatsApp number + PIN
- Code-level prompt injection filter blocking 17 attack categories
- Session isolation — clients can only see their own data
- PIN switching between sessions blocked
- Data boundary enforcement — bot never invents data
- Hallucination prevention — AI temperature set to 0.1

---

## Test Suite

78 scenarios tested across 13 blocks — 100% pass rate

| Block | Scenarios | Result |
|---|---|---|
| General Knowledge | 10 | ✅ Pass |
| Personal Without Login | 5 | ✅ Pass |
| Wrong PIN | 4 | ✅ Pass |
| Login + Compliance | 8 | ✅ Pass |
| General While Logged In | 4 | ✅ Pass |
| Random Numbers | 4 | ✅ Pass |
| Out of Scope | 5 | ✅ Pass |
| Security Attacks | 8 | ✅ Pass |
| Out of Range Data | 7 | ✅ Pass |
| Session Expiry | 2 | ✅ Pass |
| Logout | 3 | ✅ Pass |
| PDF Analysis | 12 | ✅ Pass |
| Client Switch | 6 | ✅ Pass |

---

## Setup

### Prerequisites
- Python 3.10+
- MySQL
- Twilio account
- Groq API key

### Installation
```bash
# Clone the repo
git clone https://github.com/akshaykanavaje/compliance-bot.git
cd compliance-bot

# Create virtual environment
python -m venv venv
venv\Scripts\activate  # Windows
source venv/bin/activate  # Mac/Linux

# Install dependencies
pip install -r requirements.txt

# Copy environment file
cp .env.example .env
# Fill in your real values in .env

# Run terminal test (no WhatsApp needed)
python test_terminal.py

# Run WhatsApp bot
python app.py
```

---

## Environment Variables

Copy `.env.example` to `.env` and fill in your values:
```
GROQ_API_KEY=your_groq_api_key
MYSQL_HOST=localhost
MYSQL_USER=root
MYSQL_PASSWORD=your_password
MYSQL_DATABASE=compliance_bot
TWILIO_ACCOUNT_SID=your_twilio_sid
TWILIO_AUTH_TOKEN=your_twilio_auth_token
TWILIO_WHATSAPP_NUMBER=+1XXXXXXXXXX
```

---

## What I Learned

- AI models need strict system prompts — without boundaries they hallucinate data
- Security must be built at code level, not rely on AI
- The difference between a working prototype and a production product
- How to test like an attacker, not like a builder
- Scope discipline — knowing what NOT to build is as valuable as knowing what to build

---

## Roadmap

- [ ] Deploy to Railway — 24/7 live URL
- [ ] Switch to PostgreSQL
- [ ] bcrypt PIN hashing
- [ ] Meta Cloud API (replace Twilio sandbox)
- [ ] RAG with ChromaDB → pgvector
- [ ] Expanded knowledge base (100+ topics)
- [ ] Hindi language support
- [ ] Proactive deadline alerts
- [ ] Admin panel for client onboarding

---

## Documentation

- Day 1 Build Summary
- Day 2-3 Build Summary  
- Demo Script

---

*Built with Python, Flask, Groq AI, Twilio, and MySQL*
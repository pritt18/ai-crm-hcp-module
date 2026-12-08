# AI-First CRM HCP Module

Conversational CRM interaction logger for Healthcare Professionals (HCPs). The left **Log HCP Interaction** form is read-only and controlled through the **AI Assistant** chat panel using a LangGraph tool-calling agent powered by Groq.

## Features

- Split-screen layout: read-only interaction form paired with a chat assistant
- LangGraph `StateGraph` agent (`agent` <-> `ToolNode`) with 5 tools:
  1. `log_interaction_tool` — extracts HCP name, type, date, time, attendees, topics, materials, samples, sentiment, outcomes, follow-ups, and suggestions
  2. `edit_interaction_tool` — updates only the fields mentioned in a correction while keeping other fields unchanged
  3. `summarize_interaction_tool` — summarizes the logged interaction or voice-note transcript
  4. `suggest_followup_tool` — generates next-step follow-up suggestions and adds follow-ups on request
  5. `extract_entities_tool` — extracts HCP, therapeutic area, products, materials, sentiment, and signals
- Redux state sync between chat and form (`UPDATE_FORM`, `RESET_FORM`)
- SQLAlchemy persistence supporting PostgreSQL, MySQL, and SQLite fallback

## Tech Stack

- **Frontend**: React, Redux, Axios, Inter font
- **Backend**: FastAPI, Uvicorn, Pydantic, LangGraph, LangChain Groq (`openai/gpt-oss-120b` default via `GROQ_MODEL`)
- **Database**: SQLAlchemy (`psycopg2-binary`, `pymysql`, SQLite)

## Local Setup

### 1. Clone

```bash
git clone https://github.com/pritt18/ai-crm-hcp-module.git
cd ai-crm-hcp-module
```

### 2. Backend

```bash
cd backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

Copy `backend/.env.example` to `backend/.env`:

```env
GROQ_API_KEY=your_api_key_here
GROQ_MODEL=openai/gpt-oss-120b
ENVIRONMENT=development
CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000

# Leave blank for SQLite, or set PostgreSQL / MySQL URL:
# DATABASE_URL=postgresql://user:password@host:5432/dbname?sslmode=require
# DATABASE_URL=mysql+pymysql://root:@localhost:3306/ai_crm
DATABASE_URL=
```

Start the API:

```bash
uvicorn main:app --reload
```

### 3. Frontend

```bash
cd frontend
npm install
npm start
```

Optional `frontend/.env`:

```env
REACT_APP_API_URL=http://127.0.0.1:8000
```

## Deployment (Vercel + Render + PostgreSQL)

### Backend (Render)
- Root Directory: `backend`
- Build Command: `pip install -r requirements.txt`
- Start Command: `uvicorn main:app --host 0.0.0.0 --port $PORT`
- Env Vars: `GROQ_API_KEY`, `GROQ_MODEL=openai/gpt-oss-120b`, `DATABASE_URL`, `ENVIRONMENT=production`, `CORS_ORIGINS=https://your-app.vercel.app`

### Frontend (Vercel)
- Root Directory: `frontend`
- Build Command: `npm run build`
- Output Directory: `build`
- Env Vars: `REACT_APP_API_URL=https://your-backend.onrender.com`

## Tests

```bash
# Backend
cd backend && pytest -v

# Frontend
cd frontend && npm test
```

## Example Prompts

- `Today I met with Dr. Smith and discussed product X efficiency. The sentiment was positive and I shared the brochures.`
- `Sorry, the name was actually Dr. John and the sentiment was negative.`
- `Summarize this interaction`
- `Suggest follow-up actions`
- `Extract medical and CRM entities`

## Author

**Pritam Gangurde**
- LinkedIn: https://www.linkedin.com/in/pritam-gangurde-b51528249
- GitHub: https://github.com/pritt18

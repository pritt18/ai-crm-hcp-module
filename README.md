# 🧠 AI-First CRM HCP Module – Log Interaction Screen

## 📌 Overview

This project is an **AI-powered CRM module** designed for Healthcare Professionals (HCPs).
It enables users to log interactions using a **conversational AI assistant** instead of manually filling forms.

The left **Log HCP Interaction** form is strictly non-editable manually and is controlled through the right **AI Assistant** chat panel via an LLM-driven **LangGraph `StateGraph`** agent powered by **Groq**.

---

## 🚀 Features

- Split-screen UI: read-only **Log HCP Interaction** form on the left + **AI Assistant** chat on the right
- LLM-driven **LangGraph `StateGraph`** agent with tool binding (`ChatGroq` + `ToolNode`)
- **5 LangGraph Tools**:
  1. `log_interaction_tool` — extracts structured interaction fields (`hcp_name`, `interaction_type`, `date`, `time`, `attendees`, `topics`, `materials_shared`, `samples`, `sentiment`, `outcomes`, `follow_up`, `ai_suggested_followups`)
  2. `edit_interaction_tool` — updates **only** the fields explicitly requested while preserving all unchanged fields
  3. `summarize_interaction_tool` — generates a structured executive summary of the interaction or voice note
  4. `suggest_followup_tool` — generates actionable follow-up suggestions and adds follow-ups via AI
  5. `extract_entities_tool` — extracts medical/CRM entities (HCP, therapeutic area, products, materials, sentiment, signals)
- Real-time Redux state synchronization (`UPDATE_FORM`, `RESET_FORM`)
- SQL database persistence supporting **PostgreSQL**, **MySQL**, or **SQLite** via `DATABASE_URL`

---

## 🧰 Tech Stack

### Frontend
- React.js (`react`, `react-dom`)
- Redux (`redux`, `react-redux`)
- Axios
- Google `Inter` font

### Backend
- Python (FastAPI, Uvicorn, Pydantic)
- LangGraph (`StateGraph`, `ToolNode`, `tools_condition`)
- LangChain Groq (`langchain-groq`, `openai/gpt-oss-120b` default, configurable via `GROQ_MODEL`)
- SQLAlchemy (`psycopg2-binary` for PostgreSQL, `pymysql` for MySQL, built-in `sqlite3` fallback)

---

## ⚙️ Local Setup Instructions

### 1. Clone Repository

```bash
git clone https://github.com/pritt18/ai-crm-hcp-module.git
cd ai-crm-hcp-module
```

### 2. Backend Setup

```bash
cd backend
python -m venv venv
# Windows:
venv\Scripts\activate
# macOS/Linux:
# source venv/bin/activate

pip install -r requirements.txt
```

Copy `backend/.env.example` to `backend/.env` and configure your credentials:

```env
GROQ_API_KEY=your_api_key_here
GROQ_MODEL=openai/gpt-oss-120b
ENVIRONMENT=development
CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000

# Optional: configure PostgreSQL or MySQL (defaults to local SQLite if blank)
# DATABASE_URL=postgresql://user:password@host:5432/dbname?sslmode=require
# DATABASE_URL=mysql+pymysql://root:@localhost:3306/ai_crm
DATABASE_URL=
```

Start the FastAPI server:

```bash
uvicorn main:app --reload
```

Backend runs on `http://127.0.0.1:8000`.

### 3. Frontend Setup

```bash
cd frontend
npm install
npm start
```

Frontend runs on `http://localhost:3000`. Optional `frontend/.env`:

```env
REACT_APP_API_URL=http://127.0.0.1:8000
```

---

## 🚀 Production Deployment (Vercel + Render + Hosted PostgreSQL)

### Backend (Render)
- **Root Directory**: `backend`
- **Build Command**: `pip install -r requirements.txt`
- **Start Command**: `uvicorn main:app --host 0.0.0.0 --port $PORT`
- **Environment Variables**: `GROQ_API_KEY`, `GROQ_MODEL=openai/gpt-oss-120b`, `DATABASE_URL`, `ENVIRONMENT=production`, `CORS_ORIGINS=https://your-app.vercel.app`

### Frontend (Vercel)
- **Root Directory**: `frontend`
- **Build Command**: `npm run build`
- **Output Directory**: `build`
- **Environment Variables**: `REACT_APP_API_URL=https://your-backend.onrender.com`

---

## 🧪 Running Tests

### Backend (`pytest`)
```bash
cd backend
pytest -v
```

### Frontend (`Jest` / Testing Library)
```bash
cd frontend
npm test
```

---

## 💬 Example Prompts

```text
Today I met with Dr. Smith and discussed product X efficiency. The sentiment was positive and I shared the brochures.
```

```text
Sorry, the name was actually Dr. John and the sentiment was negative.
```

```text
Summarize this interaction
```

```text
Suggest follow-up actions
```

```text
Extract medical and CRM entities
```

---

## 👨‍💻 Author

**Pritam Gangurde**
- LinkedIn: https://www.linkedin.com/in/pritam-gangurde-b51528249
- GitHub: https://github.com/pritt18

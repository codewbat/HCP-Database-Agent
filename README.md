# 📊 AIVOA CRM - AI-First HCP Module (Assignment Submission)

An AI-first Customer Relationship Management (CRM) system for Healthcare Professional (HCP) interactions, built with **React**, **Redux Toolkit**, **FastAPI**, **LangGraph**, and the **Groq LLM Engine (Gemma-2-9b-it)**.

---

## 🤖 LangGraph Agent & Tools Role

The LangGraph Agent acts as the central orchestrator for all unstructured user queries. Instead of relying on hardcoded routing, the Agent classifies user intent, routes payloads through a multi-level state validation hierarchy, and runs specific agentic tools to manage HCP database interactions.

### The 5 LangGraph Tools Implemented:

1. **Log Interaction (`log_interaction`)**:
   - **Role**: Automatically extracts entities (Doctor Name, Date, Attendees, Specialty, Products, Sentiment, Outcomes) from conversational notes.
   - **RAG Validation**: Queries the vector store to cross-verify product details and pricing tiers.
   - **Persistence**: Persists the structured interaction to the SQL CRM database and indexes it in the vector store.
2. **Edit Interaction (`edit_interaction`)**:
   - **Role**: Modifies existing database entries.
   - **AI-first lookup**: Resolves the doctor name dynamically (e.g. "Dr. Rahul Kumar") to the correct database ID, validates formatting, runs RAG re-analysis on updated notes, and updates the SQL database.
3. **Search Interactions (`search_interactions`)**:
   - **Role**: Performs a semantic RAG similarity search across both static product guidelines and logged HCP interactions.
   - **Layout**: Neatly categorizes matches into Logged CRM Interactions and Reference Guidelines.
4. **Dashboard Summary (`dashboard_summary`)**:
   - **Role**: Calculates metrics (total interactions, average sentiment score, trends) and generates data-driven executive comparative reports using the LangChain `PydanticOutputParser` to ensure structured data schema validity.
5. **Follow-up Action Generator (`followup_generator`)**:
   - **Role**: Extracts action points, sets priorities (High/Medium/Low), schedules timelines (e.g. 7 days), assigns reps, and appends the follow-up tasks directly into the matching Doctor's existing interaction log in the database.

---

## 🚀 Features

- **Side-by-Side Dual Interface**: Log HCP interactions via a structured form on the left, or chat with the AI assistant on the right.
- **Dynamic State Syncing**: Form fields, tags (materials/samples), and sentiments are populated live on the screen as the AI parses the conversation.
- **Dynamic List Refreshes**: Whenever interactions are logged, edited, or updated with follow-ups, the "Recently Logged Interactions" list card updates instantly in real-time.
- **Responsive Layout**: Designed with Google Inter typography and fully responsive layouts that eliminate scrollbar overflows.

---

## 📁 Project Structure

```
├── backend/
│   ├── app/
│   │   ├── agents/          # LangGraph state workflow, agent graph, and the 5 tools
│   │   │   ├── tools/       # Multi-level tool nodes (Log, Edit, Search, Dash, Followup)
│   │   │   ├── base_tool.py
│   │   │   ├── hcp_agent.py # Intent classifier and response compiler
│   │   │   ├── rag.py       # RAG Vector Store service (ChromaDB + sentence-transformers)
│   │   │   └── utils.py     # Global markdown/JSON parsers
│   │   ├── models/          # SQL Database Models (SQLAlchemy)
│   │   ├── routes/          # FastAPI API Endpoints
│   │   └── database.py      # SQLite / Postgres Connection engine
│   ├── main.py              # Backend entrypoint
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/      # React components (Form, Chat, Interaction List)
│   │   ├── store/           # Redux state slices & actions
│   │   ├── App.tsx
│   │   └── index.css
│   └── package.json
```

---

## 📋 Prerequisites

- **Node.js 18+**
- **Python 3.10+**
- **Groq API key** (free tier at [console.groq.com](https://console.groq.com))

---

## 🚀 Installation & Setup

#### 1. Backend Setup
```bash
cd backend
python -m venv venv

# On Windows:
.\venv\Scripts\activate
# On macOS/Linux:
source venv/bin/activate

pip install -r requirements.txt

# Create .env file inside backend folder with:
GROQ_API_KEY=your_groq_api_key_here

uvicorn main:app --reload
```

#### 2. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` in your browser.

---

## 📺 Step-by-Step Video Walkthrough Guide

To present a compelling 10-15 minute demo for your submission:

1. **GREETING DEMO**: Type `hi` in the chat. Show that the AI responds with the customized greeting.
2. **LOG INTERACTION DEMO**: Copy-paste:
   > *`Yesterday I met Dr. Rahul Kumar. We discussed the Prodo-X Healthcare tier pricing ($499/month) and HIPAA compliance guidelines. He was extremely positive and excited to start.`*
   - *Point out that the left form auto-populates instantly (HCP Name, date, sentiment: Positive, and AI-Suggested Follow-ups).*
   - *Click the blue "Log HCP Interaction" button on the form to persist it. Show that it appears in the list below.*
3. **SEARCH DEMO**: Type:
   > *`Search logs for Rahul Kumar pricing`*
   - *Show that the AI lists the logged meetings and reference catalog tiers separately.*
4. **EDIT DEMO**: Type:
   > *`Edit the interaction for Dr. Rahul Kumar and change the notes to: "Rahul Kumar confirmed they want to start the integration and requested the custom proposal within 48 hours."`*
   - *Show that it finds Rahul Kumar by name in the database, updates the card in the list, and prints a formatted timestamp.*
5. **DASHBOARD DEMO**: Type:
   > *`Show me the dashboard metrics summary and sentiment trends`*
   - *Show the parsed metrics, tables, and recommendations.*
6. **FOLLOW-UP GENERATION**: Type:
   > *`Generate follow-up actions and priorities for Dr. Rahul Kumar: "Need to schedule a HIPAA compliance training session for their clinical staff next Tuesday."`*
   - *Show that it updates the list card live with new action items.*

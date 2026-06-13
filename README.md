# AI Financial Research Agent

[![FastAPI](https://img.shields.io/badge/FastAPI-005571?style=flat&logo=fastapi)](https://fastapi.tiangolo.com/)
[![LangGraph](https://img.shields.io/badge/LangGraph-2C3E50?style=flat)](https://github.com/langchain-ai/langgraph)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-336791?style=flat&logo=postgresql)](https://www.postgresql.org/)
[![Docker](https://img.shields.io/badge/Docker-2496ED?style=flat&logo=docker)](https://www.docker.com/)
[![OpenAI](https://img.shields.io/badge/OpenAI-412991?style=flat&logo=openai)](https://openai.com/)

Production-style AI financial research agent with LangGraph workflows, OpenAI structured outputs, pgvector retrieval, LangSmith tracing, API security, and an interactive report dashboard.

---

## Key Capabilities

Given an annual report PDF, the agent performs:

1. **Semantic Document Search**: Embeds and indexes chunks using PostgreSQL's `pgvector` extension for relevant semantic search.
2. **Financial Data Extraction**: Extracts structured statements using OpenAI structured outputs.
3. **Ratio Computation**: Calculates standard financial ratios such as Current Ratio, Debt-to-Equity, ROE, and Net Profit Margin.
4. **Automated Verification**: Uses a verification loop to check ratio mathematics and report completeness.
5. **Markdown Synthesis**: Generates an executive summary and analytical financial report.

---

## System Architecture & Workflow

The agent uses a planning-execution-verification loop structured as a LangGraph state machine:

```mermaid
graph TD
    User([User Request]) -->|Upload PDF & Analyze| FastAPI[FastAPI App]

    subgraph LangGraph Machine
        FastAPI -->|Start Task| State[(Agent State)]
        State --> Planner[Planner Node]
        Planner --> Router{Tool Router}

        Router -->|search_document| Search[Search Tool]
        Router -->|extract_financials| Extract[Extract Tool]
        Router -->|calculate_ratios| Calc[Ratios Tool]
        Router -->|generate_summary| Summarize[Summary Tool]

        Search & Extract & Calc & Summarize --> Exec[Execution Node]
        Exec --> Verifier[Verification Node]

        Verifier -->|Verification Failed| Planner
        Verifier -->|Verification Passed| Report[Final Report Node]
    end

    Search -->|RAG Query| pgvector[(PostgreSQL + pgvector)]
    Extract -->|Structured Schema| OpenAI[OpenAI API]
    Report -->|Write Report| DB[(Relational DB)]
    Report -->|Response| User
```

### Flow Breakdown

1. **Planner**: Creates an execution plan based on the company, document, and user requirements.
2. **Execution**: Runs tools that search chunks, extract financials, calculate ratios, and draft the report.
3. **Verification**: Checks formulas, completeness, and report consistency.
4. **Final Report**: Writes the report, financials, and calculated ratios to the database.

---

## Repository Directory Structure

```text
financial-research-agent/
|-- .github/
|   `-- workflows/
|       `-- ci.yml                  # CI pipeline (Ruff + pytest)
|-- backend/
|   |-- app/
|   |   |-- api/                    # FastAPI routers and dependencies
|   |   |-- agent/                  # LangGraph state machine, nodes, and tools
|   |   |-- services/               # PDF parsing and LLM wrapper classes
|   |   |-- config.py               # Settings manager
|   |   `-- main.py                 # Application entry point
|   |-- tests/                      # Integration and unit tests
|   |-- Dockerfile                  # Backend container build
|   `-- requirements.txt            # Backend dependencies
|-- frontend/
|   |-- Dockerfile                  # Streamlit container build
|   |-- requirements.txt            # Dashboard dependencies
|   `-- streamlit_app.py            # Interactive report dashboard
|-- samples/
|   `-- sample_financial_report.pdf # Fictional demo PDF
|-- docker-compose.yml              # Local multi-service orchestrator
|-- .env.example                    # Env template
|-- pyproject.toml                  # Python tools configuration
`-- README.md                       # This file
```

---

## Getting Started

### Prerequisites

- [Docker & Docker Compose](https://www.docker.com/products/docker-desktop/)
- An [OpenAI API key](https://platform.openai.com/)

### Running with Docker

1. Clone the repository:

   ```bash
   git clone https://github.com/your-username/financial-research-agent.git
   cd financial-research-agent
   ```

2. Configure your environment:

   ```bash
   cp .env.example .env
   ```

   Set at least:

   ```env
   OPENAI_API_KEY=sk-...
   API_KEY=change_me_for_local_demo
   ```

3. Start the stack:

   ```bash
   docker compose up --build
   ```

This starts:

- FastAPI backend at `http://localhost:8000`
- Streamlit dashboard at `http://localhost:8501`
- PostgreSQL with pgvector at `localhost:5432`

### Optional LangSmith Tracing

Set these values in `.env` to trace LangGraph execution in LangSmith:

```env
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=lsv2_...
LANGSMITH_PROJECT=financial-research-agent
```

### API Security

Set `API_KEY` in `.env` and send it with each API request:

```bash
-H 'X-API-Key: change_me_for_local_demo'
```

The backend also applies a simple in-memory rate limit controlled by:

```env
RATE_LIMIT_REQUESTS=60
RATE_LIMIT_WINDOW_SECONDS=60
```

### Demo PDF

A fictional sample PDF is included at:

```text
samples/sample_financial_report.pdf
```

Use it to validate the upload flow without downloading an external annual report.

---

## API Usage Guide

Interactive Swagger API docs are available at `http://localhost:8000/docs`.

### 1. Upload a Financial PDF

```bash
curl -X 'POST' \
  'http://localhost:8000/api/v1/documents/upload' \
  -H 'accept: application/json' \
  -H 'X-API-Key: change_me_for_local_demo' \
  -H 'Content-Type: multipart/form-data' \
  -F 'file=@samples/sample_financial_report.pdf;type=application/pdf'
```

Returns a JSON response containing the `document_id`.

### 2. Trigger Agent Analysis

```bash
curl -X 'POST' \
  'http://localhost:8000/api/v1/research/analyze' \
  -H 'X-API-Key: change_me_for_local_demo' \
  -H 'Content-Type: application/json' \
  -d '{
    "document_id": "YOUR-DOCUMENT-UUID",
    "company_name": "Acme Financial Services",
    "fiscal_year": "2024"
  }'
```

Returns a `task_id` for tracking the background LangGraph execution.

### 3. Fetch Final Financial Report

```bash
curl -X 'GET' 'http://localhost:8000/api/v1/reports/YOUR-DOCUMENT-UUID' \
  -H 'X-API-Key: change_me_for_local_demo'
```

Returns the finalized Markdown research report.

### Streamlit Dashboard

After `docker compose up --build`, open:

```text
http://localhost:8501
```

The dashboard supports PDF upload, analysis kickoff, status checks, and Markdown report viewing.

---

## Testing and Linting

Install dependencies:

```bash
pip install -r backend/requirements.txt
pip install -r frontend/requirements.txt
```

Run tests:

```bash
PYTHONPATH=backend pytest backend/tests/
```

Run Ruff:

```bash
ruff check backend/ frontend/
ruff format backend/ frontend/
```

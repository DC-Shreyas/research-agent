# 🤖 Agentic Research Assistant using Generative AI

A professional multi-agent research suite that automates the collection of web sources, performs advanced summarization, verifies claims, highlights evidence gaps, and compiles a beautifully cited report with PDF and Markdown exports. 

Built with **Python**, **Streamlit**, and **SQLite**, it features a gorgeous modern glassmorphic interface, custom typography, real-time agent execution status trackers, and fallback mechanisms that allow the app to work seamlessly even without API keys.

---

## 🏗️ Multi-Agent Swarm Workflow

The application runs a sequence of specialized agents that collaborate to turn a raw topic query into a verified, cited research document.

```mermaid
graph TD
    A[Topic Input] --> B[Search Agent]
    B -->|Tavily API / DDG Fallback| C[Web Source Collector]
    C --> D[Summarizer Agent]
    D -->|OpenAI LLM / Metric Text Scoring| E[Evidence Extractor]
    E --> F[Verifier Agent]
    F -->|Cross-Reference & Gap Analysis| G[Claim Verification Matrix]
    G --> H[Writer Agent]
    H -->|Citation Placement & Synthesis| I[Cited Research Report]
    I --> J[SQLite Database Persistence]
    I --> K[Markdown / ReportLab PDF Exporter]
```

---

## ✨ Features

- **💡 Deep Semantic Research**: Automated query expansion and multi-step web scraping to capture original page content.
- **🛡️ Fact & Evidence Verification**: Evaluates evidence strength, assigns source credibility ratings (`HIGH`, `MEDIUM`, `LOW`), identifies contradictory information, and flags critical evidence gaps.
- **📁 Research Vault & History**: Uses an SQLite database to store and list past research. Reload previously generated reports in an instant.
- **🖨️ Premium Export Engine**:
  - Direct download as a formatted **Markdown Document**.
  - Direct download as a **Premium PDF** built programmatically using ReportLab (features elegant color accents, tables, and typography matching source credibility levels).
- **🎨 Elite Visual Design & Glassmorphism**:
  - Implements the modern **Outfit** Google Font.
  - Soft-colored, responsive credibility badges and styled status indicators.
  - Elegant glassmorphic cards with subtle micro-interactions and transitions on hover.
  - Real-time operation progress logging with interactive step-by-step progress bars and expandable agent status banners.
- **🔄 Robust Fallback Pipelines**:
  - **Search**: Tavily Advanced Search $\rightarrow$ DuckDuckGo Lite Scraper $\rightarrow$ Pre-configured High-Quality Demo Sources.
  - **Summarization**: OpenAI Cognitive LLM $\rightarrow$ Sentence extraction based on semantic relevance.
  - **Verification/Writing**: OpenAI structured JSON completion $\rightarrow$ Deterministic claim matching and automated keyword synthesis.

---

## 🛠️ Tech Stack

- **Frontend**: [Streamlit](https://streamlit.io/) (Visual UI & state orchestration)
- **AI Models**: [OpenAI GPT Models](https://platform.openai.com/) (Cognitive reasoning for summarization, verification, and writing)
- **Web Retrieval**: [Tavily Search API](https://tavily.com/) & [BeautifulSoup4](https://www.crummy.com/software/BeautifulSoup/) (Deep crawling and boilerplate cleaning)
- **Database**: SQLite3 (Local JSON-based document store for persistence)
- **PDF Generation**: [ReportLab](https://www.reportlab.com/) (Programmatic canvas layouts, custom table structures, and styles)

---

## 🚀 Setup & Installation

### 1. Initialize Python Environment

Create a virtual environment and activate it based on your operating system:

**On Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**On macOS/Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Install Project Dependencies

Install the requirements from the workspace root:
```bash
pip install -r requirements.txt
```

### 3. Configure Environment Variables

Copy the template `.env.example` file to `.env`:

**On Windows (PowerShell):**
```powershell
copy .env.example .env
```

**On macOS/Linux:**
```bash
cp .env.example .env
```

Open `.env` and fill in your keys if you have them:
```ini
OPENAI_API_KEY=your_openai_key_here
TAVILY_API_KEY=your_tavily_key_here
OPENAI_MODEL=gpt-4o-mini
DATABASE_PATH=research_history.db
```

> [!NOTE]
> The application runs fully out-of-the-box in **Offline / Demo Mode** even without configuring API keys. It will use DuckDuckGo and deterministic local heuristics to complete the workflow.

---

## 🏃 Running the Application

Launch the Streamlit server from the root of your workspace:

```bash
streamlit run app.py
```

Streamlit will spin up a local development server, typically accessible at [http://localhost:8501](http://localhost:8501).

---

## 📂 Project Architecture

```text
multi-agent-project/
├── app.py                      # Main Streamlit UI, premium visual layout, and run orchestrator
├── requirements.txt            # Python dependencies (Streamlit, OpenAI, ReportLab, etc.)
├── .env.example                # Configuration template for credentials & local paths
├── research_history.db         # Auto-generated SQLite database for saving research runs
└── research_assistant/         # Core application package
    ├── __init__.py             # Package initializer
    ├── config.py               # Settings manager (parses .env, defaults options)
    ├── models.py               # Data models (dataclasses for Source, VerificationResult, ResearchReport)
    ├── database.py             # SQLite interface for saving and reloading reports
    ├── exporter.py             # Exporters for Markdown and high-end ReportLab PDFs
    ├── workflow.py             # Pipeline runner managing states, steps, and progress generators
    └── agents.py               # Swarm definitions (Search, Summarizer, Verifier, Writer)
```

---

## 🕵️‍♂️ Under the Hood: Agent Swarm Operations

### 1. Search Agent (`SearchAgent`)
Formulates target-specific queries. Attempts to search using the advanced Tavily client. If not configured or rate-limited, it falls back to parsing DuckDuckGo's Lite HTML search. It then scrapes paragraphs, strips out scripts/stylesheets/headers/footers, and extracts the top 3,000 characters of page content.

### 2. Summarizer Agent (`SummarizerAgent`)
Processes raw text to extract concise points. With OpenAI active, it issues structured prompts asking for two evidence-focused sentences. Without OpenAI, it falls back to a deterministic sentence splitter. It automatically estimates source credibility:
* **HIGH**: `.edu`, `.gov`, medical or academic publishers, high-quality journals, and renowned news bureaus.
* **LOW**: Blog pages, public forums, or social networks.
* **MEDIUM**: Standard corporate and general domains.

### 3. Verifier Agent (`VerifierAgent`)
Performs evidence verification. With OpenAI active, it issues strict schema guidelines for a structured JSON response checking claims. Under the deterministic fallback, it evaluates shared keywords between findings and summaries to score the evidence, removing weak or unsupported findings, and raising warnings if the source list is too small or lacks high-authority sources.

### 4. Writer Agent (`WriterAgent`)
Integrates findings, pros, cons, and limitations. When powered by OpenAI, it outputs structured JSON containing professional syntheses and citation placements. When running offline, it maps claims to their original sources and compiles bulleted summaries, suggestions, and further reading links.

---

## 📝 Suggested Topics to Try

* **Generative AI**: *Impact of generative AI on education*
* **Healthcare & Biotech**: *AI in healthcare diagnosis*
* **Geopolitics & Infrastructure**: *Renewable energy adoption in India*
* **Security & Defense**: *Cybersecurity risks of large language models*
* **Sociology & Work**: *Effects of remote work on productivity*

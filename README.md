# ResolveIQ — Customer Complaint Resolution System

An end-to-end AI/NLP system that analyzes single-message and multi-turn customer conversations, identifies the **complaint category**, **specific issues**, **urgency score**, and **sentiment**, extracts key entities (order/invoice IDs, amounts, error codes, emails, timeframes), and routes tickets to the appropriate **support team with SLA targets** and a **drafted reply**.

## Architecture

- **ML Pipeline (`ml/build_dataset_and_train.py`)**:
  - Audited the original Kaggle `customer_support_tickets.csv` (8,469 rows) and proved via χ² test that its labels are statistically independent of ticket subject (`p = 0.9807` for Subject vs Type, `p = 0.6480` for Subject vs Priority) — explaining why the baseline `category_model.joblib` achieved only ~18.6% CV accuracy (random chance = 20%).
  - Built a curated 2,380-row multi-turn conversation dataset across 7 operational categories (`ml/data/curated_complaints.csv`).
  - Trained `ml/artifacts/category_model_v2.joblib` using a `FeatureUnion` of word `(1,2)` + char-wb `(3,5)` TF-IDF + calibrated `LogisticRegression`.
  - Evaluated on 35 unseen handcrafted customer complaints: **88.6% accuracy / 0.881 Macro F1** (metrics saved in `ml/artifacts/model_metrics.json`).
- **NLP & Routing Services (`app/services/`)**:
  - `conversation_parser.py` — separates customer vs agent turns, detects repeat contacts.
  - `entity_extractor.py` — extracts order/invoice IDs, monetary amounts, emails, phones, error codes, and timeframes.
  - `issue_detector.py` — 26 concrete issue signatures with evidence snippet highlighting.
  - `urgency_engine.py` — explainable 0–100 urgency scorer (`Critical`, `High`, `Medium`, `Low`) + sentiment polarity.
  - `router.py` — DB-backed team routing, SLA calculation, auto-escalation on Critical/repeat high-urgency tickets, low-confidence human-review guard, action checklist, and personalized reply draft.
  - `analyzer.py` — fuses ML class probabilities with issue signature signals for high-precision classification.
- **Backend API (`app/main.py`, `app/routes/`)**: FastAPI + SQLAlchemy (SQLite at `data/complaints.db`) with REST endpoints for single & batch analysis, filtering/search/pagination, ticket overrides & audit trail, CSV export, analytics overview, and live routing rule editing.
- **Web Dashboard (`app/static/`)**: Clean, zero-dependency operations console served directly at `/` with 4 views: **Analyze**, **Complaint Queue** (with slide-over ticket editor & audit log), **Batch Triage**, and **Analytics & Routing**.

## Quick Start

```powershell
# 1. Train/refresh the v2 category model (optional — artifact is already built)
.\venv\Scripts\python.exe ml/build_dataset_and_train.py

# 2. Run unit & end-to-end pipeline tests
.\venv\Scripts\python.exe -m unittest tests/test_system.py -v

# 3. Start the FastAPI server + web dashboard
.\venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

Open **http://localhost:8000** for the triage workbench or **http://localhost:8000/docs** for interactive OpenAPI documentation.

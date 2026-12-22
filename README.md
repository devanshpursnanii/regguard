# RegGuard – Automated GDPR Compliance Analysis via Multi-Architecture RAG

RegGuard is an end-to-end compliance auditing system that evaluates corporate privacy policies against European Union General Data Protection Regulation (**GDPR**) requirements (specifically Articles 13 & 14).

It benchmarks and deploys three distinct Retrieval-Augmented Generation (**RAG**) paradigms:
1. **Flat RAG** – Semantic dense vector retrieval over localized document chunks.
2. **RAPTOR** – Recursive Abstractive Processing for Tree-Organized Retrieval (hierarchical clustering and recursive summarization for multi-level granularity).
3. **GraphRAG** – Knowledge graph-guided retrieval using Neo4j to enforce regulatory ontology paths (`GDPRArticle` → `Requirement` → `PolicyChunk` ← `PolicySection`).

The project provides a **FastAPI** backend serving inference and automated evaluation pipelines, an interactive multi-page **Streamlit** dashboard with interactive visualizers (Plotly Icicle, D3/SVG tree viewer, Mermaid query tracing), and an automated LLM-as-a-Judge comparison engine powered by Groq (`openai/gpt-oss-120b`).

---

## 🌟 Key Highlights

- **Ground Truth Benchmark**: 14 curated GDPR compliance requirements across Articles 13 and 14 with gold standard labels (`Covered`, `Partial`, `Absent`) evaluated against Google's Privacy Policy.
- **Three RAG Architectures Evaluated**:
  - Direct baseline vector search (ChromaDB)
  - Recursive tree summarization with 91 nodes across 3 abstraction levels (RAPTOR)
  - Neo4j labeled property graph with cosine-similarity semantic linking (GraphRAG)
- **Evaluation Metrics**: Complete evaluation dataset reporting Per-class Precision, Recall, Macro F1, Accuracy, and Confusion Matrices.
- **Production-grade API**: FastAPI service providing isolated Q&A endpoints for each architecture, metadata-rich citations, health checks, and a 3-way LLM-as-a-Judge comparison endpoint (`POST /compare/query-all`).
- **Interactive Web Interface**: Streamlit application featuring live PDF document viewers, dynamic Mermaid flowcharts, interactive Plotly Icicle and SVG tree explorers, interactive query sandboxes, and head-to-head compliance judging.

---

## 📊 Dataset & Corpus Overview

| Dataset Element | Source Document / Specification | Statistics / Details |
| :--- | :--- | :--- |
| **Regulatory Benchmark** | Regulation (EU) 2016/679 (GDPR) | 88 pages, 99 formal Articles, 173 recitals |
| **Target Policy** | Google Privacy Policy (`google_privacy_policy_en.pdf`) | 36 pages, 11 structural sections, ~14,000 words |
| **Policy Chunks** | Sliding window with structural metadata | **79 chunks**, character offsets, section IDs, page numbers |
| **Audited Requirements** | GDPR Articles 13 (Direct) & 14 (Indirect) | **14 formal requirements** with gold labels & scopes |
| **Label Distribution** | Benchmark ground truth | **Covered**: 3, **Partial**: 8, **Absent**: 3 |

### 14 Audited GDPR Requirements

1. **GDPR13-01**: Identity and contact details of data controller (`Partial`)
2. **GDPR13-02**: Contact details of Data Protection Officer (DPO) (`Absent`)
3. **GDPR13-03**: Purposes of processing and legal basis for each purpose (`Partial`)
4. **GDPR13-04**: Legitimate interests pursued by controller or third party (`Absent`)
5. **GDPR13-05**: Recipients or categories of recipients of personal data (`Covered`)
6. **GDPR13-06**: International transfers outside EU and safeguards (`Partial`)
7. **GDPR13-07**: Data retention periods or criteria (`Covered`)
8. **GDPR13-08**: Data subject rights (access, erasure, objection, etc.) (`Partial`)
9. **GDPR13-09**: Right to withdraw consent anytime (`Partial`)
10. **GDPR13-10**: Right to lodge a complaint with a supervisory authority (`Partial`)
11. **GDPR13-11**: Statutory/contractual requirement & failure consequences (`Absent`)
12. **GDPR13-12**: Meaningful information on automated decision-making/profiling (`Partial`)
13. **GDPR14-01**: Categories of personal data obtained from third parties (`Partial`)
14. **GDPR14-02**: Sources from which indirect personal data originate (`Covered`)

---

## 🏗️ Architecture Comparison

```
+--------------------------------------------------------------------------------------------------+
|                                        RegGuard System                                           |
+--------------------------------------------------------------------------------------------------+
|                                                                                                  |
|   1. Flat RAG                2. RAPTOR                     3. GraphRAG                           |
|   +-------------------+      +-----------------------+     +-------------------------------+     |
|   | 79 Raw Chunks     |      | 79 Leaf Chunks        |     | GDPR Articles (99)            |     |
|   |         |         |      |         |             |     |       | (HAS_REQUIREMENT)     |     |
|   |  all-MiniLM-L6-v2 |      |  Agglomerative        |     | 14 Requirements               |     |
|   |         |         |      |  Clustering + Groq    |     |       | (MATCHES - Cosine)    |     |
|   | ChromaDB Flat     |      |  Recursive Summaries  |     | 79 Policy Chunks              |     |
|   | Collection        |      |  (91 Total Nodes)     |     |       ^ (CONTAINS)            |     |
|   |         |         |      |         |             |     | 11 Policy Sections            |     |
|   | Top-k Cosine Sim  |      | Hierarchical Search   |     | Neo4j Cypher Traversal        |     |
|   +-------------------+      +-----------------------+     +-------------------------------+     |
|             \                           |                           /                            |
|              \                          |                          /                             |
|               +-------------------------+-------------------------+                              |
|                                         |                                                        |
|                                         v                                                        |
|                    FastAPI Backend + Groq LLM (gpt-oss-120b)                                     |
|                                         |                                                        |
|                   +---------------------+---------------------+                                  |
|                   |                                           |                                  |
|                   v                                           v                                  |
|     Streamlit Interactive UI                    LLM-as-a-Judge 3-Way                             |
|     (Icicle, Tree, Chat, Mermaids)              Evaluation Engine                                |
+--------------------------------------------------------------------------------------------------+
```

### 1. Flat RAG
- **Index**: 79 chunks embedded using `sentence-transformers/all-MiniLM-L6-v2` stored in ChromaDB (`google_policy_flat_rag`).
- **Retrieval**: Standard Top-K cosine distance retrieval.
- **Strengths**: Low latency, lightweight, highly effective for specific factual lookups (e.g., retention definitions, cookie types).
- **Weaknesses**: Lacks thematic or cross-section context; can miss implicit obligations distributed across multiple policy sections.

### 2. RAPTOR (Recursive Abstractive Processing for Tree-Organized Retrieval)
- **Index**: Multi-level hierarchical tree structure built using Agglomerative Clustering (cosine distance thresholding) and recursive summarization with `openai/gpt-oss-120b`.
- **Tree Composition**:
  - **Level 0 (Leaves)**: 79 raw policy chunks.
  - **Level 1 (Clusters)**: 9 thematic summaries.
  - **Level 2 (Roots)**: 3 high-level synthesized summaries.
  - **Total Index Nodes**: 91 nodes stored in ChromaDB (`google_policy_raptor`).
- **Retrieval**: Traverses across all tree levels, retrieving granular evidence alongside higher-level synthesized summaries.
- **Strengths**: Best overall benchmark accuracy; excels at nuanced categories (e.g., "Partial" coverage determination).

### 3. GraphRAG (Knowledge Graph RAG with Neo4j)
- **Graph Schema**:
  - Nodes: `(:GDPRArticle)`, `(:Requirement)`, `(:PolicyChunk)`, `(:PolicySection)`.
  - Relationships:
    - `(:GDPRArticle)-[:HAS_REQUIREMENT]->(:Requirement)`
    - `(:Requirement)-[:MATCHES {similarity, rank}]->(:PolicyChunk)`
    - `(:PolicySection)-[:CONTAINS]->(:PolicyChunk)`
- **Retrieval Strategy**: Dual-stage graph traversal:
  1. Semantic requirement resolution: Computes cosine similarity between user query and all 14 GDPR requirements.
  2. Cypher traversal: Expands along `[:MATCHES]` edges to extract top policy chunks and trace parent policy sections.
- **Strengths**: Strict provenance, zero hallucination of legal scope, explicit regulatory audit trail, and visual Mermaid path generation.

---

## 📈 Benchmark & Evaluation Results

All pipelines were tested on the identical 14 GDPR Article 13 & 14 requirement ground-truth suite using `openai/gpt-oss-120b`:

### Pipeline Performance Summary

| Metric | Flat RAG | RAPTOR | GraphRAG |
| :--- | :---: | :---: | :---: |
| **Evaluated Requirements** | 14 | 14 (13 parsed in strict run) | 14 |
| **Overall Accuracy** | **64.3% – 78.6%** | **71.4% – 76.9%** | **71.4%** |
| **Macro F1-Score** | 0.6718 | **0.7389** | **0.7556** |
| **Macro Precision** | 0.7429 | 0.8190 | **0.8095** |
| **Macro Recall** | 0.7222 | 0.7500 | **0.8333** |
| **Covered F1** | 0.8000 | 0.6667 | **1.0000** |
| **Partial F1** | 0.6154 | **0.8000** | 0.6667 |
| **Absent F1** | 0.6000 | **0.7500** | 0.6000 |

> **Key Finding**: 
> - **RAPTOR** achieves superior performance on difficult `Partial` compliance classifications (F1: 0.80) due to thematic summarization.
> - **GraphRAG** achieves perfect precision and recall on explicitly `Covered` provisions (F1: 1.00) and the highest Macro Recall (83.3%) through structured relationship traversal.
> - **Flat RAG** is fastest, but tends to misclassify partial compliance as `Absent` when statements are split across different sections.

---

## 📂 Repository Directory Structure

```
major_latest/
├── api/                           # FastAPI backend application
│   ├── main.py                    # App entrypoint, CORS, router mounts
│   ├── schemas.py                 # Pydantic models (QueryRequest, AnswerResponse, etc.)
│   ├── llm.py                     # Groq LLM integration & 2-way/3-way LLM-as-a-Judge
│   ├── utils.py                   # ChromaDB persistent collection loaders
│   ├── visualization.py           # Visualization endpoint utilities
│   └── routers/
│       ├── flat.py                # Flat RAG query endpoint & Mermaid diagram
│       ├── raptor.py              # RAPTOR query endpoint & tree traversal
│       ├── graph.py               # GraphRAG Neo4j query endpoint & schema traversal
│       ├── compare.py             # Head-to-head 2-way & 3-way LLM comparison
│       ├── dashboard.py / info.py # System statistics and dataset metadata
│       ├── docs.py                # Document section listing & search
│       ├── static.py              # Raw JSON dataset access
│       └── visualize.py           # D3/SVG RAPTOR tree visualization endpoint
├── streamlit/                     # Multi-page Streamlit web application
│   ├── app.py                     # Streamlit navigation shell & page loader
│   ├── style.css                  # Custom styling (badges, metrics, cards)
│   ├── utils.py                   # API client bindings
│   ├── raptor_tree_viewer.py      # D3/HTML interactive collapsible tree viewer
│   ├── raptor_icicle_viewer.py    # Plotly interactive Icicle hierarchy explorer
│   └── pages/
│       ├── dashboard.py           # Health metrics, statistics, embedded PDF viewer
│       ├── flat_rag.py            # Flat RAG chat sandbox, metrics & query flow
│       ├── raptor.py              # RAPTOR chat, Icicle/Tree explorer & metrics
│       ├── graph_rag.py           # GraphRAG chat, Neo4j schema & query flow
│       ├── compare.py             # Head-to-head 3-pipeline side-by-side comparison
│       └── results.py             # Comprehensive benchmark analytics & error breakdowns
├── dataset_prep/                  # Document parsing and structuring
│   ├── extract_pdfs.py            # PDF text extraction
│   ├── structure_documents.py     # Regex parsing for GDPR articles & policy sections
│   ├── prepare_dataset.py         # Ground truth dataset merger & validation
│   └── review_evidence.py         # Evidence inspection utilities
├── flatrag/                       # Flat RAG implementation
│   ├── build_flat_index.py        # Generates ChromaDB flat vector index
│   └── evaluate_flat_rag.py       # Flat RAG benchmark evaluator
├── raptor/                        # RAPTOR implementation
│   ├── build_raptor_index.py      # Recursive clustering, summarization & indexing
│   └── evaluate_raptor.py         # RAPTOR benchmark evaluator
├── scripts/                       # Graph & operational automation
│   ├── build_graph.py             # Ingests GDPR & policy chunks into Neo4j
│   ├── match_requirements.py      # Builds semantic [:MATCHES] edges in Neo4j
│   ├── retrieve_graph.py          # Cypher evidence retrieval script
│   ├── evaluate_graph.py          # GraphRAG benchmark evaluation script
│   ├── compare_pipelines.py       # Multi-pipeline statistical evaluator
│   ├── run_all.py                 # Full preprocessing and indexing pipeline
│   ├── reindex_all.sh             # Shell script to wipe & rebuild all vector DBs
│   └── verify_chunks.py           # Metadata and integrity verification
├── data/                          # Data store
│   ├── CELEX_32016R0679_EN_TXT.pdf# Official GDPR document
│   ├── google_privacy_policy_en.pdf# Target policy document
│   ├── structured/                # Structured JSON articles and sections
│   ├── processed/                 # Chunks, evaluation dataset, raptor_tree.json
│   ├── requirements/              # GDPR 14 requirements & gold labels
│   ├── vector_db/                 # Local ChromaDB persistent stores
│   ├── graph_retrieval/           # Retrieved graph evidence
│   ├── graph_evaluation/          # Graph predictions and metric logs
│   └── results/                   # Evaluation results & pipeline comparisons
├── requirements.txt               # Python package dependencies
├── cmds.md                        # Helpful Neo4j Cypher and script reference
├── ppt.md                         # Presentation slide deck outline & content
└── README.md                      # Project documentation
```

---

## 🚀 Setup & Execution Guide

### 1. Prerequisites & Environment Setup
Ensure you have Python 3.10+ installed and a running Neo4j instance (local or Neo4j Desktop/AuraDB).

```bash
# Clone the repository and navigate into it
cd major_latest

# Create and activate a virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install required dependencies
pip install -r requirements.txt
```

Create a `.env` file in the project root:
```env
GROQ_API_KEY=your_groq_api_key_here
NEO4J_URI=bolt://127.0.0.1:7687
NEO4J_USERNAME=neo4j
NEO4J_PASSWORD=your_neo4j_password
NEO4J_DATABASE=regguardgraph
```

### 2. Knowledge Indexing & Graph Construction

#### A. Build Vector Stores (Flat RAG & RAPTOR)
```bash
# Build Flat RAG ChromaDB collection (79 chunks)
python flatrag/build_flat_index.py

# Build RAPTOR tree & ChromaDB collection (91 nodes)
python raptor/build_raptor_index.py

# Verify chunk metadata and storage
python scripts/verify_chunks.py --pipeline flat
```

#### B. Build Neo4j Knowledge Graph (GraphRAG)
```bash
# Ingest GDPR articles, requirements, sections, and policy chunks into Neo4j
python scripts/build_graph.py

# Compute embeddings and create semantic [:MATCHES] edges between requirements & chunks
python scripts/match_requirements.py
```

### 3. Launching the Backend API
Start the FastAPI server via Uvicorn:
```bash
uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload
```
- Interactive Swagger API docs: `http://localhost:8000/docs`
- Redoc API docs: `http://localhost:8000/redoc`

### 4. Launching the Streamlit Web Application
In a separate terminal:
```bash
streamlit run streamlit/app.py
```
Access the application at `http://localhost:8501`.

---

## 🔌 API Endpoints Reference

### Core Q&A Endpoints
- `POST /flat/query` – Run Q&A using Flat RAG vector retrieval.
- `POST /raptor/query` – Run Q&A using RAPTOR hierarchical tree retrieval.
- `POST /graph/query` – Run Q&A using Neo4j Graph traversal.
- `POST /compare/query-all` – Run all three pipelines concurrently on the same query and perform a 3-way LLM-as-a-Judge evaluation with scoring and winner determination.

#### Sample Request (`POST /compare/query-all`):
```json
{
  "query": "What information does Google disclose about data retention periods?",
  "top_k": 5
}
```

#### Sample Response:
```json
{
  "flat": {
    "answer": "Google retains data for different periods depending on what it is...",
    "retrieved_chunks": [...],
    "model_used": "gpt-oss-120b",
    "pipeline": "flat"
  },
  "raptor": {
    "answer": "Google outlines retention policies based on purpose, legal obligations...",
    "retrieved_chunks": [...],
    "model_used": "gpt-oss-120b",
    "pipeline": "raptor"
  },
  "graph": {
    "answer": "Under Article 13(2)(a), retention periods must be specified...",
    "retrieved_chunks": [...],
    "model_used": "openai/gpt-oss-120b",
    "pipeline": "graph",
    "diagram_md": "graph TD\n..."
  },
  "judge": {
    "winner": "RAPTOR",
    "reasoning": "RAPTOR provides the most comprehensive explanation integrating section-level retention criteria with specific exceptions...",
    "flat_relevance": 5,
    "flat_evidence_support": 4,
    "flat_completeness": 3,
    "raptor_relevance": 5,
    "raptor_evidence_support": 5,
    "raptor_completeness": 5,
    "graph_relevance": 4,
    "graph_evidence_support": 5,
    "graph_completeness": 4
  }
}
```

### Utility & Metadata Endpoints
- `GET /health` – Service status check.
- `GET /info/stats` – Corpus statistics, chunk counts, and requirement totals.
- `GET /docs/sections` – List structured Google policy sections.
- `GET /visualize/tree` – Generate hierarchical SVG/HTML for the RAPTOR tree.

---

## 🖥️ Streamlit Frontend Walkthrough

1. **Dashboard (`dashboard.py`)**:
   - Backend health monitoring and dataset volume metrics.
   - Dual PDF viewer with page navigation for both the GDPR Regulation and Google Privacy Policy.
2. **Flat RAG Page (`flat_rag.py`)**:
   - Interactive Q&A chat interface with expandable citation previews.
   - Retrieval pipeline visualization (Mermaid flowchart) and standalone benchmark metrics.
3. **RAPTOR Page (`raptor.py`)**:
   - Multi-granularity chat query interface.
   - Dual interactive visualizers: **Plotly Icicle Chart** and **D3 Hierarchical Tree Explorer** to inspect Level 0 leaves, Level 1 clusters, and Level 2 root summaries.
4. **GraphRAG Page (`graph_rag.py`)**:
   - Graph-driven compliance Q&A chat with provenance links.
   - Dynamic Cypher query preview and interactive Neo4j schema graph.
5. **Compare Page (`compare.py`)**:
   - Side-by-side 3-column response grid (Flat vs. RAPTOR vs. GraphRAG).
   - Automated LLM Judge card scoring relevance, evidence support, completeness, and declaring an overall winner.
6. **Results Page (`results.py`)**:
   - Interactive metric cards (Accuracy, Macro F1, Macro Precision, Recall).
   - Side-by-side Seaborn confusion matrices.
   - Per-requirement breakdown table with expandable error analysis.

---

## 🔬 Benchmark Replication & Scripts

Run offline batch evaluation and reproduce all reported numbers:

```bash
# Evaluate Flat RAG over the 14 GDPR requirements
python flatrag/evaluate_flat_rag.py

# Evaluate RAPTOR over the 14 GDPR requirements
python raptor/evaluate_raptor.py

# Evaluate GraphRAG over the 14 GDPR requirements
python scripts/evaluate_graph.py

# Generate comparison metrics across all pipelines
python scripts/compare_pipelines.py
```
Output results are persisted under `data/results/` and `data/graph_evaluation/`.

---

## 📜 License & Acknowledgments

- **Model Engine**: Groq Cloud API (`openai/gpt-oss-120b`).
- **Embeddings**: `sentence-transformers/all-MiniLM-L6-v2`.
- **Vector DB**: ChromaDB.
- **Graph DB**: Neo4j Community / Desktop.
- **UI & Framework**: Streamlit & FastAPI.

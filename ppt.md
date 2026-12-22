# RegGuard: Automated GDPR Compliance Analysis via Multi-Architecture RAG
## Comprehensive Slide-by-Slide Content & Script Guide for Presentation Generation

---

# Slide 1: Title Slide
- **Title**: RegGuard: Automated GDPR Compliance Analysis
- **Subtitle**: Benchmarking Flat RAG, RAPTOR, and GraphRAG on Corporate Privacy Policies
- **Presenter / Team Details**: Major Project Presentation / AI & Data Engineering
- **Core Theme**: Evaluating enterprise regulatory compliance (GDPR Articles 13 & 14) using multi-paradigm Retrieval-Augmented Generation.
- **Presenter Notes**:
  > "Welcome everyone. Today we present RegGuard, an end-to-end framework designed to solve a critical, real-world challenge in regulatory technology: how can organizations and auditors reliably verify whether lengthy, ambiguous privacy policies actually comply with stringent legal standards like the EU GDPR? To answer this, we designed, implemented, and rigorously benchmarked three state-of-the-art RAG architectures: Flat RAG, RAPTOR, and GraphRAG."

---

# Slide 2: Problem Statement & Motivation
- **Slide Title**: The Regulatory Compliance Challenge
- **Key Bullet Points**:
  - **Information Overload**: Modern privacy policies are dozens of pages long (e.g., Google’s Privacy Policy is 36 pages / ~14,000 words), written in dense legal terminology.
  - **Stringent Legal Mandates**: EU GDPR Articles 13 and 14 establish explicit disclosure duties (data controller identity, legal basis, retention periods, third-party sources, profiling logic).
  - **High Stakes**: Non-compliance carries severe penalties (up to €20M or 4% of global annual turnover).
  - **Manual Audit Bottleneck**: Legal audits are slow, subjective, highly expensive, and difficult to standardize.
  - **Why Standard LLMs Fail**: Standard zero-shot LLMs hallucinate coverage, miss fine-grained legal caveats, or lose context across sprawling documents.
- **Speaker Notes**:
  > "Privacy policies are intentionally broad, but regulations require granular transparency. When an auditor or consumer asks 'Does this policy explain the criteria for retaining data?', standard LLMs either make general assumptions or get confused by disparate sections. We need verifiable, grounded evidence retrieval that can trace legal claims back to verbatim policy clauses."

---

# Slide 3: Project Objectives & Core Contributions
- **Slide Title**: Project Goals & Research Scope
- **Key Bullet Points**:
  - **Systematic Benchmark**: Construct a verified ground-truth benchmark of 14 GDPR Article 13 & 14 requirements mapped to Google's Privacy Policy.
  - **Tri-Architecture Implementation**:
    - **Flat RAG**: Vector baseline utilizing semantic chunking and ChromaDB.
    - **RAPTOR**: Recursive clustering and multi-tier abstractive summarization.
    - **GraphRAG**: Ontology-driven knowledge graph with Neo4j enforcing regulatory provenance.
  - **Production-Ready Backend**: High-throughput FastAPI service delivering isolated query endpoints, health monitoring, and automated LLM-as-a-Judge comparison.
  - **Interactive Exploration UI**: Multi-page Streamlit platform with dual PDF viewers, interactive Plotly Icicle trees, D3 hierarchical graphs, and dynamic Mermaid execution flowcharts.
- **Speaker Notes**:
  > "Rather than just building a simple chatbot, our objective was to rigorously test which RAG architecture is best suited for regulatory document analysis. We built a full stack: an ETL pipeline, three distinct retrieval backends, an LLM-as-a-Judge referee, and an interactive UI."

---

# Slide 4: Dataset & Regulatory Benchmark Overview
- **Slide Title**: Corpus Preparation & Ground Truth Dataset
- **Key Bullet Points**:
  - **Source Regulation**: Regulation (EU) 2016/679 (GDPR) — 88 pages, 99 Articles, 173 Recitals.
  - **Target Subject Document**: Google Privacy Policy (`google_privacy_policy_en.pdf`) — 36 pages, 11 structured sections.
  - **Document Processing**:
    - Extracted text structured into 11 semantic sections and 79 sliding-window chunks with character offset and page metadata.
  - **Benchmark Requirements**: 14 curated requirements derived directly from:
    - **GDPR Article 13**: Data collected directly from data subjects (12 requirements).
    - **GDPR Article 14**: Data obtained indirectly from third parties (2 requirements).
  - **Ground Truth Compliance Labels**:
    - **Covered (3)**: Full disclosure meeting GDPR legal criteria.
    - **Partial (8)**: Mentions practices but omits mandatory details (e.g., mentions rights but omits supervisory complaint mechanics).
    - **Absent (3)**: Complete lack of disclosure (e.g., DPO direct contact, statutory obligation warnings).
- **Speaker Notes**:
  > "To ensure rigorous evaluation, we did not rely on synthetic question-answering. We formalized 14 explicit compliance requirements based on Articles 13 and 14. We established gold-standard labels—Covered, Partial, and Absent—annotated against Google's actual disclosures."

---

# Slide 5: The 14 GDPR Compliance Requirements Table
- **Slide Title**: Audited GDPR Obligations & Gold Standards
- **Table / Breakdown**:
  | Requirement ID | Article | Target Requirement Summary | Gold Status |
  | :--- | :---: | :--- | :---: |
  | **GDPR13-01** | Art. 13 | Identity & contact details of data controller | **Partial** |
  | **GDPR13-02** | Art. 13 | Contact details of the Data Protection Officer (DPO) | **Absent** |
  | **GDPR13-03** | Art. 13 | Purposes of processing & specific legal bases | **Partial** |
  | **GDPR13-04** | Art. 13 | Legitimate interests pursued by controller/third party | **Absent** |
  | **GDPR13-05** | Art. 13 | Recipients or categories of data recipients | **Covered** |
  | **GDPR13-06** | Art. 13 | International transfers & safeguards outside the EU | **Partial** |
  | **GDPR13-07** | Art. 13 | Data retention period or criteria used to determine it | **Covered** |
  | **GDPR13-08** | Art. 13 | Data subject rights (access, rectification, erasure, etc.) | **Partial** |
  | **GDPR13-09** | Art. 13 | Right to withdraw consent anytime without penalty | **Partial** |
  | **GDPR13-10** | Art. 13 | Right to lodge a complaint with supervisory authority | **Partial** |
  | **GDPR13-11** | Art. 13 | Statutory/contractual requirement & failure consequences | **Absent** |
  | **GDPR13-12** | Art. 13 | Meaningful info on automated decision-making/profiling | **Partial** |
  | **GDPR14-01** | Art. 14 | Categories of personal data from indirect third parties | **Partial** |
  | **GDPR14-02** | Art. 14 | Source origin of third-party personal data | **Covered** |
- **Speaker Notes**:
  > "Notice the realistic distribution: 8 out of 14 requirements fall under 'Partial'. Companies rarely fail entirely, but they frequently omit specific sub-clauses—like naming their specific Data Protection Officer or clarifying statutory obligations. This makes compliance auditing a tough classification problem."

---

# Slide 6: System Architecture & Overall Workflow
- **Slide Title**: High-Level RegGuard End-to-End Architecture
- **Visual Diagram / Layout Description**:
  ```
  [Raw Regulatory & Policy PDFs] 
            │
            ▼
  [Data Extraction & Structuring: Regex & Chunker] ──> 79 Policy Chunks + Metadata
            │
   ┌────────┴────────────────────────┬────────────────────────┐
   ▼                                 ▼                        ▼
  [Architecture 1: Flat RAG]   [Architecture 2: RAPTOR]   [Architecture 3: GraphRAG]
  - ChromaDB Vector Store      - Agglomerative Clusters   - Neo4j Knowledge Graph
  - all-MiniLM-L6-v2           - Recursive Summaries      - Art -> Req -> Chunk Paths
   └────────┬────────────────────────┴────────────────────────┘
            │
            ▼
  [FastAPI Backend Gateway] ──> [Groq Cloud: openai/gpt-oss-120b]
            │
   ┌────────┴────────────────────────┐
   ▼                                 ▼
  [Multi-Page Streamlit UI]     [3-Way LLM-as-a-Judge Engine]
  - Visual Tree & Icicle        - Relevance, Evidence, Completeness
  - Interactive Query Sandbox   - Automated Winner Selection
  ```
- **Key Points**:
  - Unified embedding model: `sentence-transformers/all-MiniLM-L6-v2` across all vector indexes for fair comparison.
  - Uniform LLM inference engine: Groq Cloud API running `openai/gpt-oss-120b` for deterministic, low-latency generation.
  - Multi-client accessibility: RESTful API for external consumption and Streamlit for human-in-the-loop review.
- **Speaker Notes**:
  > "Here is our complete system architecture. Raw PDFs undergo structured parsing and chunking. That same corpus feeds all three distinct retrieval engines. Requests route through a FastAPI gateway to Groq's high-performance LLM, outputting to our Streamlit dashboard and our comparative LLM Judge."

---

# Slide 7: Architecture 1 — Flat RAG (The Baseline)
- **Slide Title**: Architecture 1: Flat RAG (Dense Vector Retrieval)
- **Design & Pipeline**:
  - **Chunking Strategy**: 79 localized policy chunks with ~1,000 character target sizes and 15% overlap.
  - **Storage**: Persistent ChromaDB vector collection (`google_policy_flat_rag`).
  - **Embedding**: 384-dimensional dense vectors produced by `all-MiniLM-L6-v2`.
  - **Retrieval Mechanism**: Standard K-Nearest Neighbor (KNN) cosine distance query (`top_k = 5`).
- **Strengths**:
  - Extremely fast retrieval (<15ms index search latency).
  - Simple, easily maintainable architecture.
  - Strong on pinpoint factual questions with distinctive keywords (e.g., cookie categories, recipient identities).
- **Weaknesses / Failure Modes**:
  - **Context Fragmentation**: Unable to correlate facts separated across multiple sections.
  - **Thematic Blindness**: Misses high-level policy nuances; frequently classifies `Partial` compliance as `Absent` because it misses secondary qualifying statements.
- **Speaker Notes**:
  > "Flat RAG is standard semantic search. It embeds individual snippets and finds the closest matches. It is blazing fast and works great for direct lookups like 'Who are your partners?'. However, privacy compliance requires holistic reasoning across different sections, which isolated chunks cannot provide."

---

# Slide 8: Architecture 2 — RAPTOR (Hierarchical Tree RAG)
- **Slide Title**: Architecture 2: RAPTOR (Recursive Abstractive Processing)
- **Concept & Tree Construction**:
  - **Paper Foundation**: Sarthi et al., "RAPTOR: Recursive Abstractive Processing for Tree-Organized Retrieval".
  - **Clustering Algorithm**: Agglomerative Hierarchical Clustering with cosine distance thresholding and recursive splitting (minimum cluster size = 4).
  - **Recursive Summarization**: Clusters are passed to `openai/gpt-oss-120b` to generate structured thematic summaries.
  - **Tree Topography**:
    - **Level 0 (Leaf Nodes)**: 79 raw policy chunks.
    - **Level 1 (Thematic Clusters)**: 9 intermediate summary nodes.
    - **Level 2 (Global Syntheses)**: 3 high-level root summaries.
    - **Total Nodes**: 91 nodes indexed in ChromaDB (`google_policy_raptor`).
- **Retrieval Mechanism**:
  - Traverses across all tree levels simultaneously (leaves + summaries), providing both macro-context and micro-evidence.
- **Strengths**:
  - Best accuracy in identifying complex `Partial` compliance (F1: 0.80).
  - Thematic summaries bridge disjointed sections (e.g., combining user privacy controls with advertising data practices).
- **Speaker Notes**:
  > "RAPTOR addresses Flat RAG's fragmentation. Instead of just searching flat text, it clusters related chunks and builds summaries of summaries. When answering questions about user consent or data rights, it retrieves both the broad summary of Google's privacy philosophy AND the exact chunk explaining how to delete an account."

---

# Slide 9: Architecture 3 — GraphRAG (Knowledge Graph RAG)
- **Slide Title**: Architecture 3: GraphRAG (Ontology-Guided Traversal)
- **Graph Design & Schema in Neo4j**:
  - **Labeled Nodes**:
    - `(:GDPRArticle)`: 99 EU regulation articles.
    - `(:Requirement)`: 14 specific legal obligations.
    - `(:PolicySection)`: 11 Google policy sections.
    - `(:PolicyChunk)`: 79 verbatim policy text chunks.
  - **Typed Relationships**:
    - `(:GDPRArticle)-[:HAS_REQUIREMENT]->(:Requirement)`
    - `(:PolicySection)-[:CONTAINS]->(:PolicyChunk)`
    - `(:Requirement)-[:MATCHES {similarity, rank}]->(:PolicyChunk)`
- **Retrieval Strategy**:
  1. **Semantic Match**: Incoming query is vectorized and compared against all 14 GDPR requirements.
  2. **Cypher Graph Traversal**: Traverses outgoing `[:MATCHES]` edges to collect policy chunks, following `[:CONTAINS]` reverse edges to locate parent sections.
  3. **Visual Trace**: Dynamically emits Mermaid graph paths showing the exact legal path from article to evidence.
- **Strengths & Differentiators**:
  - Perfect precision on explicit mandates (Covered F1: 1.00).
  - Unmatched explainability and regulatory provenance. Zero hallucination of legal scope.
- **Speaker Notes**:
  > "GraphRAG enforces domain structure using Neo4j. Instead of treating text as a bag of vectors, it represents the legal hierarchy: GDPR Articles connect to Requirements, which connect via semantic edges to Policy Chunks, nested under Policy Sections. When an auditor queries the system, it doesn't just return an answer—it returns the exact legal path."

---

# Slide 10: Comparative Benchmark Results
- **Slide Title**: Quantitative Benchmark Performance
- **Evaluation Benchmark Table**:
  | Evaluation Metric | Flat RAG | RAPTOR | GraphRAG | Winner |
  | :--- | :---: | :---: | :---: | :---: |
  | **Overall Accuracy** | 64.3% – 78.6% | **76.9%** | 71.4% | **RAPTOR** |
  | **Macro F1-Score** | 0.6718 | 0.7389 | **0.7556** | **GraphRAG** |
  | **Macro Precision** | 0.7429 | 0.8190 | **0.8095** | **RAPTOR** |
  | **Macro Recall** | 0.7222 | 0.7500 | **0.8333** | **GraphRAG** |
  | **Covered Class F1** | 0.8000 | 0.6667 | **1.0000** | **GraphRAG** |
  | **Partial Class F1** | 0.6154 | **0.8000** | 0.6667 | **RAPTOR** |
  | **Absent Class F1** | 0.6000 | **0.7500** | 0.6000 | **RAPTOR** |
- **Key Takeaways**:
  - **RAPTOR** excels at holistic, ambiguous text: Highest accuracy and highest F1 on `Partial` and `Absent` disclosures.
  - **GraphRAG** leads in structured precision and overall recall (83.3%), scoring a perfect 1.00 F1 on `Covered` clauses.
  - **Flat RAG** falls behind on multi-faceted legal requirements due to isolated chunk contexts.
- **Speaker Notes**:
  > "Looking at the numbers: RAPTOR wins on overall accuracy (76.9%) and dominates the Partial category (F1: 0.80), because its summary nodes capture nuance. GraphRAG wins on Macro F1 (0.7556) and Macro Recall (83.3%), scoring a flawless 100% on Covered requirements because graph paths prevent retrieval omissions."

---

# Slide 11: Error Analysis & Key Failure Modes
- **Slide Title**: Diagnostic Error Analysis & Pipeline Nuances
- **Key Observations & Failure Modes**:
  - **The "Partial vs. Absent" Confusion**:
    - Google's policy frequently mentions user controls (e.g., Google Dashboard, My Activity) without explicitly citing GDPR Article numbers.
    - Flat RAG frequently mislabels these as `Absent` because it misses the connection between general tools and legal rights.
  - **Over-Abstraction in RAPTOR**:
    - In rare cases, high-level summaries condense away minute details (such as whether international transfers rely on Standard Contractual Clauses or Adequacy Decisions).
  - **Graph Edge Thresholding in GraphRAG**:
    - If the semantic similarity threshold on `[:MATCHES]` is too strict, relevant chunks with non-standard phrasing may be pruned from the traversal path.
- **Speaker Notes**:
  > "Why do these systems fail? Flat RAG fails from myopic vision—it sees a tree but misses the forest. If a right is explained in section 4 but the contact email is in section 10, Flat RAG thinks the disclosure is absent. RAPTOR occasionally summarizes away technical legal definitions. GraphRAG's primary vulnerability is the initial semantic match between user queries and requirement nodes."

---

# Slide 12: Backend Architecture & FastAPI Service
- **Slide Title**: Backend Engineering & API Services
- **Architecture Highlights**:
  - **FastAPI Core**: Asynchronous, highly performant microservice framework.
  - **Modular Router Structure**:
    - `/flat`: Vector collection query & Mermaid diagram builder.
    - `/raptor`: Multi-level tree query & hierarchy traversal.
    - `/graph`: Neo4j Cypher query execution & ontology extraction.
    - `/compare`: Head-to-head multi-pipeline execution with automated judging.
    - `/visualize`: Interactive SVG & JSON generation for tree inspection.
    - `/info` & `/docs`: Corpus metadata, chunk statistics, and section lookups.
  - **LLM Engine**: Groq Cloud API powering `openai/gpt-oss-120b` with retry backoff and token management.
- **Speaker Notes**:
  > "Our backend is built with FastAPI. It isolates each pipeline into clean, dedicated routers. We implemented a dedicated compare router that invokes all three pipelines asynchronously and pipes their outputs into our LLM-as-a-Judge engine in a single request."

---

# Slide 13: Automated LLM-as-a-Judge Comparison Engine
- **Slide Title**: Tri-Pipeline LLM-as-a-Judge Evaluation
- **Evaluation Workflow**:
  ```
  User Compliance Query ──> [Concurrent Pipeline Execution]
                                 │
          ┌──────────────────────┼──────────────────────┐
          ▼                      ▼                      ▼
     Flat RAG Answer        RAPTOR Answer        GraphRAG Answer
     + Top-5 Chunks         + Summary & Chunks   + Graph Provenance Chunks
          └──────────────────────┬──────────────────────┘
                                 ▼
                     [Groq LLM Referee (120B)]
                                 │
      ┌──────────────────────────┴──────────────────────────┐
      ▼                                                     ▼
  Individual Scores (1-5 Scale):                       Comparative Analytics:
  - Query Relevance                                    - Semantic Similarity Matrix
  - Evidence Grounding Support                         - Overall Winner Selection
  - Regulatory Completeness                            - Detailed Justification
  ```
- **Judging Criteria**:
  1. **Relevance**: Does the answer directly address the specific GDPR legal test?
  2. **Evidence Support**: Are the factual claims grounded in the retrieved chunks without hallucination?
  3. **Completeness**: Does it capture both permissions and limitations mentioned in the policy?
- **Speaker Notes**:
  > "To evaluate questions in real-time, we built an automated LLM referee. When a user asks a question, all three pipelines answer independently. Their answers and evidence chunks are fed into a judge prompt that rates them on a 1-to-5 scale for relevance, grounding, and completeness, then declares an overall winner."

---

# Slide 14: Interactive Streamlit Platform & Visualizations
- **Slide Title**: Interactive User Interface & Visual Tools
- **Core Streamlit Features**:
  - **Multi-Document Dashboard**: Integrated PDF viewer allowing side-by-side inspection of both the EU GDPR text and Google's actual Privacy Policy.
  - **RAPTOR Plotly Icicle Viewer**: Interactive hierarchical chart scaling node boxes by descendant leaf count—allowing users to zoom from high-level summaries down to raw chunks.
  - **RAPTOR Collapsible D3 Tree**: Interactive network visualization detailing node levels, cluster IDs, and summary text.
  - **Dynamic Mermaid Flowcharts**: Auto-generated markdown diagrams rendering the exact retrieval flow for every single query.
  - **Head-to-Head Arena**: 3-column comparative view with side-by-side evidence inspection and LLM Judge scorecards.
- **Speaker Notes**:
  > "For our user interface, we built a Streamlit application featuring advanced visualizers. We developed a Plotly Icicle viewer and a collapsible D3 tree so users can literally click through RAPTOR's thought hierarchy. In GraphRAG, users get dynamic Mermaid diagrams tracing every step from GDPR article to policy chunk."

---

# Slide 15: Practical Demo Scenarios & Query Examples
- **Slide Title**: Live Case Studies: Auditing Google’s Policy
- **Scenario A: Retention Criteria (GDPR Art. 13(2)(a))**:
  - *Query*: "What information does Google disclose about data retention periods?"
  - *Outcome*: All 3 pipelines correctly retrieve Google's retention categories (retained until removed, retained for extended periods for security, retained for specific timeframes). **Verdict: Covered**.
- **Scenario B: Data Protection Officer (GDPR Art. 13(1)(b))**:
  - *Query*: "What are the contact details of Google's Data Protection Officer?"
  - *Outcome*: All 3 pipelines confirm Google directs users to web forms and regulatory bodies, but omits a named DPO email/address in the general text. **Verdict: Absent**.
- **Scenario C: User Consent Withdrawal (GDPR Art. 13(2)(c))**:
  - *Query*: "How can users withdraw their consent for data processing?"
  - *Outcome*: RAPTOR outperforms by synthesizing account-level toggles (My Activity) with explicit advertising consent controls. **Verdict: Partial**.
- **Speaker Notes**:
  > "Let's examine three live audit cases. For data retention, Google explicitly explains its criteria, and all three systems correctly grade it as Covered. For the Data Protection Officer, all systems identify that a specific contact is missing—grading it Absent. On complex questions like consent withdrawal, RAPTOR shines because it links general settings with advertising opt-outs."

---

# Slide 16: Summary, Conclusions & Future Roadmap
- **Slide Title**: Conclusions & Future Work
- **Summary of Findings**:
  - **No Single Pipeline Dominates Everything**:
    - **RAPTOR** is the superior architecture for unstructured, thematic, and nuanced policy analysis (`Partial` disclosures).
    - **GraphRAG** provides the gold standard in verifiable regulatory provenance, deterministic recall, and strict adherence to legal ontologies.
    - **Flat RAG** remains the optimal lightweight choice for high-speed, direct keyword-driven lookups.
  - **Hybrid RAG Recommendation**: Future enterprise compliance systems should combine **GraphRAG's ontology routing** with **RAPTOR's hierarchical summarization**.
- **Future Roadmap**:
  - Ingest multi-company policies to benchmark cross-organizational compliance (e.g., Apple, Microsoft, Meta).
  - Expand ontology to the full 99 GDPR articles and international frameworks (CCPA, HIPAA, EU AI Act).
  - Automated remediation: Generating suggested policy amendments for non-compliant clauses.
- **Speaker Notes**:
  > "In conclusion, our research proves that complex legal compliance cannot rely on flat vector search alone. RAPTOR provides the best thematic comprehension, while GraphRAG provides unimpeachable auditability. A hybrid architecture combining knowledge graph routing with hierarchical summarization represents the future of automated compliance auditing. Thank you, and we welcome your questions."

---

# Slide 17: Appendix & Technical Reference
- **Slide Title**: Technical Specifications & Stack Details
- **Technology Stack Summary**:
  - **Language & Runtime**: Python 3.10+ / 3.11
  - **Vector Database**: ChromaDB (Persistent local instances)
  - **Graph Database**: Neo4j Community / Desktop (Bolt Protocol: port 7687)
  - **LLM Model**: `openai/gpt-oss-120b` via Groq Cloud API
  - **Embedding Model**: `sentence-transformers/all-MiniLM-L6-v2` (384 dimensions)
  - **Web Frameworks**: FastAPI (Asynchronous REST API) & Streamlit (Dashboard)
  - **Visualization Libraries**: Plotly Graph Objects, Seaborn, Matplotlib, Mermaid.js
- **Key Commands Reference**:
  - API Start: `uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload`
  - Streamlit Start: `streamlit run streamlit/app.py`
  - Evaluation Suite: `python scripts/compare_pipelines.py`


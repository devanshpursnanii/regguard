graphrag
python3 scripts/retrieve_graph.py
python3 scripts/evaluate_graph.py

Query 1 — Complete semantic evidence paths

MATCH p =
    (a:GDPRArticle)-[:HAS_REQUIREMENT]->(r:Requirement)
    -[:MATCHES]->(c:PolicyChunk)
    <-[:CONTAINS]-(s:PolicySection)
RETURN p
LIMIT 80;


This should show:

GDPRArticle → Requirement → PolicyChunk ← PolicySection

You can click individual nodes in Neo4j Browser to inspect their properties.

Query 2 — Inspect requirement and chunk properties

MATCH (r:Requirement)-[m:MATCHES]->(c:PolicyChunk)
RETURN
    r,
    m,
    c
ORDER BY m.similarity DESC
LIMIT 30;


This exposes the semantic matching relationships, including similarity and rank.

Query 3 — Inspect the complete graph structure

MATCH (n)
OPTIONAL MATCH (n)-[rel]->(m)
RETURN n, rel, m
LIMIT 150;


Use this to explore the complete graph, including structural relationships.



-----

streamlit run streamlit/app.py
uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload
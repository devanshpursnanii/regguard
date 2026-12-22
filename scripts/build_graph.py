"""
Build the structural RegGuard knowledge graph in Neo4j.

Expected project layout:
major_latest/
├── .env
├── data/
│   ├── structured/gdpr_articles.json
│   ├── structured/google_policy_sections.json
│   ├── processed/policy_chunks.json
│   └── requirements/gdpr_requirements.json
└── scripts/build_graph.py

Run from the project root:
    python scripts/build_graph.py

Required environment variables:
    NEO4J_URI=bolt://localhost:7687
    NEO4J_USERNAME=neo4j
    NEO4J_PASSWORD=your_password
    NEO4J_DATABASE=neo4j
"""

import json
import os
import sys
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from neo4j import GraphDatabase
load_dotenv(override=True)

uri = os.getenv("NEO4J_URI", "bolt://127.0.0.1:7687")
username = os.getenv("NEO4J_USERNAME", "neo4j")
password = os.getenv("NEO4J_PASSWORD")
database = os.getenv("NEO4J_DATABASE", "regguardgraph").strip()

if not password:
    raise ValueError("NEO4J_PASSWORD is missing from .env")


ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"

FILES = {
    "articles": DATA_DIR / "structured" / "gdpr_articles.json",
    "sections": DATA_DIR / "structured" / "google_policy_sections.json",
    "chunks": DATA_DIR / "processed" / "policy_chunks.json",
    "requirements": DATA_DIR / "requirements" / "gdpr_requirements.json",
}

POLICY_ID = "google_privacy_policy"
POLICY_NAME = "Google Privacy Policy"


def load_json(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        raise FileNotFoundError(f"Required data file not found: {path}")

    with path.open("r", encoding="utf-8") as file:
        data = json.load(file)

    if not isinstance(data, list):
        raise ValueError(f"Expected a JSON array in {path}")

    return data


def validate_data(
    articles: list[dict[str, Any]],
    sections: list[dict[str, Any]],
    chunks: list[dict[str, Any]],
    requirements: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Assign section IDs consistently and validate all structural references."""

    section_ids = {
        section.get("section_title"): f"section_{index:03d}"
        for index, section in enumerate(sections)
    }

    if None in section_ids:
        raise ValueError("A policy section is missing section_title.")

    normalized_sections = []
    for section in sections:
        normalized_sections.append({
            "section_id": section_ids[section["section_title"]],
            "section_title": section["section_title"],
            "text": section.get("text", ""),
            "document_id": POLICY_ID,
        })

    known_section_ids = {section["section_id"] for section in normalized_sections}
    known_article_numbers = {int(article["article_number"]) for article in articles}

    for chunk in chunks:
        section_id = chunk.get("section_id")
        if section_id not in known_section_ids:
            raise ValueError(
                f"Chunk {chunk.get('chunk_id')} references unknown section_id "
                f"{section_id!r}. Check section ordering/IDs in the source JSON."
            )

    for requirement in requirements:
        article_number = int(requirement["article"])
        if article_number not in known_article_numbers:
            raise ValueError(
                f"Requirement {requirement.get('requirement_id')} references "
                f"missing GDPR Article {article_number}."
            )

    required_chunk_fields = ("chunk_id", "text", "section_id")
    for chunk in chunks:
        missing = [field for field in required_chunk_fields if not chunk.get(field)]
        if missing:
            raise ValueError(
                f"Chunk {chunk.get('chunk_id', '<unknown>')} is missing: {missing}"
            )

    return normalized_sections

def create_constraints(session) -> None:
    statements = [
        "CREATE CONSTRAINT gdpr_article_number IF NOT EXISTS "
        "FOR (n:GDPRArticle) REQUIRE n.article_number IS UNIQUE",
        "CREATE CONSTRAINT requirement_id IF NOT EXISTS "
        "FOR (n:Requirement) REQUIRE n.requirement_id IS UNIQUE",
        "CREATE CONSTRAINT policy_id IF NOT EXISTS "
        "FOR (n:Policy) REQUIRE n.policy_id IS UNIQUE",
        "CREATE CONSTRAINT policy_section_id IF NOT EXISTS "
        "FOR (n:PolicySection) REQUIRE n.section_id IS UNIQUE",
        "CREATE CONSTRAINT policy_chunk_id IF NOT EXISTS "
        "FOR (n:PolicyChunk) REQUIRE n.chunk_id IS UNIQUE",
    ]
    for statement in statements:
        session.run(statement).consume()


def insert_articles(session, articles) -> None:
    query = """
    UNWIND $rows AS row
    MERGE (a:GDPRArticle {article_number: toInteger(row.article_number)})
    SET a.title = row.title,
        a.text = row.text,
        a.source = 'GDPR'
    """
    session.run(query, rows=articles).consume()

def insert_requirements(session, requirements) -> None:
    query = """
    UNWIND $rows AS row
    MATCH (a:GDPRArticle {article_number: toInteger(row.article)})
    MERGE (r:Requirement {requirement_id: row.requirement_id})
    SET r.article_number = toInteger(row.article),
        r.requirement = row.requirement,
        r.requirement_category = row.requirement_category,
        r.evaluation_scope = row.evaluation_scope,
        r.gold_label = row.gold_label
    MERGE (a)-[:HAS_REQUIREMENT]->(r)
    """
    session.run(query, rows=requirements).consume()


def insert_policy(session) -> None:
    query = """
    MERGE (p:Policy {policy_id: $policy_id})
    SET p.name = $name,
        p.document_type = 'Privacy Policy',
        p.company = 'Google'
    """
    session.run(query, policy_id=POLICY_ID, name=POLICY_NAME).consume()


def insert_sections(session, sections) -> None:
    query = """
    UNWIND $rows AS row
    MATCH (p:Policy {policy_id: row.document_id})
    MERGE (s:PolicySection {section_id: row.section_id})
    SET s.section_title = row.section_title,
        s.text = row.text
    MERGE (p)-[:HAS_SECTION]->(s)
    """
    session.run(query, rows=sections).consume()

def insert_chunks(session, chunks) -> None:
    query = """
    UNWIND $rows AS row
    MATCH (s:PolicySection {section_id: row.section_id})
    MERGE (c:PolicyChunk {chunk_id: row.chunk_id})
    SET c.document_id = row.document_id,
        c.section_id = row.section_id,
        c.section_title = row.section_title,
        c.chunk_index = row.chunk_index,
        c.page_number = row.page_number,
        c.start_char = row.start_char,
        c.end_char = row.end_char,
        c.text = row.text
    MERGE (s)-[:CONTAINS]->(c)
    """
    session.run(query, rows=chunks).consume()


def print_graph_summary(session) -> None:
    query = """
    CALL {
        MATCH (n:GDPRArticle) RETURN 'GDPRArticle' AS label, count(n) AS count
        UNION ALL
        MATCH (n:Requirement) RETURN 'Requirement' AS label, count(n) AS count
        UNION ALL
        MATCH (n:Policy) RETURN 'Policy' AS label, count(n) AS count
        UNION ALL
        MATCH (n:PolicySection) RETURN 'PolicySection' AS label, count(n) AS count
        UNION ALL
        MATCH (n:PolicyChunk) RETURN 'PolicyChunk' AS label, count(n) AS count
    }
    RETURN label, count ORDER BY label
    """
    print("\nNode counts:")
    for record in session.run(query):
        print(f"  {record['label']:<16} {record['count']}")

    relationship_query = """
    MATCH ()-[r]->()
    RETURN type(r) AS relationship, count(r) AS count
    ORDER BY relationship
    """
    print("\nRelationship counts:")
    for record in session.run(relationship_query):
        print(f"  {record['relationship']:<20} {record['count']}")

def main() -> int:
    load_dotenv(ROOT / ".env")

    uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    username = os.getenv("NEO4J_USERNAME", "neo4j")
    password = os.getenv("NEO4J_PASSWORD")
    database = os.getenv("NEO4J_DATABASE", "regguardgraph")

    if not password:
        print("ERROR: NEO4J_PASSWORD is not set in the project .env file.")
        return 1

    try:
        articles = load_json(FILES["articles"])
        sections_raw = load_json(FILES["sections"])
        chunks = load_json(FILES["chunks"])
        requirements = load_json(FILES["requirements"])

        sections = validate_data(
            articles, sections_raw, chunks, requirements
        )

        print("Loaded and validated:")
        print(f"  GDPR articles:      {len(articles)}")
        print(f"  Requirements:       {len(requirements)}")
        print(f"  Policy sections:    {len(sections)}")
        print(f"  Policy chunks:      {len(chunks)}")

        driver = GraphDatabase.driver(uri, auth=(username, password))
        driver.verify_connectivity(database=database)

        print("ROOT:", ROOT)
        print(".env exists:", (ROOT / ".env").exists())
        print("NEO4J_DATABASE:", repr(os.getenv("NEO4J_DATABASE")))
        print("DATABASE USED:", repr(database))

        with driver.session(database=database) as session:
            create_constraints(session)
            insert_articles(session, articles)
            insert_requirements(session, requirements)
            insert_policy(session)
            insert_sections(session, sections)
            insert_chunks(session, chunks)
            print_graph_summary(session)

        driver.close()
        print("\nSUCCESS: Structural RegGuard graph built in Neo4j.")
        return 0

    except Exception as exc:
        print(f"\nERROR: {type(exc).__name__}: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())

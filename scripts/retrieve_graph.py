"""
Retrieve requirement-linked policy evidence through the RegGuard Neo4j graph.

Run from the project root:
    python scripts/retrieve_graph.py
    python scripts/retrieve_graph.py GDPR13-06

Without an ID, retrieves evidence for every requirement.
"""

import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from neo4j import GraphDatabase


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT / "data" / "graph_retrieval"
OUTPUT_FILE = OUTPUT_DIR / "retrieved_evidence.json"


def get_config():
    load_dotenv(ROOT / ".env", override=True)

    uri = os.getenv("NEO4J_URI", "bolt://127.0.0.1:7687").strip()
    username = os.getenv("NEO4J_USERNAME", "neo4j").strip()
    password = os.getenv("NEO4J_PASSWORD")
    database = os.getenv("NEO4J_DATABASE", "regguardgraph").strip()

    if not password:
        raise ValueError("NEO4J_PASSWORD is missing from the project .env file.")

    return uri, username, password, database


def retrieve_one(session, requirement_id):
    query = """
    MATCH (r:Requirement {requirement_id: $requirement_id})
    OPTIONAL MATCH (r)-[m:MATCHES]->(c:PolicyChunk)
    OPTIONAL MATCH (s:PolicySection)-[:CONTAINS]->(c)
    RETURN
        r.requirement_id AS requirement_id,
        r.requirement AS requirement,
        r.article_number AS article_number,
        c.chunk_id AS chunk_id,
        c.text AS chunk_text,
        c.page_number AS page_number,
        c.chunk_index AS chunk_index,
        s.section_id AS section_id,
        s.section_title AS section_title,
        m.similarity AS similarity,
        m.rank AS rank
    ORDER BY rank ASC
    """

    records = list(session.run(query, requirement_id=requirement_id))
    if not records or records[0]["requirement_id"] is None:
        raise ValueError(f"Requirement not found: {requirement_id}")

    first = records[0]
    evidence = []

    for record in records:
        if record["chunk_id"] is None:
            continue

        evidence.append(
            {
                "rank": record["rank"],
                "chunk_id": record["chunk_id"],
                "similarity": round(float(record["similarity"]), 4),
                "section_id": record["section_id"],
                "section_title": record["section_title"],
                "page_number": record["page_number"],
                "chunk_index": record["chunk_index"],
                "text": record["chunk_text"],
            }
        )

    return {
        "requirement_id": first["requirement_id"],
        "article_number": first["article_number"],
        "requirement": first["requirement"],
        "evidence_count": len(evidence),
        "evidence": evidence,
    }


def get_all_requirement_ids(session):
    result = session.run(
        """
        MATCH (r:Requirement)
        RETURN r.requirement_id AS requirement_id
        ORDER BY requirement_id
        """
    )
    return [record["requirement_id"] for record in result]


def main():
    driver = None
    try:
        uri, username, password, database = get_config()
        driver = GraphDatabase.driver(uri, auth=(username, password))
        driver.verify_connectivity(database=database)

        with driver.session(database=database) as session:
            requested_id = sys.argv[1].strip() if len(sys.argv) > 1 else None
            requirement_ids = (
                [requested_id]
                if requested_id
                else get_all_requirement_ids(session)
            )

            results = [
                retrieve_one(session, requirement_id)
                for requirement_id in requirement_ids
            ]

        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        payload = {
            "database": database,
            "retrieval_method": "Neo4j MATCHES relationship traversal",
            "requirements_retrieved": len(results),
            "results": results,
        }

        OUTPUT_FILE.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

        print(f"Requirements retrieved: {len(results)}")
        print(f"Evidence chunks retrieved: {sum(x['evidence_count'] for x in results)}")
        print(f"Saved to: {OUTPUT_FILE.relative_to(ROOT)}")

        for item in results:
            print(f"\n{item['requirement_id']} | Article {item['article_number']}")
            print(f"Requirement: {item['requirement']}")
            for evidence in item["evidence"]:
                print(
                    f"  #{evidence['rank']} {evidence['chunk_id']} | "
                    f"score={evidence['similarity']:.4f} | "
                    f"{evidence['section_title']} | page={evidence['page_number']}"
                )

        if any(item["evidence_count"] == 0 for item in results):
            print("\nWARNING: At least one requirement has no linked evidence.")

        print("\nSUCCESS: Graph evidence retrieval completed.")
        return 0

    except Exception as exc:
        print(f"\nERROR: {type(exc).__name__}: {exc}")
        return 1

    finally:
        if driver is not None:
            driver.close()


if __name__ == "__main__":
    sys.exit(main())

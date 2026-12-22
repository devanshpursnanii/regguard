import os
import json
import time
from typing import Any, Dict, List
import httpx
from dotenv import load_dotenv

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
if not GROQ_API_KEY:
    raise EnvironmentError("GROQ_API_KEY not set in environment.")

# Model name to use for all pipelines
MODEL_NAME = "openai/gpt-oss-120b"

API_URL = "https://api.groq.com/openai/v1/chat/completions"
HEADERS = {
    "Authorization": f"Bearer {GROQ_API_KEY}",
    "Content-Type": "application/json",
}

def _call_groq(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Low‑level call to the Groq API with simple exponential‑backoff retry.
    Handles 429 (rate‑limit) and transient network errors.
    """
    max_retries = 3
    backoff = 1  # seconds
    for attempt in range(1, max_retries + 1):
        try:
            response = httpx.post(API_URL, headers=HEADERS, json=payload, timeout=30.0)
            if response.status_code == 200:
                return response.json()
            if response.status_code == 429:
                # Rate limit – wait and retry
                wait = int(response.headers.get("Retry-After", backoff))
                time.sleep(wait)
                backoff *= 2
                continue
            # For other HTTP errors, raise an exception
            response.raise_for_status()
        except (httpx.RequestError, httpx.HTTPStatusError) as exc:
            if attempt == max_retries:
                raise RuntimeError(f"Groq API request failed after {max_retries} attempts: {exc}") from exc
            time.sleep(backoff)
            backoff *= 2
    # Should never reach here
    raise RuntimeError("Failed to get a successful response from Groq API.")


def judge_answers(
    query: str,
    flat_answer: str,
    raptor_answer: str,
    flat_chunks: List[Dict[str, Any]],
    raptor_chunks: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Compare Flat RAG and RAPTOR answers using the Groq LLM."""

    def format_evidence(chunks: List[Dict[str, Any]]) -> str:
        parts = []

        for index, chunk in enumerate(chunks, start=1):
            title = chunk.get(
                "section_title",
                "Untitled section",
            )

            snippet = chunk.get("snippet", "")

            parts.append(
                f"[Chunk {index}] {title}\n{snippet}"
            )

        return "\n\n".join(parts)

    flat_evidence = format_evidence(flat_chunks)
    raptor_evidence = format_evidence(raptor_chunks)

    system_prompt = """
You are an impartial evaluator comparing two RAG systems
for GDPR compliance question answering.

Evaluate the answers using ONLY the question, answers,
and retrieved evidence provided.

Do not assume that a longer answer is better.
Do not reward unsupported claims.
Do not prefer a pipeline based on its name or architecture.

Evaluate:

1. answer_similarity:
   Assess how similar the answers are in meaning.
   Use one of:
   Very similar, Similar, Partially similar, Different.

2. flat_relevance:
   Rate Flat RAG relevance from 1 to 5.

3. raptor_relevance:
   Rate RAPTOR relevance from 1 to 5.

4. flat_evidence_support:
   Rate Flat RAG evidence support from 1 to 5.

5. raptor_evidence_support:
   Rate RAPTOR evidence support from 1 to 5.

6. flat_completeness:
   Rate Flat RAG completeness from 1 to 5.

7. raptor_completeness:
   Rate RAPTOR completeness from 1 to 5.

Rating guide:
1 = Very poor
2 = Poor
3 = Adequate
4 = Good
5 = Excellent

8. winner:
   Must be exactly one of:
   Flat RAG, RAPTOR, Tie.

Choose a winner based on relevance, evidence support,
and completeness.

Choose Tie when neither answer is meaningfully better.

9. reasoning:
   Briefly explain the verdict using specific differences
   between the answers and their supporting evidence.

Return ONLY valid JSON.
Do not include markdown fences or additional text.

Required JSON structure:

{
  "answer_similarity": "Similar",
  "flat_relevance": 4,
  "raptor_relevance": 4,
  "flat_evidence_support": 4,
  "raptor_evidence_support": 4,
  "flat_completeness": 4,
  "raptor_completeness": 4,
  "winner": "Tie",
  "reasoning": "Both answers..."
}
"""

    user_prompt = f"""
QUESTION:
{query}

FLAT RAG ANSWER:
{flat_answer}

FLAT RAG RETRIEVED EVIDENCE:
{flat_evidence}

RAPTOR ANSWER:
{raptor_answer}

RAPTOR RETRIEVED EVIDENCE:
{raptor_evidence}

Compare the answers and return the required JSON verdict.
"""

    payload = {
        "model": MODEL_NAME,
        "messages": [
            {
                "role": "system",
                "content": system_prompt,
            },
            {
                "role": "user",
                "content": user_prompt,
            },
        ],
        "temperature": 0.0,
        "max_tokens": 700,
    }

    response_json = _call_groq(payload)

    content = (
        response_json
        .get("choices", [{}])[0]
        .get("message", {})
        .get("content", "")
        .strip()
    )

    try:
        result = json.loads(content)

    except json.JSONDecodeError as exc:
        raise RuntimeError(
            f"LLM judge returned invalid JSON: {content}"
        ) from exc

    required_fields = [
        "answer_similarity",
        "flat_relevance",
        "raptor_relevance",
        "flat_evidence_support",
        "raptor_evidence_support",
        "flat_completeness",
        "raptor_completeness",
        "winner",
        "reasoning",
    ]

    for field in required_fields:
        if field not in result:
            raise RuntimeError(
                f"LLM judge missing required field: {field}"
            )

    if result["winner"] not in [
        "Flat RAG",
        "RAPTOR",
        "Tie",
    ]:
        raise RuntimeError(
            "LLM judge returned an invalid winner."
        )

    return result


def judge_three_answers(
    query: str,
    flat_answer: str,
    raptor_answer: str,
    graph_answer: str,
    flat_chunks: List[Dict[str, Any]],
    raptor_chunks: List[Dict[str, Any]],
    graph_chunks: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Compare Flat RAG, RAPTOR, and GraphRAG using Groq."""

    def format_evidence(chunks):
        parts = []

        for index, chunk in enumerate(chunks, start=1):
            title = chunk.get("section_title", "Untitled section")
            snippet = chunk.get("snippet") or chunk.get("text", "")
            parts.append(f"[Chunk {index}] {title}\n{snippet}")

        return "\n\n".join(parts)

    system_prompt = """
You are an impartial evaluator comparing three RAG systems
for GDPR compliance question answering.

Evaluate using ONLY the question, answers, and retrieved evidence.

Do not prefer a system based on its architecture or name.
Do not reward unsupported claims or longer answers.

Evaluate each pipeline on:

1. Relevance: How directly does the answer address the question?
2. Evidence support: How strongly does the retrieved evidence
   support the answer?
3. Completeness: How completely does the answer address the question?

Use integer scores from 1 to 5.

Rating guide:
1 = Very poor
2 = Poor
3 = Adequate
4 = Good
5 = Excellent

Compare answer similarity pairwise:
- flat_vs_raptor
- flat_vs_graph
- raptor_vs_graph

Each similarity must be one of:
Very similar, Similar, Partially similar, Different.

Choose the overall winner based on relevance, evidence support,
and completeness. Choose Tie if no system is meaningfully better.

Winner must be exactly one of:
Flat RAG, RAPTOR, GraphRAG, Tie.

Return ONLY valid JSON.

Required structure:
{
  "flat_relevance": 4,
  "raptor_relevance": 4,
  "graph_relevance": 4,
  "flat_evidence_support": 4,
  "raptor_evidence_support": 4,
  "graph_evidence_support": 4,
  "flat_completeness": 4,
  "raptor_completeness": 4,
  "graph_completeness": 4,
  "answer_similarity": {
    "flat_vs_raptor": "Similar",
    "flat_vs_graph": "Similar",
    "raptor_vs_graph": "Similar"
  },
  "winner": "Tie",
  "reasoning": "Comparative explanation."
}
"""

    user_prompt = f"""
QUESTION:
{query}

FLAT RAG ANSWER:
{flat_answer}

FLAT RAG EVIDENCE:
{format_evidence(flat_chunks)}

RAPTOR ANSWER:
{raptor_answer}

RAPTOR EVIDENCE:
{format_evidence(raptor_chunks)}

GRAPHRAG ANSWER:
{graph_answer}

GRAPHRAG EVIDENCE:
{format_evidence(graph_chunks)}

Compare all three systems and return the required JSON.
"""

    payload = {
        "model": MODEL_NAME,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.0,
        "max_tokens": 1000,
    }

    response_json = _call_groq(payload)

    content = (
        response_json.get("choices", [{}])[0]
        .get("message", {})
        .get("content", "")
        .strip()
    )

    try:
        result = json.loads(content)
    except json.JSONDecodeError as exc:
        raise RuntimeError(
            f"Three-way LLM judge returned invalid JSON: {content}"
        ) from exc

    score_fields = [
        "flat_relevance",
        "raptor_relevance",
        "graph_relevance",
        "flat_evidence_support",
        "raptor_evidence_support",
        "graph_evidence_support",
        "flat_completeness",
        "raptor_completeness",
        "graph_completeness",
    ]

    for field in score_fields:
        value = result.get(field)
        if not isinstance(value, int) or isinstance(value, bool) or not 1 <= value <= 5:
            raise RuntimeError(
                f"Three-way judge returned invalid score for {field}: {value}"
            )

    if result.get("winner") not in [
        "Flat RAG", "RAPTOR", "GraphRAG", "Tie"
    ]:
        raise RuntimeError("Three-way judge returned an invalid winner.")

    similarities = result.get("answer_similarity", {})
    similarity_fields = [
        "flat_vs_raptor",
        "flat_vs_graph",
        "raptor_vs_graph",
    ]
    allowed_similarities = [
        "Very similar", "Similar", "Partially similar", "Different"
    ]

    for field in similarity_fields:
        if similarities.get(field) not in allowed_similarities:
            raise RuntimeError(
                f"Three-way judge returned invalid similarity: {field}"
            )

    if not isinstance(result.get("reasoning"), str):
        raise RuntimeError("Three-way judge did not return reasoning.")

    return result



def generate_answer(query: str, context_chunks: List[Dict[str, Any]]) -> str:
    """Generate an answer using the Groq LLM.
    Args:
        query: The user question.
        context_chunks: List of chunk dicts with at least a ``text`` field.
    Returns:
        The LLM‑generated answer string.
    """
    # Build a concise context string – limit to ~2000 tokens overall
    # We'll include the first 300 characters of each chunk to keep it short.
    context_parts = []
    for i, chunk in enumerate(context_chunks, start=1):
        snippet = chunk.get("text", "").strip()
        snippet = snippet[:300] + ("..." if len(snippet) > 300 else "")
        section = chunk.get("section_title", f"Section {i}")
        context_parts.append(f"[Chunk {i}] {section}: {snippet}")
    context_str = "\n".join(context_parts)

    system_prompt = (
        "You are an AI assistant specialized in GDPR compliance. "
        "Answer the user question ONLY using the provided context. "
        "If the answer cannot be derived from the context, respond with "
        "'I don't have enough information to answer that question.'"
    )
    user_prompt = f"Context:\n{context_str}\n\nQuestion: {query}"

    payload = {
        "model": MODEL_NAME,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.0,
        "max_tokens": 1024,
    }
    response_json = _call_groq(payload)
    # Extract the assistant's reply
    answer = response_json.get("choices", [{}])[0].get("message", {}).get("content", "")
    return answer.strip()


def judge_three_answers(
    query: str,
    flat_answer: str,
    raptor_answer: str,
    graph_answer: str,
    flat_chunks: List[Dict[str, Any]],
    raptor_chunks: List[Dict[str, Any]],
    graph_chunks: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Compare all three RAG pipelines using the Groq LLM."""

    def format_evidence(chunks):
        parts = []
        for index, chunk in enumerate(chunks, start=1):
            title = chunk.get("section_title", "Untitled section")
            snippet = chunk.get("snippet", "")
            parts.append(f"[Chunk {index}] {title}\n{snippet}")
        return "\n\n".join(parts)

    system_prompt = """
You are an impartial evaluator comparing three RAG systems
for GDPR compliance question answering.

Evaluate using ONLY the question, answers, and retrieved evidence.

Do not prefer a pipeline based on its name or architecture.
Do not reward longer answers or unsupported claims.

Rate each pipeline on:
- relevance: how directly it answers the question
- evidence_support: how well claims are supported by retrieved evidence
- completeness: how thoroughly it answers the question

Use integer scores from 1 to 5:
1 = Very poor, 2 = Poor, 3 = Adequate, 4 = Good, 5 = Excellent.

Also evaluate answer similarity:
- flat_raptor_similarity
- flat_graph_similarity
- raptor_graph_similarity

Each similarity must be one of:
Very similar, Similar, Partially similar, Different.

Choose winner as exactly one of:
Flat RAG, RAPTOR, GraphRAG, Tie.

Base the winner on relevance, evidence support and completeness.
Choose Tie if no pipeline is meaningfully better.

Return ONLY valid JSON.

Required structure:
{
  "flat_relevance": 4,
  "flat_evidence_support": 4,
  "flat_completeness": 4,
  "raptor_relevance": 4,
  "raptor_evidence_support": 4,
  "raptor_completeness": 4,
  "graph_relevance": 4,
  "graph_evidence_support": 4,
  "graph_completeness": 4,
  "flat_raptor_similarity": "Similar",
  "flat_graph_similarity": "Similar",
  "raptor_graph_similarity": "Similar",
  "winner": "Tie",
  "reasoning": "Explanation based on answer quality and evidence."
}
"""

    user_prompt = f"""
QUESTION:
{query}

FLAT RAG ANSWER:
{flat_answer}

FLAT RAG EVIDENCE:
{format_evidence(flat_chunks)}

RAPTOR ANSWER:
{raptor_answer}

RAPTOR EVIDENCE:
{format_evidence(raptor_chunks)}

GRAPHRAG ANSWER:
{graph_answer}

GRAPHRAG EVIDENCE:
{format_evidence(graph_chunks)}

Evaluate all three pipelines and return the required JSON.
"""

    payload = {
        "model": MODEL_NAME,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.0,
        "max_tokens": 1000,
    }

    response_json = _call_groq(payload)

    content = (
        response_json
        .get("choices", [{}])[0]
        .get("message", {})
        .get("content", "")
        .strip()
    )

    try:
        result = json.loads(content)
    except json.JSONDecodeError as exc:
        raise RuntimeError(
            f"Three-way judge returned invalid JSON: {content}"
        ) from exc

    required_fields = [
        "flat_relevance",
        "flat_evidence_support",
        "flat_completeness",
        "raptor_relevance",
        "raptor_evidence_support",
        "raptor_completeness",
        "graph_relevance",
        "graph_evidence_support",
        "graph_completeness",
        "flat_raptor_similarity",
        "flat_graph_similarity",
        "raptor_graph_similarity",
        "winner",
        "reasoning",
    ]

    for field in required_fields:
        if field not in result:
            raise RuntimeError(
                f"Three-way judge missing field: {field}"
            )

    if result["winner"] not in [
        "Flat RAG", "RAPTOR", "GraphRAG", "Tie"
    ]:
        raise RuntimeError("Three-way judge returned an invalid winner.")

    return result

import json
import re
from pathlib import Path

ROOT = Path(__file__).parent

POLICY_FILE = ROOT / "data/structured/google_policy_sections.json"
REQUIREMENTS_FILE = ROOT / "data/requirements/gdpr_requirements.json"
OUTPUT_FILE = ROOT / "data/requirements/evidence_candidates.json"

SEARCH_TERMS = {
    "GDPR13-01": ["Google LLC", "contact us", "controller"],
    "GDPR13-02": ["data protection officer", "DPO"],
    "GDPR13-03": ["purpose", "why we collect"],
    "GDPR13-04": ["legitimate interests"],
    "GDPR13-05": ["share", "third parties", "recipients"],
    "GDPR13-06": ["international transfer", "transfer of data", "safeguards"],
    "GDPR13-07": ["retain", "retention", "how long"],
    "GDPR13-08": ["access your information", "correct", "delete", "object"],
    "GDPR13-09": ["withdraw consent", "withdraw your consent"],
    "GDPR13-10": ["supervisory authority", "data protection authority"],
    "GDPR13-11": ["required to provide", "failure to provide", "obligation"],
    "GDPR13-12": ["automated decision", "profiling", "logic involved"],
    "GDPR14-01": ["categories of personal data", "collects information about you"],
    "GDPR14-02": ["publicly accessible sources", "trusted partners", "source of information"],
}


def get_sections(data):
    """Accept common JSON layouts for a list of policy sections."""
    if isinstance(data, list):
        return data

    if isinstance(data, dict):
        for key in ("sections", "policy_sections", "documents"):
            if isinstance(data.get(key), list):
                return data[key]

    raise ValueError(
        "Could not find the policy sections list. "
        "Check the structure of google_policy_sections.json."
    )


def section_title(section):
    for key in ("section_title", "title", "section", "heading", "name"):
        if isinstance(section.get(key), str):
            return section[key]
    return "Untitled section"


def section_text(section):
    for key in ("text", "content", "body", "full_text"):
        if isinstance(section.get(key), str):
            return section[key]
    return ""


def find_snippets(text, terms, window=220):
    """Find keyword contexts, avoiding duplicate or overlapping snippets."""
    matches = []

    for term in terms:
        pattern = re.compile(re.escape(term), re.IGNORECASE)

        for match in pattern.finditer(text):
            start = max(0, match.start() - window)
            end = min(len(text), match.end() + window)
            snippet = re.sub(r"\s+", " ", text[start:end]).strip()

            if not any(
                snippet in existing or existing in snippet
                for existing in matches
            ):
                matches.append(snippet)

            if len(matches) >= 3:
                break

        if len(matches) >= 3:
            break

    return matches


def main():
    with POLICY_FILE.open(encoding="utf-8") as f:
        sections = get_sections(json.load(f))

    with REQUIREMENTS_FILE.open(encoding="utf-8") as f:
        requirements = json.load(f)

    candidates = []

    for requirement in requirements:
        rid = requirement["requirement_id"]
        terms = SEARCH_TERMS.get(rid, [])
        evidence = []

        for section in sections:
            title = section_title(section)
            text = section_text(section)

            for snippet in find_snippets(text, terms):
                evidence.append({
                    "section": title,
                    "snippet": snippet
                })

                if len(evidence) >= 5:
                    break

            if len(evidence) >= 5:
                break

        candidates.append({
            "requirement_id": rid,
            "gdpr_article": requirement.get("gdpr_article"),
            "requirement": requirement.get("requirement"),
            "candidate_evidence": evidence,
            "gold_label": None,
            "review_notes": ""
        })

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_FILE.write_text(
        json.dumps(candidates, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    print(f"Requirements reviewed: {len(candidates)}")
    print(f"Saved candidate evidence to: {OUTPUT_FILE}")
    print("These are search candidates, not confirmed evidence or labels.")


if __name__ == "__main__":
    main()
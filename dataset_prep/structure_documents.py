import json
import re
from pathlib import Path

DATA_DIR = Path("data/extracted")
OUTPUT_DIR = Path("data/structured")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def read_text(filename):
    path = DATA_DIR / filename

    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")

    return path.read_text(encoding="utf-8")


def save_json(data, filename):
    path = OUTPUT_DIR / filename

    with path.open("w", encoding="utf-8") as file:
        json.dump(data, file, indent=2, ensure_ascii=False)

    print(f"Saved {len(data)} records -> {path}")


# --------------------------------------------------
# 1. Structure GDPR into individual articles
# --------------------------------------------------

def structure_gdpr():
    text = read_text("CELEX_32016R0679_EN_TXT.txt")

    # The official GDPR text contains headings such as:
    # Article 1
    # Subject-matter and objectives
    #
    # Match formal article headings while avoiding references
    # to articles mentioned inside paragraphs.
    pattern = re.compile(
        r"(?m)^[ \t]*Article[ \t]+(\d{1,3})[ \t]*$"
    )

    matches = list(pattern.finditer(text))
    articles = []

    for index, match in enumerate(matches):
        start = match.start()
        end = (
            matches[index + 1].start()
            if index + 1 < len(matches)
            else len(text)
        )

        article_text = text[start:end].strip()
        article_number = int(match.group(1))

        # Remove page separators from the article text.
        article_text = re.sub(
            r"--- PAGE \d+ ---", "", article_text
        ).strip()

        # The first non-empty line after "Article N" is usually
        # the article title, but verify it in the output.
        lines = [
            line.strip()
            for line in article_text.splitlines()
            if line.strip()
        ]

        title = ""
        if len(lines) > 1:
            title = lines[1]

        articles.append({
            "article_number": article_number,
            "title": title,
            "text": article_text,
        })

    save_json(articles, "gdpr_articles.json")


# --------------------------------------------------
# 2. Structure Google Privacy Policy into sections
# --------------------------------------------------

def structure_google_policy():
    text = read_text("google_privacy_policy_en.txt")

    # These are prominent headings visible in the extracted policy.
    # We will expand this list after inspecting the complete text.
    known_headings = [
    "INFORMATION GOOGLE COLLECTS",
    "WHY GOOGLE COLLECTS DATA",
    "YOUR PRIVACY CONTROLS",
    "SHARING YOUR INFORMATION",
    "KEEPING YOUR INFORMATION SECURE",
    "EXPORTING & DELETING YOUR INFORMATION",
    "RETAINING YOUR INFORMATION",
    "COMPLIANCE & COOPERATION WITH REGULATORS",
    "ABOUT THIS POLICY",
    "RELATED PRIVACY PRACTICES",
]

    sections = []
    current_heading = "INTRODUCTION"
    current_lines = []

    for line in text.splitlines():
        stripped = line.strip()

        if stripped.startswith("--- PAGE ") and stripped.endswith("---"):
            continue

        heading = next(
            (
                candidate
                for candidate in known_headings
                if stripped.casefold() == candidate.casefold()
            ),
            None,
        )

        if heading:
            content = "\n".join(current_lines).strip()

            if content:
                sections.append({
                    "section_title": current_heading,
                    "text": content,
                })

            current_heading = heading
            current_lines = []
        else:
            current_lines.append(line)

    # Save the final section.
    content = "\n".join(current_lines).strip()

    if content:
        sections.append({
            "section_title": current_heading,
            "text": content,
        })

    save_json(sections, "google_policy_sections.json")


if __name__ == "__main__":
    structure_gdpr()
    structure_google_policy()
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

REQUIREMENTS_FILE = BASE_DIR / "data/requirements/gdpr_requirements.json"
SECTIONS_FILE = BASE_DIR / "data/structured/google_policy_sections.json"
OUTPUT_DIR = BASE_DIR / "data/processed"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

with open(REQUIREMENTS_FILE, "r", encoding="utf-8") as f:
    requirements = json.load(f)

with open(SECTIONS_FILE, "r", encoding="utf-8") as f:
    sections = json.load(f)

# Validate requirements and gold labels
valid_labels = {"Covered", "Partial", "Absent"}

for requirement in requirements:
    if not requirement.get("gold_label"):
        raise ValueError(f"Missing gold label: {requirement.get('id')}")

    if requirement["gold_label"] not in valid_labels:
        raise ValueError(
            f"Invalid gold label for {requirement.get('id')}: "
            f"{requirement['gold_label']}"
        )

# Prepare a shared evaluation dataset
dataset = {
    "source_document": "Google Privacy Policy",
    "reference_document": "GDPR Articles 13 and 14",
    "requirements": requirements,
    "policy_sections": sections,
}

output_file = OUTPUT_DIR / "evaluation_dataset.json"

with open(output_file, "w", encoding="utf-8") as f:
    json.dump(dataset, f, indent=2, ensure_ascii=False)

print("Dataset prepared successfully.")
print(f"Requirements: {len(requirements)}")
print(f"Policy sections: {len(sections)}")
print(f"Output: {output_file}")
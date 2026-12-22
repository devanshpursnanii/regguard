import re
from pathlib import Path

path = Path("data/extracted/google_privacy_policy_en.txt")
text = path.read_text(encoding="utf-8")

# Remove page separators before inspecting the text.
text = re.sub(r"--- PAGE \d+ ---", "", text)

for line_number, line in enumerate(text.splitlines(), start=1):
    line = line.strip()

    if not line or len(line) > 100:
        continue

    # Print short, likely headings.
    # This is an inspection aid, not a final heading classifier.
    if (
        line.isupper()
        or (
            len(line.split()) <= 8
            and line.isalpha()
            and line.istitle()
        )
    ):
        print(f"{line_number}: {line}")
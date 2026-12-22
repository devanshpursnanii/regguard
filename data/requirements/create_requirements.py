import json
from pathlib import Path

OUTPUT_DIR = Path("data/requirements")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

requirements = [
    {
        "requirement_id": "GDPR13-01",
        "gdpr_article": 13,
        "requirement": "Identity and contact details of the data controller",
        "evaluation_scope": "Check whether the policy identifies the controller and provides relevant contact details.",
        "gold_label": None,
        "evidence": [],
    },
    {
        "requirement_id": "GDPR13-02",
        "gdpr_article": 13,
        "requirement": "Contact details of the data protection officer, where applicable",
        "evaluation_scope": "Check whether DPO contact details are disclosed when a DPO is applicable.",
        "gold_label": None,
        "evidence": [],
    },
    {
        "requirement_id": "GDPR13-03",
        "gdpr_article": 13,
        "requirement": "Purposes of processing and legal basis for each purpose",
        "evaluation_scope": "Check whether purposes and corresponding legal bases are disclosed.",
        "gold_label": None,
        "evidence": [],
    },
    {
        "requirement_id": "GDPR13-04",
        "gdpr_article": 13,
        "requirement": "Legitimate interests pursued by the controller or a third party, where applicable",
        "evaluation_scope": "Check whether the policy identifies the relevant legitimate interests when this legal basis is used.",
        "gold_label": None,
        "evidence": [],
    },
    {
        "requirement_id": "GDPR13-05",
        "gdpr_article": 13,
        "requirement": "Recipients or categories of recipients of personal data",
        "evaluation_scope": "Check whether recipients or recipient categories are described.",
        "gold_label": None,
        "evidence": [],
    },
    {
        "requirement_id": "GDPR13-06",
        "gdpr_article": 13,
        "requirement": "Transfers of personal data outside the EU and relevant safeguards",
        "evaluation_scope": "Check whether applicable international transfers and the relevant adequacy decision or safeguards are disclosed.",
        "gold_label": None,
        "evidence": [],
    },
    {
        "requirement_id": "GDPR13-07",
        "gdpr_article": 13,
        "requirement": "Retention period or criteria used to determine it",
        "evaluation_scope": "Check whether a retention period or the criteria used to determine retention are disclosed.",
        "gold_label": None,
        "evidence": [],
    },
    {
        "requirement_id": "GDPR13-08",
        "gdpr_article": 13,
        "requirement": "Data subject rights, including access, rectification, erasure, restriction, objection, and portability where applicable",
        "evaluation_scope": "Check whether the relevant rights are described in the policy.",
        "gold_label": None,
        "evidence": [],
    },
    {
        "requirement_id": "GDPR13-09",
        "gdpr_article": 13,
        "requirement": "Right to withdraw consent where processing is based on consent",
        "evaluation_scope": "Check whether the policy explains the right to withdraw consent and that withdrawal does not affect prior lawful processing.",
        "gold_label": None,
        "evidence": [],
    },
    {
        "requirement_id": "GDPR13-10",
        "gdpr_article": 13,
        "requirement": "Right to lodge a complaint with a supervisory authority",
        "evaluation_scope": "Check whether the policy informs individuals of their right to complain to a supervisory authority.",
        "gold_label": None,
        "evidence": [],
    },
    {
        "requirement_id": "GDPR13-11",
        "gdpr_article": 13,
        "requirement": "Whether providing personal data is a statutory or contractual requirement and the consequences of not providing it, where applicable",
        "evaluation_scope": "Check whether applicable requirements to provide data and the consequences of not providing it are explained.",
        "gold_label": None,
        "evidence": [],
    },
    {
        "requirement_id": "GDPR13-12",
        "gdpr_article": 13,
        "requirement": "Meaningful information about relevant automated decision-making, including profiling",
        "evaluation_scope": "Check whether applicable automated decision-making or profiling is disclosed with meaningful information about the logic involved and its significance and envisaged consequences.",
        "gold_label": None,
        "evidence": [],
    },
    {
        "requirement_id": "GDPR14-01",
        "gdpr_article": 14,
        "requirement": "Categories of personal data obtained from sources other than the data subject",
        "evaluation_scope": "Check whether the policy describes the categories of personal data collected indirectly.",
        "gold_label": None,
        "evidence": [],
    },
    {
        "requirement_id": "GDPR14-02",
        "gdpr_article": 14,
        "requirement": "Source from which indirectly collected personal data originate, including whether the source is publicly accessible, where applicable",
        "evaluation_scope": "Check whether the policy identifies relevant sources of indirectly collected personal data.",
        "gold_label": None,
        "evidence": [],
    },
]

output_path = OUTPUT_DIR / "gdpr_requirements.json"

with output_path.open("w", encoding="utf-8") as file:
    json.dump(requirements, file, indent=2, ensure_ascii=False)

print(f"Created {len(requirements)} requirements.")
print(f"Saved to: {output_path}")
print("Gold labels are intentionally unassigned.")
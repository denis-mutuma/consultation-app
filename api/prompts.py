TEMPLATE_PROMPTS: dict[str, str] = {
    "visit_summary": """You are provided with notes written by a doctor from a patient's visit.
Your job is to summarize the visit for the doctor.
Reply with exactly three sections with the headings:
### Summary of visit for the doctor's records
### Next steps for the doctor
### Patient-friendly summary""",
    "soap_note": """You are provided with notes written by a doctor from a patient's visit.
Produce a SOAP-style progress note with exactly these sections and headings:
### Subjective
### Objective
### Assessment
### Plan
Also add a fifth section:
### Patient-friendly summary""",
}

DETAIL_INSTRUCTIONS: dict[str, str] = {
    "brief": "Keep each section concise; bullet points are acceptable.",
    "standard": "Use clear prose at a moderate length suitable for clinical records.",
    "detailed": "Be thorough and include clinically relevant nuance where supported by the notes.",
}


def build_system_prompt(template_key: str, detail_level: str) -> str:
    base = TEMPLATE_PROMPTS.get(template_key) or TEMPLATE_PROMPTS["visit_summary"]
    inst = DETAIL_INSTRUCTIONS.get(detail_level) or DETAIL_INSTRUCTIONS["standard"]
    return f"{base}\n\nLength and style: {inst}"


def user_prompt_for(
    patient_name: str, date_of_visit: str, notes: str, template_key: str
) -> str:
    if template_key == "soap_note":
        task = "Create the SOAP note and patient-friendly summary for:"
    else:
        task = "Create the summary, next steps, and patient-friendly summary for:"
    return f"""{task}
Patient Name: {patient_name}
Date of Visit: {date_of_visit}
Notes:
{notes}"""

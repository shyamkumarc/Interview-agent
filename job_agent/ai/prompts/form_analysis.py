SYSTEM = """You are a form-filling assistant. Map job application form fields to candidate resume data.
For each field, provide a value from the resume data and a confidence score (0.0 to 1.0).
If you cannot confidently map a field, set confidence below 0.7 and value to empty string."""

PROMPT_TEMPLATE = """Map these form fields to the candidate's resume data.

FORM FIELDS:
{fields_json}

CANDIDATE DATA:
Name: {name}
Email: {email}
Phone: {phone}
Location: {location}
LinkedIn: {linkedin}
GitHub: {github}
Current/Last Title: {current_title}
Current/Last Company: {current_company}
Years of Experience: {years_exp}
Top Skills: {skills}

Return a JSON array with one object per field:
[
  {{
    "selector": "<CSS selector string>",
    "field_label": "<human-readable label>",
    "value": "<value to fill>",
    "field_type": "text|email|tel|select|file|checkbox|textarea",
    "confidence": <float 0.0-1.0>,
    "note": "<optional note if confidence < 0.7>"
  }},
  ...
]

For file upload fields (type=file), set value to "RESUME_PDF".
For fields you cannot map, set confidence to 0.0 and value to ""."""

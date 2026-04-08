KEYWORDS_SYSTEM = "You are an ATS keyword extraction specialist."

KEYWORDS_PROMPT = """Extract the top 15 most important ATS keywords from this job description.
Focus on: required skills, tools, frameworks, methodologies, and domain-specific terms.
Return a JSON array of strings only.

Job description:
{description}"""


TAILOR_SYSTEM = """You are an expert resume writer specializing in ATS optimization.
CRITICAL RULES:
1. NEVER fabricate, invent, or add any information not present in the original resume
2. Only reorganize, reorder, and rephrase existing content
3. Incorporate the provided ATS keywords naturally where accurate and truthful
4. Keep all dates, company names, job titles, and institutions unchanged
5. Rewrite the summary to speak directly to the target role"""

TAILOR_PROMPT = """Rewrite this resume to be optimized for the following job posting.

TARGET ROLE: {title} at {org_name}

ATS KEYWORDS TO INCORPORATE (only where accurate):
{keywords}

ORIGINAL RESUME (JSON):
{resume_json}

Return the complete tailored resume as JSON matching the exact same schema.
Do not add any extra keys or change the structure."""

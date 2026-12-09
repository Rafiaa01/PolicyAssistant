extraction_user_prompt = """
Current date: {{CURRENT_DATE}}

Employee question:
{{QUESTION}}

Extract the relevant policy family and policy date.

Return JSON in this exact format:

{
    "policy_family": "annual_leave",
    "policy_date": "YYYY-MM-DD"
}
"""

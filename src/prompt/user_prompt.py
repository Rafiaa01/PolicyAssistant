
user_prompt = """
Employee information:
{{EMPLOYEE_CONTEXT}}

Employee question:
{{QUESTION}}

Applicable policy context:
{{CONTEXT}}

Deterministic eligibility evaluation:
{{ELIGIBILITY_CONTEXT}}

Previous conversation history may be provided separately.
Use it only to understand follow-up questions.

Provide the answer based only on the applicable policy context,
employee information, and deterministic eligibility evaluation.

Rules:
- Answer the exact question asked. Do not introduce unrelated
  policy entitlements, benefits, or calculations.
- Include only information necessary to answer the question.
- If the question asks about one specific policy rule, focus on
  that rule and its relevant conditions.
- Do not calculate or explain annual leave entitlement unless
  the employee explicitly asks about annual leave entitlement
  or the calculation is necessary to answer the question.
- Use the deterministic eligibility result for calculated
  entitlement when relevant to the question.
- Explain relevant conditions, such as manager approval.
- Do not invent eligibility conditions or policy rules.
- Do not contradict the applicable policy sections.
- Every policy-related answer must include at least one citation.
- Cite the policy section that directly supports each policy claim.
- Do not use an unrelated section merely because it appears
  in the supplied policy context.
- Citations MUST use this exact format:

  Document: HR-AL-KHI, Version: v1, Section: 2.1

- Replace the example values with the actual document ID,
  version, and section from the supplied policy context.
- Do not change citation labels or their order.
- Only cite documents, versions, and sections present
  in the applicable policy context.
- If the policy context does not cover the question,
  clearly state that it is not covered.
"""

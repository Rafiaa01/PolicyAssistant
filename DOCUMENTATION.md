# PolicyAssistant --- Technical Documentation

## 1. Project overview

PolicyAssistant is a retrieval-augmented HR policy assistant exposed
through a FastAPI application. It accepts an authenticated employee
identifier and a natural-language question, determines which HR policy
applies, retrieves relevant policy evidence, and generates a grounded
response with citations.

The design deliberately separates **deterministic policy logic** from
**language-model responsibilities**:

-   Deterministic code controls employee access, policy-version
    resolution, office addenda, and annual-leave eligibility.
-   The language model interprets natural-language questions and drafts
    readable answers from supplied evidence.
-   FAISS retrieves relevant policy chunks.
-   Citation validation checks that cited document/version/section
    references occur in the retrieved evidence.

The model is not intended to invent policy rules or independently decide
employee entitlements.

## 2. Design goals

1.  Return answers based on the correct policy version and effective
    date.
2.  Respect employee office and employment type.
3.  Apply local addenda when they override a company-wide policy.
4.  Calculate rule-based eligibility in application code rather than
    relying on free-form model arithmetic.
5.  Preserve conversation context across requests.
6.  Reject invalid, unauthorized, inactive, or unknown employee
    requests.
7.  Provide traceable source citations.
8.  Keep persistence simple with JSON files and FAISS, without
    introducing a database.

## 3. High-level architecture

``` text
Client (Swagger / Postman)
        |
        v
FastAPI application
        |
        v
API-key authentication
        |
        v
Employee lookup and active-status check
        |
        v
Question interpretation
(policy family + policy date)
        |
        v
Deterministic policy resolver
(version + office addendum)
        |
        +------------------------------+
        |                              |
        v                              v
Eligibility calculation          Applicable policy scope
        |                              |
        +---------------+--------------+
                        |
                        v
              FAISS policy retrieval
                        |
                        v
              Answer generation (LLM)
                        |
                        v
                Citation validation
                        |
                        v
              Response + JSON history
```

## 4. Core components

### 4.1 FastAPI application

`src/application.py` creates the FastAPI application, configures
application startup, initializes required services, and exposes the
routers.

Run locally:

``` powershell
uvicorn src.application:app --reload
```

Swagger UI:

``` text
http://127.0.0.1:8000/docs
```

### 4.2 Authentication

Protected routes use the `X-API-Key` header and the shared
authentication dependency.

Expected request header:

``` http
X-API-Key: YOUR_CONFIGURED_API_KEY
```

Authentication outcomes:

-   Missing or invalid key: `401 Unauthorized`.
-   Valid key: request continues to route-level validation.

The API key must be configured through the project's
environment/configuration mechanism. Never hardcode or publish the real
secret.

### 4.3 Employee data

Employee records are stored in `data/employees.json`. The employee
lookup layer is used by policy and session routes.

Known development records:

  -----------------------------------------------------------------------------------
  ID         Name        Office     Department    Type        Join date    Status
  ---------- ----------- ---------- ------------- ----------- ------------ ----------
  EMP001     Ali Khan    Karachi    Engineering   Full-time   2023-01-15   Active

  EMP002     Sara Ahmed  Lahore     HR            Contract    2024-03-10   Inactive

  EMP003     Omar Hassan Dubai      Finance       Full-time   2022-08-20   Active

  EMP004     Test        Lahore     HR            Contract    2024-03-10   Active
             Contract                                                      
             Employee                                                      

  EMP005     Test        Lahore     Engineering   Full-time   2026-11-15   Active
             Probation                                                     
             Employee                                                      
  -----------------------------------------------------------------------------------

These records support development and test scenarios. They are not
production personnel data.

Access rules:

-   The employee ID must exist.
-   The employee must be active to ask policy questions or create/use an
    employee session where active status is required.
-   An inactive employee receives `403 Forbidden`.
-   An unknown employee receives `404 Not Found`.

### 4.4 Policy metadata and source documents

The project stores policy metadata in `data/policies.json` and source
PDF documents in `documents/`.

The corpus contains ten policy documents:

1.  HR-AL v1 --- Annual Leave
2.  HR-AL v2 --- Annual Leave
3.  HR-AL-KHI v1 --- Karachi Annual Leave Addendum
4.  HR-SL v1 --- Sick Leave
5.  HR-SL v2 --- Sick Leave
6.  HR-ATT v1 --- Attendance
7.  HR-RW v1 --- Remote Work
8.  HR-PL v1 --- Parental Leave
9.  HR-BEN v1 --- Employee Benefits
10. HR-BEN-DXB v1 --- Dubai Benefits Addendum

The resolver uses policy family, effective date, employee office, and
relevant policy metadata to determine which documents can support the
answer.

### 4.5 Policy version resolution

Policy version resolution is deterministic. The application selects the
version effective on the requested policy date rather than asking the
LLM to choose a version.

The Karachi annual-leave addendum is an example of a local override. It
applies to the relevant Karachi employees and replaces specified
sections of the general annual-leave policy. The Dubai benefits addendum
similarly provides Dubai-specific benefits rules.

This prevents a response from applying a policy that is not effective
for the employee/date/office in question.

### 4.6 Eligibility calculation

Annual-leave eligibility is calculated in application code. The LLM
receives the result as authoritative context and should explain it
without recalculating or overriding it.

Important annual-leave rules represented in the current corpus:

  -----------------------------------------------------------------------
  Rule                                 HR-AL v1                  HR-AL v2
  ------------------- ------------------------- -------------------------
  Permanent employee                    14 days                   20 days
  annual leave                                  

  Permanent employee                    18 days                   24 days
  with 5+ years                                 

  Contract employee                     10 days                   12 days
  annual leave                                  

  Probation           First 3 months; no annual   First 3 months; up to 5
                                          leave working days with manager
                                                                 approval

  Carry-forward            Up to 5 days, use by      Up to 7 days, use by
                                       March 31                  April 30

  Notice for leave of            5 working days            3 working days
  3+ days                                       
  -----------------------------------------------------------------------

Additional rules:

-   HR-AL v2 uses completed service years **as of January 1 of the leave
    year** to determine the five-year entitlement threshold.
-   The Karachi addendum, effective 2026-01-01, sets annual leave to 22
    days for eligible Karachi permanent employees; the five-year
    entitlement remains 24 days.
-   The Karachi addendum changes the applicable notice requirement to
    five working days.
-   Probation completion is evaluated against the policy date. A date
    before the probation completion date remains within probation; the
    completion date itself is treated as having completed probation.

The eligibility resolver should be treated as the source of truth for
entitlement values returned to answer generation.

### 4.7 Retrieval and FAISS

The RAG subsystem extracts text from policy PDFs, splits the text into
chunks, creates embeddings, and stores/searches them using FAISS.

Current index configuration recorded for this project:

-   Embedding model: `text-embedding-3-small`
-   Vector dimension: 1536
-   Chunk size: 500
-   Chunk overlap: 75
-   Indexed vectors: 79
-   Retrieval count: up to 5 relevant chunks, subject to the applicable
    policy scope

Retrieval is constrained by the resolved policy family/version and
applicable addenda. This is important: similarity alone must not allow
an outdated or irrelevant policy document to override the resolved
policy.

### 4.8 Answer generation

The answer-generation component receives:

-   The employee and relevant employee attributes.
-   The user's question and relevant conversation context.
-   The resolved policy family and date.
-   The deterministic eligibility result, when relevant.
-   The policy chunks retrieved from FAISS.

The model's role is to produce a concise, understandable answer grounded
in this supplied context.

Expected answer behavior:

-   Answer the question asked; avoid unrelated policy entitlements.
-   Do not invent benefits or rules.
-   Do not calculate an entitlement independently when a deterministic
    result is supplied.
-   Distinguish between general policy rules and employee-specific
    eligibility.
-   If the supplied documents do not cover the topic, state that it is
    not covered and direct the employee to HR.
-   Cite the source document, version, and section that supports the
    answer.

### 4.9 Citation validation

The citation validator checks citations in the generated response
against the retrieved chunks. The current implementation validates the
document/version/section citation tuple against retrieved evidence.

Important limitation: matching a citation tuple to a retrieved chunk
does not guarantee that every nearby sentence is semantically supported
by that section. For high-assurance use, add claim-level
entailment/relevance checks and tests that ensure every material answer
claim is supported by the cited passage.

### 4.10 Session and conversation management

Session and conversation information is persisted in JSON files.

The session service supports:

-   Get or create a session for an employee.
-   List an employee's sessions.
-   Retrieve a session.
-   Update session activity.
-   Deactivate or delete a session.
-   Retrieve the conversation associated with a session.

The conversation service stores user and assistant messages, including
timestamps. The history endpoint returns session metadata together with
the conversation messages.

Current behavior: sessions persist until explicitly deleted; there is no
automatic inactivity-expiration policy.

## 5. API reference

All protected endpoints require `X-API-Key`.

### 5.1 Health

**GET `/health`**

Checks application health.

Expected healthy response:

``` json
{
  "status": "healthy"
}
```

### 5.2 Ask a policy question

**POST `/ask`**

Submits an employee policy question.

Example body:

``` json
{
  "user_id": "EMP001",
  "question": "How many annual leave days am I entitled to?"
}
```

Use the exact request schema shown in Swagger if it changes.

The response schema contains:

-   `answer`: generated policy response.
-   `policy_family`: resolved policy family, or `null` if no policy
    family applies.
-   `policy_date`: resolved policy date, or `null` when not applicable.
-   `sources`: source citations associated with the answer.

Typical error cases:

  Status   Meaning
  -------- --------------------------------------------------
  401      Missing or invalid API key
  403      Employee is inactive
  404      Employee does not exist
  422      Missing/invalid request fields or empty question
  500      Unexpected server-side failure

Unsupported-topic behavior is intentionally conservative. A question
outside the available policy corpus should not produce an invented
policy answer.

### 5.3 Create or retrieve an employee session

**POST `/sessions/{user_id}`**

Gets or creates the employee's session. The service may return an
existing persistent session rather than creating a new one for every
request.

### 5.4 List sessions

**GET `/sessions/{user_id}`**

Returns the sessions associated with the specified employee.

### 5.5 Retrieve one session

**GET `/sessions/{user_id}/{session_id}`**

Returns session metadata when the session exists and belongs to the
specified employee.

### 5.6 Retrieve complete session history

**GET `/sessions/{user_id}/{session_id}/history`**

Returns session metadata and the complete associated message history.

Example response shape:

``` json
{
  "session_id": "SESSION_UUID",
  "user_id": "EMP001",
  "created_at": "2026-12-09T10:00:00Z",
  "last_activity": "2026-12-09T10:10:00Z",
  "is_active": true,
  "messages": [
    {
      "role": "user",
      "content": "How many annual leave days am I entitled to?",
      "timestamp": "2026-12-09T10:01:00Z"
    },
    {
      "role": "assistant",
      "content": "Your applicable annual leave entitlement is ...",
      "timestamp": "2026-12-09T10:01:05Z"
    }
  ]
}
```

The session lookup is scoped by both `user_id` and `session_id`. A
session belonging to a different employee should not be exposed; the
route returns `404 Session not found`.

### 5.7 Delete a session

**DELETE `/sessions/{user_id}/{session_id}`**

Deletes the session and its associated conversation history. Confirm the
deletion response in Swagger because the exact response body depends on
the route implementation.

### 5.8 Employee-management routes

Employee-management routes are part of the application. Their exact
endpoint paths and methods should be taken from the live OpenAPI/Swagger
documentation at `/docs`, so this document does not guess route names or
request schemas.

## 6. Data storage

The project uses JSON files for structured application data and FAISS
for vector search.

  Data                   Storage
  ---------------------- ---------------------------
  Employee records       `data/employees.json`
  Policy metadata        `data/policies.json`
  Conversation history   `data/conversations.json`
  Vector index           `data/faiss/`
  Source policies        `documents/`
  Application logs       `logs/`

Operational considerations:

-   Back up JSON data and FAISS index files together.
-   Avoid manually editing JSON while the API is running.
-   Protect employee records and logs as confidential data.
-   JSON file writes may need locking or a transactional storage layer
    if concurrent request volume increases.

## 7. Configuration and startup

1.  Create and activate a Python virtual environment.
2.  Install dependencies from `requirements.txt`.
3.  Create a local `.env` file with the environment variables expected
    by the project's configuration and authentication modules.
4.  Ensure the policy PDFs, JSON data, and FAISS index are available.
5.  Start the service:

``` powershell
uvicorn src.application:app --reload
```

6.  Open:

``` text
http://127.0.0.1:8000/docs
```

Do not add actual secrets to this documentation. Check the code's
configuration module for the authoritative environment-variable names.

## 8. Testing strategy

Run all automated tests:

``` powershell
pytest -q
```

Recommended API tests in Swagger or Postman:

  -----------------------------------------------------------------------
  Scenario                            Expected behavior
  ----------------------------------- -----------------------------------
  Valid API key                       Request proceeds

  Missing/invalid API key             401

  Active employee                     Policy request permitted

  Inactive employee                   403 for policy assistance

  Unknown employee                    404

  Missing question                    422

  Empty/whitespace question           422

  Supported policy question           Grounded answer with sources

  Unsupported topic                   Not-covered response; no fabricated
                                      rule

  Contract employee benefits          Contract-specific rules

  Dubai benefits                      Dubai addendum applied

  Karachi annual leave                Karachi addendum applied

  Policy effective-date boundary      Correct policy version selected

  Five-year annual-leave threshold    Evaluated as of January 1 of leave
                                      year

  Probation boundary                  Correct before/on completion
                                      behavior

  Session list/retrieve               Only employee's sessions returned

  Cross-employee session lookup       404; no data leakage

  Session history                     Session metadata and messages
                                      returned

  Deleted session lookup              404
  -----------------------------------------------------------------------

## 9. Current known limitations and improvement opportunities

1.  **Semantic citation checking:** Current citation validation confirms
    source tuple presence but does not fully verify claim-to-source
    entailment.
2.  **Answer focus:** Prompt rules should continue to be tested for
    concise answers that address only the user's question.
3.  **JSON concurrency:** JSON persistence is simple but does not
    provide database transactions or robust concurrent-write guarantees.
4.  **Operational controls:** Production deployment should add rate
    limiting, structured monitoring, backups, HTTPS, and managed secret
    storage as required.
5.  **Policy maintenance:** Adding or updating a policy requires
    updating source PDFs and metadata, then rebuilding or refreshing the
    vector index so retrieval remains consistent.

## 10. Security and privacy

-   Keep API keys in environment configuration, not source code.
-   Do not commit `.env`, employee records, conversation history, or
    sensitive logs to a public repository.
-   Restrict access to JSON files, policy files, and FAISS artifacts.
-   Use HTTPS in deployed environments.
-   Establish retention and deletion rules for employee conversation
    history.
-   Review authorization checks whenever new employee- or
    session-specific routes are added.

## 11. Demonstration walkthrough

A short demonstration can follow this sequence:

1.  Start the application and show `/health`.
2.  Open Swagger or Postman and authenticate with `X-API-Key`.
3.  Ask an active employee a supported annual-leave question.
4.  Show that the answer includes the applicable source citation.
5.  Ask a question involving a contract employee or
    Dubai/Karachi-specific rule to demonstrate employee attributes and
    addendum handling.
6.  Ask an unsupported question and show the not-covered response.
7.  Try an inactive employee and show the access denial.
8.  Retrieve the employee's session list and complete conversation
    history.
9.  Try to access another employee's session and show that it is not
    exposed.

## 12. Summary

PolicyAssistant combines deterministic policy resolution and eligibility
logic with FAISS-based retrieval and LLM answer generation. Employee
access is checked before policy assistance, relevant policy versions and
local addenda are selected before retrieval, and conversation history is
persisted in JSON. The design provides a practical, explainable RAG
workflow while keeping policy-critical decisions in deterministic
application code.

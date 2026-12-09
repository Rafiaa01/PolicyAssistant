# PolicyAssistant

PolicyAssistant is a policy question-answering API built with
**FastAPI**, **OpenAI**, **FAISS**, and JSON-based storage. Employees
authenticate with an API key, ask questions about HR policies, and
receive answers grounded in the applicable policy documents.

The system combines deterministic policy resolution and eligibility
calculations with retrieval-augmented generation (RAG). It is designed
to avoid answering from unrelated policy versions or inventing
information that is not present in the policy corpus.

## Key capabilities

-   API-key-protected endpoints.
-   Employee lookup and active/inactive employee access checks.
-   Policy-family and policy-date extraction from employee questions.
-   Deterministic selection of the applicable policy version and office
    addendum.
-   Deterministic annual-leave eligibility calculations.
-   FAISS retrieval scoped to the applicable policy material.
-   LLM-generated answers grounded in retrieved policy content.
-   Citation validation against retrieved document chunks.
-   Persistent employee sessions and conversation history stored in JSON
    files.
-   Health-check endpoint.

## Technology stack

-   Python
-   FastAPI
-   Pydantic
-   OpenAI API (LLM and embeddings)
-   FAISS
-   PyMuPDF
-   JSON files for application data and persistence
-   pytest for automated tests

## Project structure

The following is a conceptual overview. Exact filenames may vary as the
project evolves.

``` text
task1_assistant_policy/
├── documents/                 # Source HR policy PDFs
├── data/
│   ├── employees.json         # Employee records
│   ├── policies.json          # Policy metadata and version information
│   ├── conversations.json     # Conversation messages
│   └── faiss/                 # FAISS index and related metadata
├── logs/                      # Application logs
├── src/
│   ├── application.py         # FastAPI application entry point
│   ├── routes/                # API route handlers
│   ├── auth/                  # API-key authentication
│   ├── employees/             # Employee data access and schemas
│   ├── policies/               # Policy resolution and eligibility logic
│   ├── rag/                    # Question extraction, retrieval, generation,
│   │                            # and answer/citation validation
│   └── sessions/               # Session and conversation management
├── tests/                      # Automated tests
├── .env                        # Local environment configuration (not committed)
└── README.md
```

## Prerequisites

-   Python 3.10 or newer (use the Python version specified by the
    project environment if different).
-   An OpenAI API key with access to the configured model and embedding
    model.
-   The project's policy PDFs and prepared FAISS index.
-   Git, if cloning the repository.

## Setup

1.  Open a terminal in the project directory:

    ``` powershell
    cd "final_task_assesment\task1_assistant_policy"
    ```

2.  Create and activate a virtual environment:

    ``` powershell
    python -m venv .venv
    .venv\Scripts\activate
    ```

3.  Install the project's dependencies:

    ``` powershell
    pip install -r requirements.txt
    ```

4.  Configure the environment variables expected by the application in a
    local `.env` file. At minimum, provide the OpenAI credential and the
    API key used by the authentication dependency. Use the exact
    variable names referenced by the project's
    configuration/authentication code. Do not commit `.env` or expose
    secrets.

5.  Confirm that the required data files, policy PDFs, and FAISS index
    are present.

## Run the API

From the project root:

``` powershell
uvicorn src.application:app --reload
```

The local API is available at:

-   Base URL: `http://127.0.0.1:8000`
-   Swagger UI: `http://127.0.0.1:8000/docs`
-   OpenAPI schema: `http://127.0.0.1:8000/openapi.json`

## Authentication

Protected endpoints use the `X-API-Key` request header.

Example:

``` http
X-API-Key: YOUR_CONFIGURED_API_KEY
```

In Postman, configure this header at the collection level and set
individual requests to inherit authorization from the collection. Never
place a real key in source control, screenshots, or shared
documentation.

## Main API endpoints

  --------------------------------------------------------------------------------------------
  Method                  Endpoint                                     Purpose
  ----------------------- -------------------------------------------- -----------------------
  `GET`                   `/health`                                    Check whether the API
                                                                       is healthy.

  `POST`                  `/ask`                                       Ask an HR policy
                                                                       question for an
                                                                       employee.

  `POST`                  `/sessions/{user_id}`                        Get or create the
                                                                       employee's session.

  `GET`                   `/sessions/{user_id}`                        List an employee's
                                                                       sessions.

  `GET`                   `/sessions/{user_id}/{session_id}`           Retrieve one session.

  `GET`                   `/sessions/{user_id}/{session_id}/history`   Retrieve session
                                                                       details and
                                                                       conversation messages.

  `DELETE`                `/sessions/{user_id}/{session_id}`           Delete a session and
                                                                       its associated
                                                                       conversation.
  --------------------------------------------------------------------------------------------

Employee-management endpoints are available in the application's Swagger
UI. Refer to `/docs` for their exact methods, paths, and request
schemas.

### Ask a policy question

`POST /ask`

Example request body (adjust field names to the current `AskRequest`
schema shown in Swagger):

``` json
{
  "user_id": "EMP001",
  "question": "How many annual leave days am I entitled to?"
}
```

Include the `X-API-Key` header.

The response contains the generated answer, resolved policy family and
date (when applicable), and source citations. Unsupported topics should
return a not-covered response rather than an invented policy answer.

## Example employee records

The development dataset includes:

  Employee ID   Office    Department    Employment type   Status
  ------------- --------- ------------- ----------------- ----------
  `EMP001`      Karachi   Engineering   Full-time         Active
  `EMP002`      Lahore    HR            Contract          Inactive
  `EMP003`      Dubai     Finance       Full-time         Active
  `EMP004`      Lahore    HR            Contract          Active
  `EMP005`      Lahore    Engineering   Full-time         Active

These are development/test records. Do not use them as production
employee data.

## Policy corpus

The indexed corpus contains ten HR policy documents covering:

-   Annual leave (including the Karachi annual-leave addendum)
-   Sick leave
-   Attendance
-   Remote work
-   Parental leave
-   Employee benefits (including the Dubai benefits addendum)

Policy version and effective-date selection is handled before retrieval.
Office-specific addenda are applied where relevant.

## How the answer pipeline works

1.  Authenticate the request using `X-API-Key`.
2.  Load the employee and verify that the employee is active.
3.  Extract the policy family and relevant policy date from the question
    and conversation context.
4.  Resolve the policy version effective on that date and apply relevant
    office addenda.
5.  Run deterministic eligibility calculations where the policy requires
    them.
6.  Retrieve relevant chunks from the FAISS index, restricted to the
    applicable policy material.
7.  Generate a natural-language answer using the retrieved evidence and
    deterministic results.
8.  Validate citations against the retrieved chunks.
9.  Save the user and assistant messages to the employee's conversation
    history.

## Run tests

Run the test suite from the project root:

``` powershell
pytest -q
```

For more detailed output:

``` powershell
pytest -v
```

## Important behavior and limitations

-   Inactive employees are denied access to policy assistance.
-   Unknown employee IDs return a not-found response.
-   Empty or whitespace-only questions are rejected by request
    validation.
-   Policy answers depend on the documents and versions present in the
    corpus.
-   The system should return a not-covered response when the corpus does
    not support an answer.
-   Session data is persisted in JSON files. Sessions do not expire
    automatically; they remain until explicitly deleted.
-   Citation validation confirms that a citation corresponds to
    retrieved content. It does not, by itself, prove that every sentence
    is semantically supported by that citation. Review generated answers
    and citations during testing.
-   JSON-file persistence is suitable for this project's current scope
    but is not a substitute for a transactional database in a
    high-concurrency production deployment.

## Security notes

-   Keep `.env`, API keys, employee data, and logs containing sensitive
    data out of public repositories.
-   Use HTTPS and a managed secrets solution in deployment.
-   Apply appropriate file permissions and backups to JSON data and
    FAISS files.
-   Review access control and audit requirements before production use.

## Troubleshooting

**401 Unauthorized** - Check that `X-API-Key` is present and matches the
configured value. - In Postman, ensure the request inherits
collection-level authentication and the header is enabled.

**403 Forbidden** - Check whether the employee record is active.
Inactive employees cannot use policy assistance.

**404 Not Found** - Confirm that the employee ID or session ID exists
and that the session belongs to the requested employee.

**422 Unprocessable Entity** - Compare the request body with the
Pydantic schema shown in Swagger. Check required fields and ensure the
question is not empty.

**Missing or irrelevant citations** - Confirm that the correct policy
version and office addendum were selected. - Check the FAISS index and
source policy metadata. - Review the retrieved chunks and the citation
validator output.

## Demo checklist

-   Start the API and open `/docs`.
-   Confirm `GET /health` returns a healthy status.
-   Demonstrate a supported question for an active employee.
-   Demonstrate an office-specific or employment-type-specific policy.
-   Demonstrate an unsupported question returning a not-covered
    response.
-   Demonstrate that an inactive employee is rejected.
-   Demonstrate session creation/listing and conversation-history
    retrieval.
-   Keep the API key private during the demonstration.

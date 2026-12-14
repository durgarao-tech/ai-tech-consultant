
# AI Tech Consultant

An AI-assisted prototype containing three connected components: Knowledge Brain, Inbox Agent, and Meeting to Scope.

## 1. Project Overview

### Task 1: Knowledge Brain (Python)
- Crawls public Brilliant Directories support documentation using its sitemap.
- Stores article content, URLs, timestamps, headings, and image references.
- Provides keyword-based document search through a FastAPI API.
- Supports grounded answer generation using Claude when API access and credits are available.
- Includes source references, abstention handling, security checks, retries, checkpoints, and incremental ingestion.
- Image URLs are extracted, but visual image understanding is not implemented.

### Task 2: Inbox Agent (Python)
- Classifies incoming emails by category and priority.
- Searches the Knowledge Brain API for relevant documentation.
- Creates template-based reply drafts for human review.
- Records human decisions and feedback in an audit log.
- Tracks eligibility after 20 consecutive unchanged approvals per email category.
- Does not send emails automatically. Eligibility tracking is not an auto-send implementation.
- Includes 50 sample customer emails.

### Task 3: Meeting to Scope (Python)
- Extracts requirements from meeting transcripts.
- Records source lines for traceability.
- Searches the Knowledge Brain API for related documentation.
- Compares follow-up meeting notes using rule-based comparison logic.
- Identifies changed, new, unchanged, and out-of-scope requests.
- Creates preliminary task estimates and proposal drafts.
- Requires human review and approval. Nothing is automatically sent to clients.

## 2. Technologies

- Python
- FastAPI
- Requests and HTTPX
- Beautiful Soup and lxml
- Anthropic Python SDK
- python-dotenv
- pytest
- JSON and JSON Lines

## 3. Setup

Open a terminal in the project folder and activate the virtual environment:

```powershell
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
python -m pip install -r requirements.txt
```

For live Claude API calls, create a `.env` file with your own API key:

```text
ANTHROPIC_API_KEY=your_api_key_here
```

Never upload `.env` or share your API key.

## 4. Run the Project

Start the Knowledge Brain API:

```powershell
python -m uvicorn main:app --reload
```

Open the API documentation:

http://127.0.0.1:8000/docs

In another terminal, run the Inbox Agent:

```powershell
python inbox_agent.py
```

Run Meeting to Scope:

```powershell
python meeting_scope.py
```

Run the complete test suite:

```powershell
python -m pytest -v
```

## 5. Evaluation Results

Latest local evaluation results:

| Component | Passed | Failed | Result |
|---|---:|---:|---:|
| Task 1: Knowledge Brain | 17/20 | 3 | 85% |
| Task 2: Inbox Agent | 20/20 | 0 | 100% |
| Task 3: Meeting to Scope | 20/20 | 0 | 100% |
| Complete unit test suite | 49/49 | 0 | Passed |

These are local code and retrieval evaluation results. They do not establish production readiness or live AI accuracy.

## 6. Known Limitations

- Live Claude generation has not been verified because the Anthropic API account has insufficient credits.
- Search currently uses keyword matching; semantic and hybrid retrieval are not implemented.
- Task 1's unrelated-question case needs further evaluation through the `/answer` endpoint.
- Image references are extracted, but images are not visually interpreted.
- Inbox replies use templates and require human review.
- The 20-approval tracker records auto-send eligibility only; no automatic email sending is implemented.
- Meeting comparison is rule-based, not AI semantic comparison.
- Meeting requirements and preliminary estimates require human review.
- A scheduled daily sitemap synchronization workflow is not yet configured.

## 7. Project Files

- `ingest.py` - documentation ingestion
- `main.py` - Knowledge Brain API
- `claude_brain.py` - Claude answer generation
- `inbox_agent.py` - email classification and draft workflow
- `meeting_scope.py` - requirement extraction and scope workflow
- `eval_task1.py`, `eval_task2.py`, `eval_task3.py` - task evaluations
- `test_*.py` - automated tests
- `EVALS.md` - evaluation results and limitations
- `DESIGN.md` - architecture and design decisions
- `AI_LOG.md` - AI-assisted development record
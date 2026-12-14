
# AI Tech Consultant — Design Document

## 1. Overview

AI Tech Consultant is a Python prototype connecting three business workflows:

1. **Knowledge Brain:** Collects support articles and provides documentation search and question-answering endpoints.
2. **Inbox Agent:** Classifies customer emails, retrieves related documentation, prepares draft replies, and records human decisions.
3. **Meeting to Scope:** Extracts requirements from meeting transcripts, estimates development effort, and creates proposal drafts.

Tasks 2 and 3 use the Knowledge Brain API as their documentation retrieval source. The prototype emphasizes traceability, human review, and honest handling of unavailable or insufficient evidence.

## 2. System Architecture

```text
Brilliant Directories Support Sitemap
                 |
                 v
              ingest.py
       Sitemap and article crawler
                 |
                 v
          data/articles.json
                 |
                 v
               main.py
             FastAPI API
          /health /search /answer
                 |
          +------+------+
          |             |
          v             v
    inbox_agent.py  meeting_scope.py
          |             |
          v             v
   Email classification  Requirement extraction
   Knowledge search      Knowledge search
   Draft generation      Follow-up comparison
   Human decisions       Task estimation
          |             |
          v             v
     Inbox audit     Meeting output files
          |             |
          +------+------+
                 |
                 v
          Human review
```

The main implementation uses Python, FastAPI, Requests, BeautifulSoup, JSON storage, and pytest. Claude integration is implemented in `claude_brain.py`, but live generation could not be fully evaluated because the available Anthropic API account did not have sufficient credits.

## 3. Task 1 — Knowledge Brain

### 3.1 Data ingestion

`ingest.py` reads the Brilliant Directories Solution Center sitemap and downloads support article pages.

The crawler supports:
- Sitemap index and sitemap URL processing.
- Batched article processing.
- Retry attempts for temporary request failures.
- Checkpoint saving so progress can be recovered.
- Article content, headings, and image URL extraction.
- Sitemap `lastmod` information and refresh checks.
- Detection of articles removed from a successfully retrieved sitemap.

The latest crawl processed 1,560 sitemap URLs and saved 1,559 articles. One article failed to download. The saved article data is stored in `data/articles.json`.

The crawler extracts image URLs and associates them with article records. It does not yet understand image contents visually.

### 3.2 Retrieval and API

`main.py` provides a FastAPI application with:
- `/health` — checks API availability.
- `/search` — retrieves relevant support articles using keyword-based scoring.
- `/answer` — provides an answer workflow using retrieved evidence.

The current retrieval method uses keyword matching and gives additional weight to article-title matches. Search results include article information and source URLs.

The answer workflow can abstain when evidence is insufficient. Claude answer generation is available through `claude_brain.py` when the required API configuration and service access are available.

An offline extractive fallback is useful for local testing, but it is not treated as equivalent to AI-generated answers.

### 3.3 Security and reliability

The implementation includes:
- Prompt instructions treating retrieved documentation as untrusted reference material.
- Tests for prompt-injection handling.
- Limited error responses that avoid exposing internal exception details.
- Retry and checkpoint mechanisms in the crawler.

These safeguards reduce risk but do not guarantee complete protection against all attacks or failures.

## 4. Task 2 — Inbox Agent

`inbox_agent.py` processes customer emails through the following workflow:

1. Classifies an email into a category such as technical support, billing, account, or sales.
2. Assigns a priority using keyword-based rules.
3. Searches the Knowledge Brain API for relevant documentation.
4. Prepares a template-based draft reply.
5. Records the draft and human decision in audit records.

The project includes 50 sample customer emails in `data/sample_customer_emails.json`. Their classification tests passed.

Human decisions can be recorded as approved, edited, or rejected. Approved writing feedback can be retrieved to guide later drafts.

### Auto-send eligibility tracking

The prototype includes a 20-consecutive-approval eligibility tracker for each email category. An edited or rejected decision resets the counter.

Reaching the threshold marks a category as eligible for consideration. It does not activate automatic email sending. The prototype does not connect to an email provider or send customer messages.

The current reply generation uses templates rather than completed AI-generated, evidence-grounded responses. This remains a development limitation.

## 5. Task 3 — Meeting to Scope

`meeting_scope.py` processes meeting transcripts and creates structured requirement records.

The workflow:
1. Reads transcript files.
2. Extracts client statements as requirements.
3. Preserves source-line information for traceability.
4. Searches the Knowledge Brain for related documentation.
5. Estimates effort using an explicit hours-per-requirement assumption.
6. Produces scope, task breakdown, and proposal JSON files.

### Follow-up meeting handling

The prototype compares a follow-up transcript with the original requirements and identifies:
- Changed requirements.
- New requirements.
- Unchanged requirements confirmed by the client.
- Previous requirements not revisited.
- Out-of-scope requests requiring review.

The comparison currently uses rule-based text and keyword logic. It is not a semantic multi-agent comparison system and may require human correction.

The meeting output files are saved under `data/meeting_outputs/`. Proposal records require human approval, and the prototype does not send proposals to clients automatically.

Three sample meeting transcripts are included, covering two initial meetings and one follow-up meeting.

## 6. Key Design Decisions

- **Python:** Keeps the three workflows in one language and simplifies integration.
- **FastAPI:** Provides a lightweight interface between the Knowledge Brain and other components.
- **JSON storage:** Makes article data, audit records, and meeting outputs easy to inspect.
- **Incremental ingestion:** Reduces unnecessary article downloads.
- **Retries and checkpoints:** Improve crawler recovery after temporary failures.
- **Human approval:** Prevents drafts and proposals from being treated as authorized actions.
- **Audit records:** Preserve important workflow and review decisions.
- **Abstention:** Allows the answer workflow to avoid unsupported answers.
- **Explicit limitations:** Separates local test results from verified live AI performance.

## 7. Evaluation and Known Limitations

The latest complete automated test run passed **49 tests** using `python -m pytest -v`.

The separate task evaluation results are:

| Task | Passed | Total |
|---|---:|---:|
| Knowledge Brain | 17 | 20 |
| Inbox Agent | 20 | 20 |
| Meeting to Scope | 20 | 20 |

These are local evaluations, including mocked scenarios where applicable. They do not establish live model accuracy.

Known limitations:
- Retrieval currently uses keyword-based search rather than semantic or hybrid retrieval.
- Live Claude generation could not be fully evaluated because API credits were unavailable.
- Image URLs are extracted, but image contents are not visually interpreted.
- Daily scheduled sitemap synchronization is not implemented.
- Inbox replies use templates and there is no live email integration or automatic sending.
- The auto-send tracker measures approval sequences but does not independently measure reply quality.
- Meeting follow-up comparison is rule-based and needs human review.
- Model comparison, live response speed, and live API cost measurements were not completed.

Detailed evaluation results and failures are recorded in `EVALS.md`.

## 8. Future Improvements

1. Add semantic or hybrid document retrieval.
2. Improve relevance ranking and validate individual answer claims against sources.
3. Add visual understanding of article images.
4. Implement scheduled sitemap synchronization.
5. Develop evidence-grounded AI email replies and evaluate their quality.
6. Improve follow-up requirement comparison and estimation.
7. Add live model evaluations when API access is available.
8. Strengthen feedback-based improvements and proposal version tracking.
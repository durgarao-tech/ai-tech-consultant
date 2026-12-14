
# AI Development Log

## AI Coding Assistant

ChatGPT was used as an AI coding assistant during development. The developer reviewed suggestions, ran commands locally, inspected outputs, and tested the implementation before accepting changes.

## Five Important Prompts Used

The following prompts summarize actual development requests. They are paraphrased rather than presented as exact quotations.

1. Help build a Python documentation crawler that reads a support sitemap, downloads articles in batches, handles retries, and saves article content and metadata.
2. Help create a FastAPI application that searches stored support documentation and returns relevant article information and source URLs.
3. Help implement a Claude-based answer workflow with evidence-based responses, abstention when evidence is insufficient, safe error handling, and prompt-injection safeguards.
4. Help build an Inbox Agent that classifies customer emails, retrieves Knowledge Brain results, prepares draft replies, and records human approval or rejection.
5. Help build a Meeting-to-Scope workflow that extracts requirements from transcripts, compares follow-up meetings, estimates effort, and creates proposal drafts requiring human approval.

## Rejected Implementation Approach

**Area:** Meeting-to-Scope follow-up comparison.

**Problem identified:** An earlier comparison approach did not reliably distinguish changed requirements, unchanged requirements, new requests, and out-of-scope requests.

**Decision:** The earlier approach was not accepted as sufficient. The comparison logic was improved to identify these categories separately, preserve previous requirements that were not revisited, and flag results for human review.

**Verification:** The updated implementation was tested using the follow-up meeting transcript. The Task 3 evaluation passed 20 of 20 cases, and its 10 unit tests passed.

This is a record of a rejected implementation approach, not a verbatim AI-generated answer.

## Verification and Limitations

The latest complete automated test run passed **49 tests** using:

`python -m pytest -v`

Task-level evaluation results:

- Knowledge Brain: 17/20.
- Inbox Agent: 20/20.
- Meeting to Scope: 20/20.

Live Claude answer generation could not be fully verified because the available Anthropic API account had insufficient credits. Mocked tests and local evaluations do not establish live AI accuracy.

The developer reviewed and tested the implementation locally. The project still has limitations documented in `DESIGN.md` and `EVALS.md`.
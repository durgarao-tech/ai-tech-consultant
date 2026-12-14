
# Evaluation Report

**Project:** AI Tech Consultant  
**Latest verification date:** 13 December 2026  
**Environment:** Python 3.13.12, Windows 10, local virtual environment

## 1. Evaluation Approach

The project uses pytest for automated testing and separate evaluation scripts for the three assignment tasks.

The evaluations cover:
- Knowledge Brain document retrieval and answer handling.
- Inbox classification, priority, feedback, and human-review behavior.
- Meeting requirement extraction, follow-up comparison, estimates, and approval safety.

Some tests use mocked responses. Passing a mocked test verifies the tested code path; it does not prove live AI accuracy or production readiness.

## 2. Latest Automated Test Results

Command:

```powershell
python -m pytest -v
```

**Latest result: 49 tests passed, 0 failed.**

| Test area | Result |
|---|---:|
| Knowledge Brain, Claude handling, API, and security | Passed |
| Inbox Agent and sample email tests | Passed |
| Meeting to Scope tests | Passed |
| Complete project test suite | 49/49 passed |

## 3. Task-Level Evaluation Results

| Task | Evaluation cases | Passed | Failed | Pass rate |
|---|---:|---:|---:|---:|
| Task 1: Knowledge Brain | 20 | 17 | 3 | 85% |
| Task 2: Inbox Agent | 20 | 20 | 0 | 100% |
| Task 3: Meeting to Scope | 20 | 20 | 0 | 100% |

Evaluation scripts:
- `eval_task1.py`
- `eval_task2.py`
- `eval_task3.py`

Machine-readable results:
- `task1_eval_results.json`
- `task2_eval_results.json`
- `task3_eval_results.json`

Task 1 and Task 2 results are recorded from their local evaluations. Task 3 was rerun after the follow-up comparison improvements on 13 December 2026.

## 4. Task 1 — Knowledge Brain

**Evaluation:** 20 cases; 17 passed; 3 failed.

The retrieval evaluation checks whether expected terms appear in the top-five search results.

### Observed failures

1. Email management: relevant email-related articles appeared, but the expected keyword criterion was not satisfied.
2. Create users: the API Reference - Users article appeared, but the expected keyword criterion was not satisfied.
3. Unrelated question: keyword search returned support articles for an unrelated weather question.

### Separate abstention check

Question: `What is the weather on Mars today`

Observed `/answer` behavior:
- Status: `abstained`
- Answer: `I could not find enough relevant evidence in the documentation.`
- Sources: empty list

This separate answer-endpoint check passed. It is not counted as a passing retrieval case.

### Limitations

The current retrieval implementation uses keyword matching. Semantic and hybrid retrieval are not implemented. The evaluation measures retrieval criteria, not full answer correctness. Live Claude generation has not been verified because the Anthropic API account has insufficient credits.

## 5. Task 2 — Inbox Agent

**Evaluation:** 20 cases; 20 passed.

The local evaluation covers email classification, priority handling, missing evidence, API failure, citations, and human approval or rejection behavior.

### Improvement identified

An earlier evaluation passed 18 of 20 cases. The critical and security cases received high priority but were incorrectly classified as general. Technical-support keywords were updated to include relevant terms such as critical, system down, and security breach. The evaluation was rerun and all 20 cases passed.

### Feedback and auto-send eligibility

The implementation tracks consecutive unchanged approvals separately by email category. It reaches an eligibility threshold after 20 unchanged approvals. Edited or rejected drafts reset the counter.

This is only an eligibility tracker. Actual automatic email sending, independent quality monitoring, and automatic revocation based on measured quality drops are not implemented. Human review remains required.

### Limitations

Drafts are template-based rather than verified live AI-generated responses. Tests use local examples and mocked evidence for selected scenarios. Production email integration and live end-to-end operation have not been verified.

The project includes 50 sample customer emails for classification testing.

## 6. Task 3 — Meeting to Scope

**Latest evaluation:** 20 cases; 20 passed.  
**Unit tests:** 10 passed.

The evaluation covers:
- Empty and invalid transcript handling.
- Transcript source-line tracking.
- Human-review requirements.
- Follow-up requirement comparison.
- Estimate calculations and assumptions.
- Approval and rejection audit safety.
- Knowledge Brain API success and unavailable behavior.

### Follow-up meeting behavior

The current implementation compares client statements against previous requirements using rule-based matching and specific follow-up rules. It identifies changed, new, unchanged, and out-of-scope requests in the tested scenarios.

The revised proposal is marked as requiring human approval. No proposal is automatically sent to a client.

### Limitations

This is not a multi-agent AI implementation. It does not provide reliable general-purpose semantic understanding of arbitrary meeting transcripts. Complex changes may require human correction. Estimates use a simple hours-per-requirement assumption and are preliminary.

## 7. Model Comparison, Quality, Cost, and Speed

A valid live model comparison has not been completed.

The Anthropic API account returned an insufficient-credit error. Therefore:

| Measurement | Current status |
|---|---|
| Live Claude quality | Not measured |
| Comparison between multiple AI models | Not performed |
| Live API cost per task | Not measured |
| Live model response speed | Not measured |
| Local test execution | Verified |
| Local rule-based and keyword evaluation | Verified through recorded test results |

No model-quality, API-cost, or live-response-speed figures are claimed.

Local test results must not be treated as a comparison between AI models.

## 8. Security and Human Review

The automated tests include checks for:
- Prompt-injection text treated as untrusted evidence.
- Unsupported questions receiving an abstention response.
- API error details not being exposed.
- Source references being returned.
- Email approval not automatically sending messages.
- Meeting approval decisions being recorded without external actions.

These tests cover selected safeguards and do not prove complete security against every possible attack.

## 9. Improvement Plan

1. Improve keyword retrieval relevance and investigate the remaining Task 1 failures.
2. Add semantic or hybrid retrieval.
3. Evaluate citation accuracy and answer correctness.
4. Add actual multimodal image understanding.
5. Implement and test scheduled sitemap synchronization.
6. Improve evidence-grounded email drafts and feedback evaluation.
7. Add robust semantic meeting requirement comparison and proposal version history.
8. Perform live model comparison and measure quality, cost, and speed when model access is available.
9. Expand end-to-end testing with real integrations.

## 10. Overall Conclusion

All 49 current automated project tests passed. The three task-level evaluations recorded 17/20, 20/20, and 20/20 respectively.

The project demonstrates working local prototypes for documentation retrieval, email drafting, and meeting-to-scope processing. However, live AI generation, semantic retrieval, multimodal image understanding, scheduled synchronization, production integrations, and model benchmarking remain incomplete or unverified.

The results in this report describe the tested local implementation and its limitations. They do not claim production readiness.
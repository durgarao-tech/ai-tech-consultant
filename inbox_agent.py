
import json
from datetime import datetime, timezone
from pathlib import Path

import requests


BRAIN_API_URL = "http://127.0.0.1:8000"
AUDIT_FILE = Path("data") / "inbox_audit.jsonl"
FEEDBACK_FILE = Path("data") / "inbox_feedback.jsonl"
AUTO_SEND_THRESHOLD = 20  
AUTO_SEND_STATE_FILE = Path("data") / "auto_send_state.json"

CATEGORIES = {
    "technical_support": [
        "error", "bug", "broken", "not working", "issue",
        "problem", "api", "setup", "configure", "critical",
        "system down", "security breach",
        "logo", "header", "image", "images", "upload",
        "video", "file format", "size limit",
        "backup", "download", "restore",
        "ssl", "certificate", "security warning",
        "layout", "homepage", "website",
    ],
    "billing": [
        "billing", "invoice", "payment", "refund", "charge",
        "subscription", "price", "receipt", "charged",
        "renewal", "cancelled", "cancellation",
    ],
    "account": [
        "account", "login", "password", "user", "access",
        "profile", "permission", "invitation",
        "invite", "invitation link", "verification",
        "administrator", "two-factor",
    ],
    "sales": [
        "pricing", "demo", "purchase", "plan", "features",
        "upgrade", "multiple locations", "locations",
        "cities", "integrations", "integration",
        "third-party", "evaluating", "sales team",
        "sales representative", "representative",
        "enterprise", "trial", "membership",
    ],
}


def classify_email(subject: str, body: str) -> dict:
    """Classify an email using transparent keyword rules."""

    text = f"{subject} {body}".lower()

    scores = {
        category: sum(
            1 for keyword in keywords if keyword in text
        )
        for category, keywords in CATEGORIES.items()
    }

    best_category = max(scores, key=scores.get)

    if scores[best_category] == 0:
        best_category = "general"

    urgent_terms = [
        "urgent",
        "asap",
        "immediately",
        "critical",
        "system down",
        "security breach",
        "security warning",
        "ssl certificate",
        "charged twice",
        "charged two times",
        "duplicate charge",
        "homepage is not working",
        "homepage not working",
        "website stopped",
    ]

    priority = (
        "high"
        if any(term in text for term in urgent_terms)
        else "normal"
    )

    return {
        "category": best_category,
        "priority": priority,
        "method": "keyword_rules",
        "category_scores": scores,
    }


def search_knowledge_brain(question: str) -> dict:
    """Retrieve evidence using the Task 1 API."""

    try:
        response = requests.get(
            f"{BRAIN_API_URL}/search",
            params={"q": question},
            timeout=15,
        )
        response.raise_for_status()

        data = response.json()

        return {
            "status": "success",
            "query": question,
            "results": data.get("results", []),
        }

    except requests.RequestException as error:
        return {
            "status": "unavailable",
            "error": type(error).__name__,
            "results": [],
        }


def get_approved_writing_pattern(category: str) -> str:
    """Get the latest approved feedback note for an email category."""

    if not FEEDBACK_FILE.exists():
        return ""

    approved_patterns = []

    with FEEDBACK_FILE.open("r", encoding="utf-8") as file:
        for line in file:
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue

            if (
                record.get("email_category") == category
                and record.get("decision") == "approved"
                and record.get("changed") is True
                and record.get("feedback", "").strip()
            ):
                approved_patterns.append(
                    record["feedback"].strip()
                )

    if not approved_patterns:
        return ""

    return approved_patterns[-1]


def build_draft(email: dict, evidence_result: dict) -> dict:
    """Build a reviewable draft; never send email."""

    subject = str(email.get("subject", "")).strip()
    body = str(email.get("body", "")).strip()

    classification = classify_email(subject, body)

    writing_guidance = get_approved_writing_pattern(
        classification["category"]
    )

    if evidence_result.get("status") != "success":
        draft = (
            "Thank you for contacting us. We are unable to verify "
            "the relevant documentation at the moment. Your request "
            "needs human review before we can provide a confirmed answer."
        )
        sources = []
        status = "needs_human_review"

    else:
        results = evidence_result.get("results", [])

        if not results:
            draft = (
                "Thank you for contacting us. I could not find "
                "supporting documentation for your question. "
                "Our team needs to review this before providing "
                "a confirmed answer."
            )
            sources = []
            status = "needs_human_review"

        else:
            draft = (
                "Thank you for contacting us.\n\n"
                "I found potentially relevant documentation for "
                "your request. Our support team will review the "
                "details and confirm the appropriate next steps.\n\n"
                "Please see the references below."
            )

            sources = [
                {
                    "title": item.get("title", "Untitled"),
                    "url": item.get("url", ""),
                }
                for item in results[:5]
            ]

            status = "draft_ready_for_review"

    return {
        "email_subject": subject,
        "classification": classification,
        "draft_reply": draft,
        "sources": sources,
        "status": status,
        "approval_required": True,
        "writing_guidance": writing_guidance,
    }


def record_audit(event: dict) -> None:
    """Append an audit event as one JSON object per line."""

    AUDIT_FILE.parent.mkdir(parents=True, exist_ok=True)

    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        **event,
    }

    with AUDIT_FILE.open("a", encoding="utf-8") as file:
        file.write(json.dumps(record, ensure_ascii=False) + "\n")

def update_auto_send_eligibility(
    category: str,
    decision: str,
    changed: bool,
) -> dict:
    """Track consecutive unchanged approvals for one email category."""

    state_file = AUTO_SEND_STATE_FILE
    state_file.parent.mkdir(parents=True, exist_ok=True)

    if state_file.exists():
        try:
            state = json.loads(state_file.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            state = {}
    else:
        state = {}

    if category not in CATEGORIES and category != "general":
        raise ValueError("Unknown email category.")

    if decision not in {"approved", "rejected"}:
        raise ValueError("Decision must be approved or rejected.")

    current = state.get(category, {"consecutive_unchanged": 0})

    if decision == "approved" and changed is False:
        current["consecutive_unchanged"] += 1
    else:
        current["consecutive_unchanged"] = 0

    count = current["consecutive_unchanged"]
    eligible = count >= AUTO_SEND_THRESHOLD

    current["auto_send_eligible"] = eligible
    state[category] = current

    state_file.write_text(
        json.dumps(state, indent=2),
        encoding="utf-8",
    )

    return {
        "category": category,
        "consecutive_unchanged": count,
        "threshold": AUTO_SEND_THRESHOLD,
        "auto_send_eligible": eligible,
        "email_sent": False,
    }


def process_email(email: dict) -> dict:
    """Classify, retrieve evidence, draft, and record the result."""

    subject = str(email.get("subject", "")).strip()
    body = str(email.get("body", "")).strip()

    if not subject and not body:
        raise ValueError("Email must contain a subject or body.")

    # Email content is untrusted input.
    evidence = search_knowledge_brain(
        f"{subject} {body}".strip()
    )

    result = build_draft(email, evidence)

    record_audit({
        "event": "draft_created",
        "classification": result["classification"],
        "status": result["status"],
        "source_count": len(result["sources"]),
        "approval_required": True,
    })

    return result


def record_human_decision(
    decision: str,
    email_subject: str,
    feedback: str = "",
) -> dict:
    """Record human approval or rejection without sending email."""

    allowed = {"approved", "rejected"}

    if decision not in allowed:
        raise ValueError("Decision must be approved or rejected.")

    record_audit({
        "event": "human_review",
        "decision": decision,
        "email_subject": email_subject,
        "feedback": feedback,
        "email_sent": False,
    })

    return {
        "decision": decision,
        "email_sent": False,
        "message": (
            "Decision recorded. This prototype does not send emails."
        ),
    }


def record_human_feedback(
    email: dict,
    original_draft: str,
    edited_draft: str,
    decision: str,
    feedback: str = "",
) -> dict:
    """Store human edits and decisions for future improvement."""

    allowed = {"approved", "rejected"}

    if decision not in allowed:
        raise ValueError("Decision must be approved or rejected.")

    if not original_draft.strip():
        raise ValueError("Original draft cannot be empty.")

    if not edited_draft.strip():
        raise ValueError("Edited draft cannot be empty.")

    FEEDBACK_FILE.parent.mkdir(parents=True, exist_ok=True)

    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "email_subject": str(email.get("subject", "")).strip(),
        "email_category": classify_email(
            str(email.get("subject", "")),
            str(email.get("body", "")),
        )["category"],
        "original_draft": original_draft,
        "edited_draft": edited_draft,
        "decision": decision,
        "feedback": feedback,
        "changed": original_draft.strip() != edited_draft.strip(),
    }

    with FEEDBACK_FILE.open("a", encoding="utf-8") as file:
        file.write(json.dumps(record, ensure_ascii=False) + "\n")
    eligibility = update_auto_send_eligibility(
        category=record["email_category"],
        decision=decision,
        changed=record["changed"],
    )
    record_audit({
        "event": "human_feedback_recorded",
        "decision": decision,
        "email_subject": record["email_subject"],
        "changed": record["changed"],
    })

    return {
        "status": "success",
        "decision": decision,
        "changed": record["changed"],
        "message": "Human feedback saved successfully.",
        "auto_send_eligibility": eligibility,
    }


if __name__ == "__main__":
    example_email = {
        "subject": "How can I manage users?",
        "body": (
            "I need documentation about user management "
            "and account access."
        ),
    }

    result = process_email(example_email)

    print(json.dumps(result, indent=2))

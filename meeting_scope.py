import json
import re
from datetime import datetime, timezone
from pathlib import Path

import requests

BRAIN_API_URL = "http://127.0.0.1:8000"
AUDIT_FILE = Path("data") / "meeting_scope_audit.jsonl"
MEETINGS_DIR = Path("data") / "meetings"
OUTPUT_DIR = Path("data") / "meeting_outputs"


def search_knowledge_brain(question):
    """Search Task 1 for documentation related to a requirement."""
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
            "results": data.get("results", []),
        }
    except requests.RequestException as error:
        return {
            "status": "unavailable",
            "error": type(error).__name__,
            "results": [],
        }


def check_product_setting(setting_question):
    """Check whether documentation mentions a requested product setting."""
    result = search_knowledge_brain(setting_question)

    if result["status"] != "success":
        return {
            "status": "unavailable",
            "question": setting_question,
            "answer": "Unable to verify the setting.",
            "sources": [],
            "human_review_required": True,
        }

    sources = result["results"][:3]

    if not sources:
        return {
            "status": "not_found",
            "question": setting_question,
            "answer": "No supporting documentation was found.",
            "sources": [],
            "human_review_required": True,
        }

    return {
        "status": "evidence_found",
        "question": setting_question,
        "answer": (
            "Related documentation was found. "
            "A human must verify whether it confirms the setting."
        ),
        "sources": [
            {
                "title": source.get("title", "Untitled"),
                "url": source.get("url", ""),
            }
            for source in sources
        ],
        "human_review_required": True,
    }


def load_meeting_transcripts(directory=MEETINGS_DIR):
    """Load all meeting transcript text files in filename order."""
    directory = Path(directory)

    if not directory.exists():
        raise FileNotFoundError(
            f"Meeting directory does not exist: {directory}"
        )

    files = sorted(directory.glob("*.txt"))

    if not files:
        raise ValueError("No meeting transcript files were found.")

    meetings = []

    for file_path in files:
        transcript = file_path.read_text(encoding="utf-8")

        if not transcript.strip():
            continue

        meetings.append({
            "meeting_name": file_path.stem,
            "file_name": file_path.name,
            "transcript": transcript,
        })

    if not meetings:
        raise ValueError("All meeting transcript files are empty.")

    return meetings


def extract_requirements(transcript, meeting_name="Meeting 1"):
    """Extract client statements that may contain requirements.

    This is a rule-based first pass. Human review is still required.
    """
    if not transcript or not transcript.strip():
        raise ValueError("Meeting transcript cannot be empty.")

    requirements = []
    allowed_speakers = {"client", "customer"}

    skip_phrases = (
        "please share the proposal",
        "thank you",
        "that sounds good",
        "we will prepare",
        "we will confirm",
        "do you need",
        "what information should",
        "who will use",
        "what are the main problems",
        "how should",
        "what is your expected",
        "are the original",
    )

    for line_number, line in enumerate(transcript.splitlines(), start=1):
        text = line.strip()

        if not text:
            continue

        clean_text = text.replace("**", "").strip()

        if clean_text.startswith("#"):
            continue

        if clean_text.lower().startswith(
            ("project:", "date:", "related meeting:")
        ):
            continue

        match = re.match(
            r"^(client|customer)\s*:\s*(.+)$",
            clean_text,
            re.IGNORECASE,
        )

        if not match:
            continue

        speaker = match.group(1).lower()
        statement = match.group(2).strip()

        # Remove simple confirmation words before the actual requirement.
        statement = re.sub(
            r"^(yes|no|correct)\s*[,.]?\s*",
            "",
            statement,
            flags=re.IGNORECASE,
        ).strip()

        lower_statement = statement.lower()

        if speaker not in allowed_speakers or not statement:
            continue

        if any(phrase in lower_statement for phrase in skip_phrases):
            continue

        if lower_statement in {
            "yes",
            "no",
            "correct",
            "thank you",
            "that is fine",
        }:
            continue

        requirements.append({
            "id": f"REQ-{len(requirements) + 1:03d}",
            "meeting": meeting_name,
            "source_line": line_number,
            "source_text": clean_text,
            "type": "needs_review",
            "classification": "unclassified_needs_review",
            "requirement": statement,
            "confidence": "not_assessed",
            "classification_requires_human_review": True,
        })

    return requirements


def build_scope(transcript, meeting_name="Meeting 1"):
    """Build an initial scope draft with evidence from the Knowledge Brain."""
    requirements = extract_requirements(transcript, meeting_name)
    evidence = []

    for requirement in requirements:
        result = search_knowledge_brain(requirement["requirement"])
        requirement["knowledge_status"] = result["status"]

        if result["status"] == "success":
            sources = result["results"][:3]

            requirement["knowledge_sources"] = [
                {
                    "title": source.get("title", "Untitled"),
                    "url": source.get("url", ""),
                }
                for source in sources
            ]

            evidence.extend(requirement["knowledge_sources"])
        else:
            requirement["knowledge_sources"] = []

    return {
        "meeting": meeting_name,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "requirements": requirements,
        "scope_status": "draft_requires_human_review",
        "estimate": {
            "status": "not_estimated",
            "reason": "Effort must be estimated after requirements are reviewed.",
        },
        "knowledge_sources": evidence,
        "approval_required": True,
    }


def compare_meetings(previous_requirements, follow_up_transcript):
    """
    Compare original requirements with client statements from a follow-up.

    This is a conservative rule-based comparison.
    All proposed changes require human review.
    """
    if not follow_up_transcript or not follow_up_transcript.strip():
        raise ValueError("Follow-up transcript cannot be empty.")

    client_statements = []

    for line_number, line in enumerate(
        follow_up_transcript.splitlines(), start=1
    ):
        clean_text = line.strip().replace("**", "")

        match = re.match(
            r"^(client|customer)\s*:\s*(.+)$",
            clean_text,
            re.IGNORECASE,
        )

        if not match:
            continue

        statement = match.group(2).strip()
        lower_statement = statement.lower()

        # Ignore meeting introductions and proposal requests.
        if any(phrase in lower_statement for phrase in (
            "we reviewed the first scope proposal",
            "please share the revised proposal",
            "please share the proposal",
            "that is fine",
        )):
            continue

        client_statements.append({
            "source_line": line_number,
            "text": statement,
            "lower": lower_statement,
        })

    changes = []
    used_previous_ids = set()
    next_id = len(previous_requirements) + 1

    def find_previous(keywords):
        for item in previous_requirements:
            if item["id"] in used_previous_ids:
                continue

            old_text = (
                item.get("requirement", "")
                + " "
                + item.get("source_text", "")
            ).lower()

            if all(keyword in old_text for keyword in keywords):
                return item

        return None

    def add_change(change_type, statement, previous=None):
        nonlocal next_id

        record = {
            "change": change_type,
            "source_line": statement["source_line"],
            "text": statement["text"],
            "confidence": "rule_based_needs_review",
            "requires_human_review": True,
        }

        if previous:
            record["previous_requirement_id"] = previous["id"]
            record["previous_version"] = previous.get("source_text")
            used_previous_ids.add(previous["id"])

        if change_type != "unchanged":
            record["proposed_id"] = f"REQ-{next_id:03d}"
            next_id += 1

        changes.append(record)

    for statement in client_statements:
        text = statement["lower"]

        # Out-of-scope CRM migration.
        if (
            "migrate" in text
            and ("crm" in text or "historical customer records" in text)
        ):
            add_change("out_of_scope_needs_review", statement)
            continue

        # Changed user roles.
        if "two roles" in text or (
            "admin and staff" in text and "roles" in text
        ):
            previous = find_previous(["admin", "manager", "staff"])
            add_change(
                "new_or_changed_needs_review", statement, previous
            )
            continue

        # Changed role permissions.
        if (
            "full access" in text
            and "export" in text
            and "manage users" in text
        ):
            previous = find_previous(["managers", "reports", "staff"])
            add_change(
                "new_or_changed_needs_review", statement, previous
            )
            continue

        # New CSV export fields.
        if (
            "csv export" in text
            and ("membership status" in text or "membership type" in text)
        ):
            previous = find_previous(["export", "csv"])
            add_change(
                "new_or_changed_needs_review", statement, previous
            )
            continue

        # New audit log.
        if "audit log" in text:
            add_change("new_or_changed_needs_review", statement)
            continue

        # The client confirms these original features remain unchanged.
        if "keep those features unchanged" in text:
            unchanged_requirements = [
                ["name", "email", "phone"],
                ["search", "members"],
                ["email notification"],
            ]

            for keywords in unchanged_requirements:
                previous = find_previous(keywords)

                if previous:
                    add_change("unchanged", statement, previous)

            continue

        # General exact-text comparison for unchanged requirements.
        normalized_text = " ".join(text.split())
        previous = None

        for item in previous_requirements:
            old_text = " ".join(
                item.get("requirement", "").lower().split()
            )

            if (
                item["id"] not in used_previous_ids
                and normalized_text == old_text
            ):
                previous = item
                break

        if previous:
            add_change("unchanged", statement, previous)
        else:
            # Other statements are not automatically classified.
            add_change("new_or_changed_needs_review", statement)

    return {
        "changes": changes,
        "unmatched_previous_requirements": [
            item["id"]
            for item in previous_requirements
            if item["id"] not in used_previous_ids
        ],
        "requires_human_review": True,
        "method": "rule_based_client_statement_comparison",
    }


def create_estimate(requirements, hours_per_requirement=4):
    """Create a rough estimate using an explicit planning assumption."""
    if hours_per_requirement <= 0:
        raise ValueError("Hours per requirement must be greater than zero.")

    count = len(requirements)
    estimated_hours = count * hours_per_requirement

    return {
        "status": "preliminary",
        "requirement_count": count,
        "assumed_hours_per_requirement": hours_per_requirement,
        "estimated_hours": estimated_hours,
        "assumption": (
            "The hours-per-requirement value is an illustrative assumption. "
            "A developer must review complexity, dependencies, and testing."
        ),
        "approval_required": True,
    }


def create_task_breakdown(requirements):
    """Create preliminary development tasks with individual hour assumptions."""
    tasks = []

    for index, requirement in enumerate(requirements, start=1):
        tasks.append({
            "task_id": f"TASK-{index:03d}",
            "requirement_id": requirement.get("id", f"REQ-{index:03d}"),
            "description": requirement.get(
                "requirement", requirement.get("source_text", "")
            ),
            "estimated_hours": 4,
            "estimate_type": "illustrative_assumption",
            "human_review_required": True,
        })

    return {
        "tasks": tasks,
        "total_estimated_hours": sum(
            task["estimated_hours"] for task in tasks
        ),
        "status": "preliminary",
        "approval_required": True,
    }


def generate_proposal(project_name, scope, task_breakdown):
    """Create a client-ready proposal draft; never send it automatically."""
    return {
        "proposal_name": project_name,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "sections": {
            "project_overview": (
                f"Proposed solution for {project_name}. "
                "This draft is based on the recorded meeting discussion."
            ),
            "requirements": scope["requirements"],
            "tasks": task_breakdown["tasks"],
            "estimated_hours": task_breakdown["total_estimated_hours"],
            "assumptions": [
                "All requirements require client confirmation.",
                "Task hours are preliminary estimates.",
                "External integrations require separate technical review.",
            ],
            "exclusions": [
                "Unapproved out-of-scope requests.",
                "Work not confirmed in the approved scope.",
            ],
        },
        "status": "draft_requires_human_approval",
        "approval_required": True,
        "sent_to_client": False,
    }


def save_meeting_outputs(meeting_name, scope, task_breakdown, proposal):
    """Save scope, task breakdown, and proposal drafts as JSON files."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    safe_name = re.sub(
        r"[^a-zA-Z0-9_-]+",
        "_",
        meeting_name.lower(),
    ).strip("_")

    outputs = {
        "scope": scope,
        "task_breakdown": task_breakdown,
        "proposal": proposal,
    }

    for output_name, data in outputs.items():
        output_file = OUTPUT_DIR / f"{safe_name}_{output_name}.json"

        with output_file.open("w", encoding="utf-8") as file:
            json.dump(data, file, indent=2, ensure_ascii=False)

    return {
        "saved_files": [
            str(OUTPUT_DIR / f"{safe_name}_{name}.json")
            for name in outputs
        ],
        "approval_required": True,
    }


def build_all_meetings():
    """Load all transcripts and build a draft scope for each meeting."""
    meetings = load_meeting_transcripts()
    results = []

    for meeting in meetings:
        scope = build_scope(
            meeting["transcript"],
            meeting["meeting_name"],
        )

        results.append({
            "meeting_name": meeting["meeting_name"],
            "file_name": meeting["file_name"],
            "scope": scope,
        })

    return results


def record_audit(event):
    """Append one audit event to a JSON Lines file."""
    AUDIT_FILE.parent.mkdir(parents=True, exist_ok=True)

    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        **event,
    }

    with AUDIT_FILE.open("a", encoding="utf-8") as file:
        file.write(json.dumps(record) + "\n")


def record_approval(decision, proposal_name, feedback=""):
    """Record a human decision; this does not send the proposal."""
    if decision not in {"approved", "rejected"}:
        raise ValueError("Decision must be 'approved' or 'rejected'.")

    record_audit({
        "event": "proposal_review",
        "proposal_name": proposal_name,
        "decision": decision,
        "feedback": feedback,
        "external_action_taken": False,
    })

    return {
        "decision": decision,
        "external_action_taken": False,
        "message": "Decision recorded. No proposal was sent externally.",
    }


if __name__ == "__main__":
    meetings = load_meeting_transcripts()

    print(f"Loaded {len(meetings)} meeting transcript(s).")

    meeting_scopes = {}
    follow_up_meetings = []

    # First, process the original and independent meetings.
    for meeting in meetings:
        meeting_name = meeting["meeting_name"]
        file_name = meeting["file_name"].lower()

        if "followup" in file_name or "follow-up" in file_name:
            follow_up_meetings.append(meeting)
            continue

        scope = build_scope(
            meeting["transcript"],
            meeting_name,
        )

        meeting_scopes[file_name] = scope

        task_breakdown = create_task_breakdown(
            scope["requirements"]
        )

        proposal = generate_proposal(
            meeting_name,
            scope,
            task_breakdown,
        )

        saved = save_meeting_outputs(
            meeting_name,
            scope,
            task_breakdown,
            proposal,
        )

        record_audit({
            "event": "scope_draft_created",
            "meeting": meeting_name,
            "requirement_count": len(scope["requirements"]),
            "approval_required": True,
            "saved_files": saved["saved_files"],
        })

        print(f"\n{meeting_name}")
        print(f"Requirements: {len(scope['requirements'])}")
        print(f"Estimated hours: {task_breakdown['total_estimated_hours']}")

    # Next, process follow-up meetings against Meeting 1.
    original_scope = next(
        (
            scope
            for file_name, scope in meeting_scopes.items()
            if "meeting_1_initial" in file_name
        ),
        None,
    )

    if follow_up_meetings and original_scope is None:
        raise ValueError(
            "Cannot process follow-up: original Meeting 1 scope not found."
        )

    for meeting in follow_up_meetings:
        meeting_name = meeting["meeting_name"]
        transcript = meeting["transcript"]

        comparison = compare_meetings(
            original_scope["requirements"],
            transcript,
        )

        # Identify original requirements that have changed.
        changed_by_id = {
            item["previous_requirement_id"]: item
            for item in comparison["changes"]
            if item["change"] == "new_or_changed_needs_review"
            and item.get("previous_requirement_id")
        }

        unchanged_ids = {
            item["previous_requirement_id"]
            for item in comparison["changes"]
            if item["change"] == "unchanged"
            and item.get("previous_requirement_id")
        }

        revised_requirements = []

        # Preserve original requirements, replacing changed versions.
        for original in original_scope["requirements"]:
            requirement = dict(original)

            if original["id"] in changed_by_id:
                change = changed_by_id[original["id"]]

                requirement["requirement"] = change["text"]
                requirement["source_text"] = "Client: " + change["text"]
                requirement["follow_up_status"] = "changed_needs_review"

            elif original["id"] in unchanged_ids:
                requirement["follow_up_status"] = "unchanged_confirmed"

            else:
                requirement["follow_up_status"] = "carried_forward_not_revisited"

            revised_requirements.append(requirement)

        # Add genuinely new requirements. Keep out-of-scope items separate.
        new_requirements = []

        for change in comparison["changes"]:
            if (
                change["change"] == "new_or_changed_needs_review"
                and not change.get("previous_requirement_id")
            ):
                new_requirement = {
                    "id": change["proposed_id"],
                    "meeting": meeting_name,
                    "source_line": change["source_line"],
                    "source_text": "Client: " + change["text"],
                    "requirement": change["text"],
                    "type": "needs_review",
                    "classification": "new_needs_review",
                    "confidence": "not_assessed",
                    "classification_requires_human_review": True,
                    "follow_up_status": "new_needs_review",
                    "knowledge_status": "not_checked",
                    "knowledge_sources": [],
                }

                revised_requirements.append(new_requirement)
                new_requirements.append(new_requirement)

        # Keep out-of-scope requests separate from approved scope items.
        out_of_scope = [
            item
            for item in comparison["changes"]
            if item["change"] == "out_of_scope_needs_review"
        ]

        follow_up_comparison = {
            "method": comparison["method"],
            "changes": comparison["changes"],
            "unchanged_requirement_ids": sorted(unchanged_ids),
            "changed_requirement_ids": sorted(changed_by_id.keys()),
            "new_requirements": new_requirements,
            "out_of_scope_requests": out_of_scope,
            "unmatched_previous_requirements": (
                comparison["unmatched_previous_requirements"]
            ),
            "requires_human_review": True,
        }

        revised_scope = {
            **original_scope,
            "meeting": meeting_name,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "requirements": revised_requirements,
            "follow_up_comparison": follow_up_comparison,
            "scope_status": "revised_draft_requires_human_review",
            "approval_required": True,
        }

        task_breakdown = create_task_breakdown(
            revised_requirements
        )

        proposal = generate_proposal(
            meeting_name,
            revised_scope,
            task_breakdown,
        )

        proposal["sections"]["follow_up_comparison"] = (
            follow_up_comparison
        )

        saved = save_meeting_outputs(
            meeting_name,
            revised_scope,
            task_breakdown,
            proposal,
        )

        record_audit({
            "event": "follow_up_scope_revised",
            "meeting": meeting_name,
            "original_meeting": "Meeting 1",
            "changed_count": len(changed_by_id),
            "new_count": len(new_requirements),
            "out_of_scope_count": len(out_of_scope),
            "approval_required": True,
            "saved_files": saved["saved_files"],
        })

        print(f"\n{meeting_name} - Revised scope")
        print(f"Revised requirements: {len(revised_requirements)}")
        print(f"Changed: {len(changed_by_id)}")
        print(f"New: {len(new_requirements)}")
        print(f"Out of scope: {len(out_of_scope)}")
        print(f"Estimated hours: {task_breakdown['total_estimated_hours']}")

        print("Saved files:")
        for file_path in saved["saved_files"]:
            print(f" - {file_path}")

    print("\nDraft processing completed.")
    print("Human approval is required. Nothing was sent to clients.")
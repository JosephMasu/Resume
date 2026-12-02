"""Human review: checking the user's replies to the two review pauses."""

from typing import Any

from pydantic import BaseModel, ValidationError

from resume.schemas.application import (
    ApplicationField,
    ApplicationFieldType,
    ApplicationPreparation,
)

MAX_REVISIONS = 3


class ReviewDecision(BaseModel):
    """Reply to the review_documents pause.

    action: "approve" | "revise" | "cancel"
    For "revise", give feedback for the resume, the cover letter, or both.
    """

    action: str
    resume_feedback: str = ""
    letter_feedback: str = ""


def parse_decision(reply: Any, revisions_left: int) -> tuple[ReviewDecision | None, str]:
    """Return (decision, error). error is "" when the reply is valid."""
    try:
        d = ReviewDecision.model_validate(reply if isinstance(reply, dict) else {"action": reply})
    except ValidationError as e:
        return None, f"Invalid reply: {e.errors()[0]['msg']}"
    d.action = d.action.strip().lower()
    if d.action not in ("approve", "revise", "cancel"):
        return None, "action must be 'approve', 'revise' or 'cancel'."
    if d.action == "revise":
        if revisions_left <= 0:
            return None, "No revisions left. Approve or cancel."
        if not (d.resume_feedback.strip() or d.letter_feedback.strip()):
            return None, "Give feedback for the resume, the cover letter, or both."
    return d, ""


_TRUE = {"yes", "y", "true", "1"}
_FALSE = {"no", "n", "false", "0"}


def check_answers(
    reply: Any,
    fields: dict[str, ApplicationField],
    pending: list[str],
) -> tuple[dict[str, Any], dict[str, str]]:
    """Validate the user's answers to pending fields.

    Returns (clean_answers, errors) keyed by field_id. A blank answer to an
    optional field is allowed (left empty); a blank required field is an error.
    """
    reply = reply if isinstance(reply, dict) else {}
    clean, errors = {}, {}
    for fid in pending:
        field = fields[fid]
        value = reply.get(fid)
        if isinstance(value, str):
            value = value.strip()
        if value in (None, "", []):
            if field.required:
                errors[fid] = "This field is required."
            else:
                clean[fid] = None
            continue

        t = field.field_type
        if t == ApplicationFieldType.BOOLEAN:
            if isinstance(value, bool):
                clean[fid] = value
            elif str(value).lower() in _TRUE | _FALSE:
                clean[fid] = str(value).lower() in _TRUE
            else:
                errors[fid] = "Answer yes or no."
        elif t == ApplicationFieldType.SELECT and field.options:
            match = next((o for o in field.options if o.lower() == str(value).lower()), None)
            if match is None:
                errors[fid] = f"Choose one of: {', '.join(field.options)}"
            else:
                clean[fid] = match
        elif t == ApplicationFieldType.MULTI_SELECT:
            items = value if isinstance(value, list) else [v.strip() for v in str(value).split(",")]
            lookup = {o.lower(): o for o in field.options}
            bad = [i for i in items if i.lower() not in lookup]
            if field.options and bad:
                errors[fid] = f"Not an option: {', '.join(bad)}. Choose from: {', '.join(field.options)}"
            else:
                clean[fid] = [lookup.get(i.lower(), i) for i in items]
        elif t == ApplicationFieldType.EMAIL and "@" not in str(value):
            errors[fid] = "Enter a valid email address."
        else:
            clean[fid] = str(value)
    return clean, errors


def apply_answers(prep: ApplicationPreparation, answers: dict[str, Any]) -> ApplicationPreparation:
    updated = [
        a.model_copy(update={
            "answer": answers[a.field_id],
            "requires_user_input": False,
            "confidence": 1.0,
            "source": "user",
            "explanation": "Provided by the candidate during review."
            if answers[a.field_id] is not None else "Left blank by the candidate (optional).",
        }) if a.field_id in answers else a
        for a in prep.answers
    ]
    unanswered = [a.field_id for a in updated if a.requires_user_input]
    return prep.model_copy(update={
        "answers": updated,
        "unanswered_fields": unanswered,
        "ready_for_review": not unanswered,
    })


def question(field: ApplicationField, draft: Any, explanation: str) -> dict:
    return {
        "field_id": field.field_id,
        "label": field.label,
        "field_type": field.field_type.value,
        "options": field.options,
        "required": field.required,
        "suggested_answer": draft,
        "explanation": explanation or "",
    }

"""Roadmap: every subject has its own ID, and every plan it links to holds the linked item."""

import re
from dataclasses import dataclass

SUBJECT = re.compile(r"\s*- \[[ ~x-]\] (R-\d+(?:\.\d+)?)(?=\s)")
# A link sits in the line's parentheses, after an issue number or alone:
# "(plan: plans/milestone-2.md, D.6)", "(#3, plan: ...)", "(plans: a.md, A.7; b.md, A.9)".
PLAN_LINKS = re.compile(r"\bplans?: ([^)]*)\)")


@dataclass(frozen=True)
class PlanLink:
    subject: str
    path: str
    item: str | None


def subjects(text: str) -> list[tuple[int, str]]:
    """Each subject's line number, counted from 1, and ID."""
    found = []
    for number, line in enumerate(text.splitlines(), start=1):
        subject = SUBJECT.match(line)
        if subject:
            found.append((number, subject.group(1)))
    return found


def subject_count(text: str) -> int:
    return len(subjects(text))


def duplicate_ids(text: str) -> dict[str, list[int]]:
    """The IDs given to several subjects, with their line numbers."""
    lines_by_id: dict[str, list[int]] = {}
    for number, subject_id in subjects(text):
        lines_by_id.setdefault(subject_id, []).append(number)
    return {subject_id: lines for subject_id, lines in lines_by_id.items() if len(lines) > 1}


def plan_links(text: str) -> list[PlanLink]:
    """The plans each subject links to, in the order of the file."""
    links = []
    for line in text.splitlines():
        subject = SUBJECT.match(line)
        links_found = PLAN_LINKS.search(line)
        if not subject or not links_found:
            continue
        for reference in links_found.group(1).split(";"):
            path, _, item = reference.strip().partition(",")
            links.append(PlanLink(subject.group(1), path.strip(), item.strip() or None))
    return links


def has_item(plan_text: str, item: str) -> bool:
    """Whether the plan holds the item on a checkbox line of its own."""
    item_line = re.compile(rf"\s*- \[.\] {re.escape(item)}(?=\s)")
    return any(item_line.match(line) for line in plan_text.splitlines())

"""ADR numbers: two decision files must not share one."""

import re

DECISION_FILE = re.compile(r"(\d+)-.+\.md")


def duplicate_numbers(file_names: list[str]) -> dict[int, list[str]]:
    """The numbers used by several decision files (`NNN-title.md`), with those files."""
    files_by_number: dict[int, list[str]] = {}
    for name in sorted(file_names):
        decision = DECISION_FILE.fullmatch(name)
        if decision:
            files_by_number.setdefault(int(decision.group(1)), []).append(name)
    return {number: names for number, names in files_by_number.items() if len(names) > 1}

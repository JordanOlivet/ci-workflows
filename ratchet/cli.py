"""Command line of the repository checks. Run it from the repository root."""

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

from ratchet.adr import DECISION_FILE, duplicate_numbers
from ratchet.roadmap import duplicate_ids, has_item, malformed_lines, plan_links, subject_count
from ratchet.sizes import (
    THRESHOLD_LINES,
    count_lines,
    format_baseline,
    initial_baseline,
    lowered_baseline,
    parse_baseline,
    violations,
)
from ratchet.whitespace import describe, fixed, problems

EXIT_OK = 0
EXIT_VIOLATIONS = 1
EXIT_CANNOT_RUN = 2


class CannotRun(Exception):
    """The check could not run at all: a missing file, a broken baseline, a git failure."""


def known_files(pathspecs: list[str]) -> list[str]:
    """The files git knows that match the pathspecs and are in the working tree."""
    # Untracked files count too, so a new file is caught before its first `git add`.
    listing = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", *pathspecs],
        capture_output=True,
    )
    if listing.returncode != 0:
        raise CannotRun(f"git ls-files failed: {listing.stderr.decode('utf-8', 'replace').strip()}")
    # The index still lists a file deleted from the working tree: it is not there to check.
    listed = [name for name in listing.stdout.decode("utf-8").split("\0") if name and Path(name).is_file()]
    # A file in a merge conflict is listed once per stage.
    names = list(dict.fromkeys(listed))
    if not names:
        # A pathspec that matches nothing (a typo, quotes kept by the shell) would pass every
        # check and let an update empty a baseline.
        raise CannotRun(f"no file matches {' '.join(pathspecs)}. Run from the repository root.")
    return names


def measured_sizes(pathspecs: list[str]) -> dict[str, int]:
    return {name: count_lines(Path(name).read_bytes()) for name in known_files(pathspecs)}


def read_baseline(baseline_file: Path) -> dict[str, int]:
    if not baseline_file.is_file():
        raise CannotRun(f"{baseline_file}: no baseline. Create it once with --init.")
    try:
        return parse_baseline(baseline_file.read_text(encoding="utf-8-sig"))
    except ValueError as error:
        raise CannotRun(f"{baseline_file}: {error}") from error


def write_baseline(baseline_file: Path, baseline: dict[str, int]) -> None:
    baseline_file.write_text(format_baseline(baseline), encoding="utf-8", newline="\n")


def run_sizes(arguments: argparse.Namespace) -> int:
    baseline_file: Path = arguments.baseline
    if arguments.init:
        if baseline_file.exists():
            raise CannotRun(f"{baseline_file}: already there. --init never replaces a baseline.")
        baseline = initial_baseline(measured_sizes(arguments.pathspecs))
        write_baseline(baseline_file, baseline)
        print(f"ratchet sizes: {baseline_file} created with {len(baseline)} files over {THRESHOLD_LINES} lines")
        return EXIT_OK

    baseline = read_baseline(baseline_file)
    sizes = measured_sizes(arguments.pathspecs)
    if arguments.update:
        lowered = lowered_baseline(sizes, baseline)
        write_baseline(baseline_file, lowered)
        print(f"ratchet sizes: {baseline_file} updated, {len(baseline)} entries before, {len(lowered)} after")
        return EXIT_OK

    found = violations(sizes, baseline)
    for message in found:
        print(f"ratchet sizes: {message}", file=sys.stderr)
    if found:
        return EXIT_VIOLATIONS
    print(f"ratchet sizes: {len(sizes)} files checked, {len(baseline)} over {THRESHOLD_LINES} lines, none grew")
    return EXIT_OK


def run_adr(arguments: argparse.Namespace) -> int:
    directory: Path = arguments.directory
    if not directory.is_dir():
        raise CannotRun(f"{directory}: no such directory")
    names = [entry.name for entry in directory.iterdir() if entry.is_file()]
    duplicates = duplicate_numbers(names)
    for number, files in sorted(duplicates.items()):
        print(
            f"ratchet adr: number {number} is used by {', '.join(files)}. "
            "The branch merged second renumbers its own.",
            file=sys.stderr,
        )
    if duplicates:
        return EXIT_VIOLATIONS
    decision_count = sum(1 for name in names if DECISION_FILE.fullmatch(name))
    print(f"ratchet adr: {decision_count} decisions in {directory}, no number used twice")
    return EXIT_OK


def text_files(pathspecs: list[str]) -> dict[str, bytes]:
    """The known files with their content. All are read before any is judged or rewritten."""
    contents = {name: Path(name).read_bytes() for name in known_files(pathspecs)}
    binary = [name for name, data in contents.items() if b"\0" in data]
    if binary:
        # A pathspec that reaches a binary file (an exclusion alone selects every other file)
        # would have --fix cut bytes out of it.
        raise CannotRun(f"not text, a NUL byte in: {', '.join(binary)}. Leave it out with a pathspec, ':!<path>'.")
    return contents


def replace_content(path: Path, data: bytes) -> None:
    # Through a file beside it, so an interrupted run leaves the source whole.
    beside = path.with_name(path.name + ".ratchet-tmp")
    beside.write_bytes(data)
    shutil.copymode(path, beside)
    os.replace(beside, path)


def counted(count: int, noun: str) -> str:
    return f"{count} {noun}" if count == 1 else f"{count} {noun}s"


def run_whitespace(arguments: argparse.Namespace) -> int:
    contents = text_files(arguments.pathspecs)
    if arguments.fix:
        repaired = 0
        for name, data in contents.items():
            clean = fixed(data)
            if clean != data:
                replace_content(Path(name), clean)
                repaired += 1
                # Each one is named: a tab or a trailing blank can be meant, and the diff is to read.
                print(f"ratchet whitespace: repaired {name}")
        print(f"ratchet whitespace: {counted(len(contents), 'file')} checked, {counted(repaired, 'file')} repaired")
        return EXIT_OK

    dirty = 0
    for name, data in contents.items():
        found = problems(data)
        if found:
            dirty += 1
            print(f"ratchet whitespace: {name}: {describe(found)}", file=sys.stderr)
    if dirty:
        print(f"ratchet whitespace: {dirty} of {counted(len(contents), 'file')} to repair (--fix)", file=sys.stderr)
        return EXIT_VIOLATIONS
    print(f"ratchet whitespace: {counted(len(contents), 'file')} checked, clean")
    return EXIT_OK


def and_joined(numbers: list[int]) -> str:
    words = [str(number) for number in numbers]
    return ", ".join(words[:-1]) + " and " + words[-1]


def run_roadmap(arguments: argparse.Namespace) -> int:
    roadmap_file: Path = arguments.file
    if not roadmap_file.is_file():
        raise CannotRun(f"{roadmap_file}: no such file")
    text = roadmap_file.read_text(encoding="utf-8-sig")
    if not subject_count(text):
        # A wrong path in a project's check would otherwise pass for ever.
        raise CannotRun(f"{roadmap_file}: no subject, not a roadmap")
    found = []
    for number in malformed_lines(text):
        found.append(f"line {number} does not read as a subject: '- [ ] R-12 Title', states ' ~x-'")
    for subject_id, lines in duplicate_ids(text).items():
        found.append(f"{subject_id} is used on lines {and_joined(lines)}. The branch merged second renumbers its own.")
    links = plan_links(text)
    for link in links:
        # A plan link is written from the roadmap's folder, as a Markdown link would be.
        plan_file = roadmap_file.parent / link.path
        if not link.path:
            found.append(f"{link.subject} has an empty plan link")
        elif not plan_file.is_file():
            found.append(f"{link.subject} links {link.path}, which does not exist")
        elif link.item and not has_item(plan_file.read_text(encoding="utf-8-sig"), link.item):
            found.append(f"{link.subject} links item {link.item} of {link.path}, which does not hold it")
    for message in found:
        print(f"ratchet roadmap: {message}", file=sys.stderr)
    if found:
        return EXIT_VIOLATIONS
    print(
        f"ratchet roadmap: {roadmap_file}: {counted(subject_count(text), 'subject')}, "
        f"{counted(len(links), 'plan link')}, no ID used twice, no dead link"
    )
    return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ratchet", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    sizes = commands.add_parser("sizes", help="file size ratchet over the files git knows")
    sizes.add_argument("--baseline", required=True, type=Path, help="the list of files over the threshold")
    mode = sizes.add_mutually_exclusive_group()
    mode.add_argument("--init", action="store_true", help="create the baseline; refuses when it exists")
    mode.add_argument("--update", action="store_true", help="lower and remove entries; never adds or raises one")
    sizes.add_argument("pathspecs", nargs="+", help="git pathspecs of the source files, such as '*.java'")
    sizes.set_defaults(run=run_sizes)

    adr = commands.add_parser("adr", help="no two decision files with one number")
    adr.add_argument("directory", type=Path, help="the folder of the NNN-title.md files")
    adr.set_defaults(run=run_adr)

    hygiene = commands.add_parser(
        "whitespace", help="no trailing white space, no tab in an indentation, a final newline"
    )
    hygiene.add_argument("--fix", action="store_true", help="repair the files instead of reporting them")
    hygiene.add_argument("pathspecs", nargs="+", help="git pathspecs of the text files, such as '*.java'")
    hygiene.set_defaults(run=run_whitespace)

    roadmap = commands.add_parser("roadmap", help="no subject ID used twice, no link to a missing plan or plan item")
    roadmap.add_argument("file", type=Path, help="the roadmap, such as docs/ROADMAP.md")
    roadmap.set_defaults(run=run_roadmap)

    arguments = parser.parse_args(argv)
    try:
        return arguments.run(arguments)
    except (CannotRun, OSError, UnicodeDecodeError) as error:
        # A file or git that cannot be read is not a violation: the caller must tell them apart.
        print(f"ratchet {arguments.command}: cannot run: {error}", file=sys.stderr)
        return EXIT_CANNOT_RUN

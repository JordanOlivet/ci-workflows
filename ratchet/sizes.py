"""File size ratchet: no new file over the threshold, and no listed file grows."""

THRESHOLD_LINES = 600

BASELINE_HEADER = (
    f"# Files over {THRESHOLD_LINES} lines, with their size. A listed file never grows and this\n"
    "# list only shrinks: `ratchet sizes --update` lowers and removes entries, nothing raises one.\n"
)


def count_lines(data: bytes) -> int:
    unterminated_last_line = bool(data) and not data.endswith(b"\n")
    return data.count(b"\n") + (1 if unterminated_last_line else 0)


def parse_baseline(text: str) -> dict[str, int]:
    baseline = {}
    for line_number, line in enumerate(text.splitlines(), start=1):
        entry = line.strip()
        if not entry or entry.startswith("#"):
            continue
        size, separator, path = entry.partition(" ")
        if not separator or not size.isdigit():
            raise ValueError(f"baseline line {line_number}: expected '<lines> <path>', got '{entry}'")
        path = path.strip()
        if path in baseline:
            # Two entries for one file (a merge that kept both sides) would let the larger one win.
            raise ValueError(f"baseline line {line_number}: '{path}' is already listed")
        baseline[path] = int(size)
    return baseline


def format_baseline(baseline: dict[str, int]) -> str:
    largest_first = sorted(baseline.items(), key=lambda entry: (-entry[1], entry[0]))
    return BASELINE_HEADER + "".join(f"{size} {path}\n" for path, size in largest_first)


def violations(sizes: dict[str, int], baseline: dict[str, int]) -> list[str]:
    """What breaks the ratchet, one message per file. `sizes` holds every file checked."""
    found = []
    for path, size in sorted(sizes.items()):
        if path not in baseline and size > THRESHOLD_LINES:
            found.append(
                f"{path}: {size} lines, over the threshold of {THRESHOLD_LINES}. "
                "Split it: the baseline takes no new file."
            )
    for path, recorded in sorted(baseline.items()):
        size = sizes.get(path)
        if size is None:
            found.append(
                f"{path}: listed in the baseline but not found. "
                "Remove its entry (--update), or rename the entry if the file moved."
            )
        elif size > recorded:
            found.append(
                f"{path}: grew from {recorded} to {size} lines. "
                "A listed file never grows: extract the part concerned first."
            )
        elif size <= THRESHOLD_LINES:
            found.append(f"{path}: now {size} lines, under the threshold. Remove its entry (--update).")
        elif size < recorded:
            found.append(f"{path}: shrank from {recorded} to {size} lines. Lower its entry (--update).")
    return found


def initial_baseline(sizes: dict[str, int]) -> dict[str, int]:
    return {path: size for path, size in sizes.items() if size > THRESHOLD_LINES}


def lowered_baseline(sizes: dict[str, int], baseline: dict[str, int]) -> dict[str, int]:
    """The baseline with every gain locked in. It never adds a file and never raises a size."""
    return {
        path: min(recorded, sizes[path])
        for path, recorded in baseline.items()
        if sizes.get(path, 0) > THRESHOLD_LINES
    }

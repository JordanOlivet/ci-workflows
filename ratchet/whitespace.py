"""White space hygiene: no trailing white space, no tab in an indentation, a final newline."""

TAB_WIDTH_SPACES = 4

TRAILING = "trailing white space"
TAB_INDENT = "a tab in the indentation"
NO_FINAL_NEWLINE = "no final newline"

BLANKS = b" \t"


def split_lines(data: bytes) -> list[tuple[bytes, bytes]]:
    """Each line as (content, ending). The ending is empty for a last line left unterminated."""
    pieces = data.split(b"\n")
    lines = []
    for piece in pieces[:-1]:
        if piece.endswith(b"\r"):
            lines.append((piece[:-1], b"\r\n"))
        else:
            lines.append((piece, b"\n"))
    if pieces[-1]:
        # A lone carriage return left at the very end is the start of an ending, not text.
        lines.append((pieces[-1].rstrip(b"\r"), b""))
    return lines


def indentation(content: bytes) -> bytes:
    return content[: len(content) - len(content.lstrip(BLANKS))]


def problems(data: bytes) -> list[tuple[int, str]]:
    """(line number from 1, what is wrong), in the file's order."""
    found = []
    for number, (content, ending) in enumerate(split_lines(data), start=1):
        if content != content.rstrip(BLANKS):
            found.append((number, TRAILING))
        if b"\t" in indentation(content):
            found.append((number, TAB_INDENT))
        if not ending:
            found.append((number, NO_FINAL_NEWLINE))
    return found


def fixed(data: bytes) -> bytes:
    """The same text without the problems. A file that uses CRLF endings keeps them."""
    lines = split_lines(data)
    missing_ending = b"\r\n" if any(ending == b"\r\n" for _, ending in lines) else b"\n"
    out = []
    for content, ending in lines:
        content = content.rstrip(BLANKS)
        indent = indentation(content)
        out.append(indent.replace(b"\t", b" " * TAB_WIDTH_SPACES) + content[len(indent) :] + (ending or missing_ending))
    return b"".join(out)


def describe(found: list[tuple[int, str]]) -> str:
    """One file's problems in a line: each kind, how many lines, the first of them."""
    parts = []
    for kind in (TRAILING, TAB_INDENT, NO_FINAL_NEWLINE):
        numbers = [number for number, what in found if what == kind]
        if not numbers:
            continue
        if kind == NO_FINAL_NEWLINE:
            parts.append(kind)
        else:
            plural = "s" if len(numbers) > 1 else ""
            parts.append(f"{kind} on {len(numbers)} line{plural} (first: line {numbers[0]})")
    return ", ".join(parts)

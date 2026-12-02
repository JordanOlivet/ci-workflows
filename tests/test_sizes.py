import pytest

from ratchet.sizes import (
    THRESHOLD_LINES,
    count_lines,
    format_baseline,
    initial_baseline,
    lowered_baseline,
    parse_baseline,
    violations,
)

OVER = THRESHOLD_LINES + 1


def test_count_lines_of_an_empty_file_is_zero():
    assert count_lines(b"") == 0


def test_count_lines_counts_terminated_lines():
    assert count_lines(b"a\nb\n") == 2


def test_count_lines_counts_an_unterminated_last_line():
    assert count_lines(b"a\nb") == 2


def test_count_lines_is_the_same_with_crlf_endings():
    assert count_lines(b"a\r\nb\r\n") == 2


def test_baseline_round_trips_through_its_text():
    baseline = {"src/Big.java": 5614, "src/My File.java": 700}
    assert parse_baseline(format_baseline(baseline)) == baseline


def test_format_baseline_lists_the_largest_file_first():
    text = format_baseline({"a.java": 700, "b.java": 900})
    assert text.index("900 b.java") < text.index("700 a.java")


def test_parse_baseline_skips_comments_and_blank_lines():
    assert parse_baseline("# header\n\n700 a.java\r\n") == {"a.java": 700}


def test_parse_baseline_names_the_line_it_rejects():
    with pytest.raises(ValueError, match="line 2"):
        parse_baseline("700 a.java\nnot-a-size b.java\n")


def test_no_violation_when_sizes_match_the_baseline():
    sizes = {"small.java": THRESHOLD_LINES, "big.java": 900}
    assert violations(sizes, {"big.java": 900}) == []


def test_a_new_file_over_the_threshold_is_a_violation():
    found = violations({"new.java": OVER}, {})
    assert len(found) == 1
    assert "new.java" in found[0]
    assert str(OVER) in found[0]


def test_a_listed_file_that_grew_is_a_violation():
    found = violations({"big.java": 901}, {"big.java": 900})
    assert len(found) == 1
    assert "grew from 900 to 901" in found[0]


def test_a_listed_file_that_shrank_asks_for_a_lower_entry():
    found = violations({"big.java": 800}, {"big.java": 900})
    assert len(found) == 1
    assert "shrank from 900 to 800" in found[0]


def test_a_listed_file_now_under_the_threshold_asks_for_its_removal():
    found = violations({"big.java": THRESHOLD_LINES}, {"big.java": 900})
    assert len(found) == 1
    assert "under the threshold" in found[0]


def test_a_listed_file_that_is_gone_asks_for_its_removal():
    found = violations({}, {"gone.java": 900})
    assert len(found) == 1
    assert "gone.java" in found[0]
    assert "not found" in found[0]


def test_initial_baseline_keeps_only_the_files_over_the_threshold():
    sizes = {"small.java": THRESHOLD_LINES, "big.java": OVER}
    assert initial_baseline(sizes) == {"big.java": OVER}


def test_lowered_baseline_lowers_a_file_that_shrank():
    assert lowered_baseline({"big.java": 800}, {"big.java": 900}) == {"big.java": 800}


def test_lowered_baseline_never_raises_an_entry():
    assert lowered_baseline({"big.java": 950}, {"big.java": 900}) == {"big.java": 900}


def test_lowered_baseline_never_adds_a_file():
    assert lowered_baseline({"new.java": OVER}, {}) == {}


def test_lowered_baseline_drops_files_gone_or_under_the_threshold():
    sizes = {"fixed.java": THRESHOLD_LINES}
    assert lowered_baseline(sizes, {"fixed.java": 900, "gone.java": 700}) == {}


def test_parse_baseline_rejects_a_path_listed_twice():
    with pytest.raises(ValueError, match="line 2"):
        parse_baseline("700 a.java\n900 a.java\n")

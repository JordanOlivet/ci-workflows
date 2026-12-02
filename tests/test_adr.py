from ratchet.adr import duplicate_numbers


def test_distinct_numbers_have_no_duplicate():
    assert duplicate_numbers(["001-first.md", "002-second.md"]) == {}


def test_two_files_with_one_number_are_reported_together():
    names = ["185-journal.md", "184-fog.md", "185-ratchet.md"]
    assert duplicate_numbers(names) == {185: ["185-journal.md", "185-ratchet.md"]}


def test_zero_padding_does_not_hide_a_duplicate():
    assert duplicate_numbers(["042-a.md", "42-b.md"]) == {42: ["042-a.md", "42-b.md"]}


def test_files_that_are_not_decisions_are_ignored():
    assert duplicate_numbers(["README.md", "notes.txt", "001-first.md"]) == {}

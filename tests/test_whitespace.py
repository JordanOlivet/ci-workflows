from ratchet.whitespace import NO_FINAL_NEWLINE, TAB_INDENT, TRAILING, fixed, problems


def test_clean_text_has_no_problem():
    assert problems(b"class A {\n    int a;\n}\n") == []


def test_an_empty_file_has_no_problem():
    assert problems(b"") == []


def test_a_trailing_space_is_reported_with_its_line():
    assert problems(b"a\nb \nc\n") == [(2, TRAILING)]


def test_a_trailing_tab_is_reported():
    assert problems(b"a\t\n") == [(1, TRAILING)]


def test_a_line_of_spaces_only_is_trailing_white_space():
    assert problems(b"a\n    \nb\n") == [(2, TRAILING)]


def test_a_tab_in_the_indentation_is_reported():
    assert problems(b"a\n\tb\n  \tc\n") == [(2, TAB_INDENT), (3, TAB_INDENT)]


def test_a_tab_after_the_text_began_is_not_a_problem():
    assert problems(b"a\tb\n") == []


def test_a_missing_final_newline_is_reported_on_the_last_line():
    assert problems(b"a\nb") == [(2, NO_FINAL_NEWLINE)]


def test_crlf_endings_are_not_trailing_white_space():
    assert problems(b"a\r\nb\r\n") == []


def test_a_space_before_a_crlf_ending_is_reported():
    assert problems(b"a \r\nb\r\n") == [(1, TRAILING)]


def test_one_line_can_have_several_problems():
    assert problems(b"\ta ") == [(1, TRAILING), (1, TAB_INDENT), (1, NO_FINAL_NEWLINE)]


def test_fixed_removes_trailing_white_space():
    assert fixed(b"a \nb\t\n    \n") == b"a\nb\n\n"


def test_fixed_turns_each_indentation_tab_into_four_spaces():
    assert fixed(b"\ta\n\t\tb\n  \tc\n") == b"    a\n        b\n      c\n"


def test_fixed_leaves_a_tab_inside_the_text():
    assert fixed(b"a\tb\n") == b"a\tb\n"


def test_fixed_adds_the_final_newline():
    assert fixed(b"a\nb") == b"a\nb\n"


def test_fixed_keeps_crlf_endings_and_ends_with_one():
    assert fixed(b"a \r\n\tb") == b"a\r\n    b\r\n"


def test_fixed_leaves_clean_data_as_it_is():
    clean = b"class A {\r\n    int a;\r\n}\r\n"
    assert fixed(clean) == clean


def test_fixed_data_has_no_problem_and_fixing_twice_changes_nothing():
    dirty = b"\ta \r\n  b\t \n\t\tc"
    once = fixed(dirty)
    assert problems(once) == []
    assert fixed(once) == once


def test_a_lone_carriage_return_at_the_end_is_a_missing_final_newline():
    assert problems(b"a\r") == [(1, NO_FINAL_NEWLINE)]


def test_fixed_repairs_a_file_that_ends_with_a_lone_carriage_return_in_one_pass():
    once = fixed(b"a \r")
    assert once == b"a\n"
    assert problems(once) == []
    assert fixed(b"a\r\nb\r") == b"a\r\nb\r\n"


def test_fixed_keeps_each_ending_of_a_file_with_mixed_endings():
    assert fixed(b"a \r\nb \nc") == b"a\r\nb\nc\r\n"


def test_a_line_of_tabs_only_is_fixed_to_an_empty_line():
    assert fixed(b"a\n\t\t\nb\n") == b"a\n\nb\n"

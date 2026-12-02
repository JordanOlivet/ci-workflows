import subprocess

import pytest

from ratchet.cli import main
from ratchet.sizes import THRESHOLD_LINES

BASELINE = "ratchet-baseline.txt"


def write_lines(path, line_count):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"line\n" * line_count)


@pytest.fixture
def repository(tmp_path, monkeypatch):
    subprocess.run(["git", "init", "--quiet", str(tmp_path)], check=True)
    monkeypatch.chdir(tmp_path)
    write_lines(tmp_path / "src" / "Small.java", 10)
    write_lines(tmp_path / "src" / "Big.java", THRESHOLD_LINES + 100)
    subprocess.run(["git", "add", "."], check=True)
    return tmp_path


def sizes(*options):
    return main(["sizes", "--baseline", BASELINE, *options, "*.java"])


def test_init_writes_the_files_over_the_threshold(repository):
    assert sizes("--init") == 0
    text = (repository / BASELINE).read_text(encoding="utf-8")
    assert f"{THRESHOLD_LINES + 100} src/Big.java" in text
    assert "Small.java" not in text


def test_init_refuses_to_replace_a_baseline(repository):
    assert sizes("--init") == 0
    assert sizes("--init") == 2


def test_check_passes_on_the_baseline_it_was_given(repository, capsys):
    sizes("--init")
    assert sizes() == 0
    assert "2 files checked" in capsys.readouterr().out


def test_check_fails_without_a_baseline(repository):
    assert sizes() == 2


def test_check_fails_when_a_listed_file_grows(repository, capsys):
    sizes("--init")
    write_lines(repository / "src" / "Big.java", THRESHOLD_LINES + 101)
    assert sizes() == 1
    assert "src/Big.java" in capsys.readouterr().err


def test_check_sees_a_new_file_before_it_is_added_to_git(repository):
    sizes("--init")
    write_lines(repository / "src" / "New.java", THRESHOLD_LINES + 1)
    assert sizes() == 1


def test_check_leaves_other_file_types_alone(repository):
    sizes("--init")
    write_lines(repository / "docs" / "long.md", THRESHOLD_LINES + 1)
    assert sizes() == 0


def test_update_lowers_the_entry_of_a_file_that_shrank(repository):
    sizes("--init")
    write_lines(repository / "src" / "Big.java", THRESHOLD_LINES + 50)
    assert sizes() == 1
    assert sizes("--update") == 0
    assert sizes() == 0
    text = (repository / BASELINE).read_text(encoding="utf-8")
    assert f"{THRESHOLD_LINES + 50} src/Big.java" in text


def test_update_does_not_accept_a_file_that_grew(repository):
    sizes("--init")
    write_lines(repository / "src" / "Big.java", THRESHOLD_LINES + 101)
    assert sizes("--update") == 0
    assert sizes() == 1


def test_adr_passes_on_distinct_numbers(tmp_path, capsys):
    (tmp_path / "001-first.md").write_text("# one\n", encoding="utf-8")
    (tmp_path / "002-second.md").write_text("# two\n", encoding="utf-8")
    (tmp_path / "README.md").write_text("# index\n", encoding="utf-8")
    assert main(["adr", str(tmp_path)]) == 0
    assert "2 decisions" in capsys.readouterr().out


def test_adr_fails_on_a_duplicate_number(tmp_path, capsys):
    (tmp_path / "001-first.md").write_text("# one\n", encoding="utf-8")
    (tmp_path / "001-other.md").write_text("# other\n", encoding="utf-8")
    assert main(["adr", str(tmp_path)]) == 1
    error = capsys.readouterr().err
    assert "001-first.md" in error
    assert "001-other.md" in error


def test_adr_fails_on_a_missing_directory(tmp_path):
    assert main(["adr", str(tmp_path / "absent")]) == 2


def test_check_cannot_run_when_the_pathspecs_match_no_file(repository):
    sizes("--init")
    assert main(["sizes", "--baseline", BASELINE, "*.none"]) == 2


def test_init_writes_no_baseline_when_the_pathspecs_match_no_file(repository):
    assert main(["sizes", "--baseline", BASELINE, "--init", "*.none"]) == 2
    assert not (repository / BASELINE).exists()


def test_update_keeps_the_baseline_when_the_pathspecs_match_no_file(repository):
    sizes("--init")
    before = (repository / BASELINE).read_text(encoding="utf-8")
    assert main(["sizes", "--baseline", BASELINE, "--update", "*.none"]) == 2
    assert (repository / BASELINE).read_text(encoding="utf-8") == before


def test_a_baseline_that_cannot_be_written_cannot_run(repository):
    assert main(["sizes", "--baseline", "missing/folder/baseline.txt", "--init", "*.java"]) == 2


def test_a_malformed_baseline_cannot_run(repository):
    (repository / BASELINE).write_text("not a baseline\n", encoding="utf-8")
    assert sizes() == 2


def test_a_listed_file_deleted_from_the_working_tree_is_reported(repository, capsys):
    sizes("--init")
    (repository / "src" / "Big.java").unlink()
    assert sizes() == 1
    assert "not found" in capsys.readouterr().err


def test_update_removes_the_entry_of_a_file_now_under_the_threshold(repository):
    sizes("--init")
    write_lines(repository / "src" / "Big.java", THRESHOLD_LINES)
    assert sizes("--update") == 0
    assert "Big.java" not in (repository / BASELINE).read_text(encoding="utf-8")
    assert sizes() == 0


def whitespace(*options):
    return main(["whitespace", *options, "*.java"])


def test_whitespace_passes_on_clean_files(repository, capsys):
    assert whitespace() == 0
    assert "2 files checked" in capsys.readouterr().out


def test_whitespace_fails_and_names_the_file_and_its_first_line(repository, capsys):
    (repository / "src" / "Small.java").write_bytes(b"line\nline \n\tline\nline")
    assert whitespace() == 1
    error = capsys.readouterr().err
    assert "src/Small.java" in error
    assert "trailing white space" in error
    assert "line 2" in error
    assert "a tab in the indentation" in error
    assert "no final newline" in error


def test_whitespace_fix_repairs_the_files_and_the_check_passes_again(repository):
    dirty = repository / "src" / "Small.java"
    dirty.write_bytes(b"line \n\tline")
    assert whitespace("--fix") == 0
    assert dirty.read_bytes() == b"line\n    line\n"
    assert whitespace() == 0


def test_whitespace_fix_leaves_a_clean_file_untouched(repository):
    clean = repository / "src" / "Big.java"
    before = clean.stat().st_mtime_ns
    assert whitespace("--fix") == 0
    assert clean.stat().st_mtime_ns == before


def test_whitespace_cannot_run_when_the_pathspecs_match_no_file(repository):
    assert main(["whitespace", "*.none"]) == 2


def test_whitespace_fix_names_each_file_it_repairs(repository, capsys):
    (repository / "src" / "Small.java").write_bytes(b"line \n")
    assert whitespace("--fix") == 0
    output = capsys.readouterr().out
    assert "repaired src/Small.java" in output
    assert "Big.java" not in output
    assert "1 file repaired" in output


def test_whitespace_cannot_run_on_a_binary_file_and_fix_rewrites_nothing(repository, capsys):
    dirty = repository / "src" / "Small.java"
    dirty.write_bytes(b"line \n")
    binary = repository / "src" / "Texture.java"
    binary.write_bytes(b"\x89PNG \n\x00\x00 \n")
    assert whitespace() == 2
    assert "src/Texture.java" in capsys.readouterr().err
    assert whitespace("--fix") == 2
    assert dirty.read_bytes() == b"line \n"
    assert binary.read_bytes() == b"\x89PNG \n\x00\x00 \n"


def test_whitespace_reports_a_file_in_a_merge_conflict_once(repository, capsys):
    def git(*arguments):
        identity = ["-c", "user.name=test", "-c", "user.email=test@example.invalid"]
        return subprocess.run(["git", *identity, *arguments], capture_output=True)

    small = repository / "src" / "Small.java"
    git("commit", "--quiet", "-m", "base")
    git("checkout", "--quiet", "-b", "other")
    small.write_bytes(b"theirs \n")
    git("commit", "--quiet", "-am", "theirs")
    git("checkout", "--quiet", "-")
    small.write_bytes(b"ours \n")
    git("commit", "--quiet", "-am", "ours")
    assert git("merge", "other").returncode != 0
    assert whitespace() == 1
    assert capsys.readouterr().err.count("src/Small.java:") == 1

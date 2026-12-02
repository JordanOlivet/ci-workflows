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

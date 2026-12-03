from ratchet.roadmap import PlanLink, duplicate_ids, has_item, malformed_lines, plan_links, subject_count

ROADMAP = """# Roadmap

## v1.4.0

- [~] R-1 Custom clouds (#9)
  - [x] R-1.1 Create: Sky
  - [ ] R-1.2 Cirrus
- [ ] R-2 Listing

## Not scheduled

- [~] R-4 26.x (plan: plans/milestone-2.md, H.8)
- [ ] R-12 Template world (plans: plans/port.md, A.7; plans/milestone-1.md, A.9)
- [ ] R-18 Every dimension (#3, plan: plans/milestone-2.md, G.4)
- [ ] R-20 Shader packs (plan: plans/shaders.md)

## Dropped

- [-] R-3 Native code: no gain on modded worlds
"""


def test_distinct_ids_have_no_duplicate():
    assert duplicate_ids(ROADMAP) == {}


def test_every_subject_and_sub_subject_is_counted():
    assert subject_count(ROADMAP) == 9


def test_an_id_used_twice_is_reported_with_its_lines():
    text = "- [ ] R-1 First\n- [ ] R-2 Second\n- [x] R-1 Third\n"
    assert duplicate_ids(text) == {"R-1": [1, 3]}


def test_a_sub_subject_is_distinct_from_its_subject_and_its_siblings():
    text = "- [ ] R-5 Parent\n  - [ ] R-5.1 One\n  - [ ] R-5.10 Ten\n"
    assert duplicate_ids(text) == {}


def test_a_sub_subject_id_used_twice_is_reported():
    text = "- [ ] R-5 Parent\n  - [ ] R-5.1 One\n  - [x] R-5.1 Again\n"
    assert duplicate_ids(text) == {"R-5.1": [2, 3]}


def test_prose_and_plain_bullets_are_not_subjects():
    text = "R-1 named in prose\n- a bullet about the plans\n- [ ] R-1 The subject\n"
    assert duplicate_ids(text) == {}
    assert subject_count(text) == 1
    assert malformed_lines(text) == []


def test_a_line_that_looks_like_a_subject_but_does_not_read_as_one_is_reported():
    text = (
        "- [ ] R-1 Good\n"
        "- [ ] R-2: Colon\n"
        "* [ ] R-3 Star bullet\n"
        "- [ ] R-4\n"
        "- [X] R-5 Capital box\n"
        "  - [ ] R-1.1.1 Third level\n"
        "- [ ] **R-6** Bold\n"
        "- [ ] A box with no ID\n"
        "- R-7 A bullet with no box\n"
    )
    assert malformed_lines(text) == [2, 3, 4, 5, 6, 7, 8, 9]


def test_a_sub_subject_carries_its_own_plan_link():
    text = "- [ ] R-5 Parent\n  - [ ] R-5.1 Part (plan: plans/a.md, A.1)\n"
    assert plan_links(text) == [PlanLink("R-5.1", "plans/a.md", "A.1")]


def test_the_link_keyword_ignores_case_and_a_title_that_says_plan():
    text = "- [ ] R-1 The plan: simple (Plan: plans/x.md, D.6)\n"
    assert plan_links(text) == [PlanLink("R-1", "plans/x.md", "D.6")]


def test_an_empty_link_is_read_as_an_empty_path():
    text = "- [ ] R-1 A (plans: plans/m.md, D.6;)\n- [ ] R-2 B (plan: )\n"
    assert plan_links(text) == [
        PlanLink("R-1", "plans/m.md", "D.6"),
        PlanLink("R-1", "", None),
        PlanLink("R-2", "", None),
    ]


def test_plan_links_are_read_with_their_item():
    assert plan_links(ROADMAP) == [
        PlanLink("R-4", "plans/milestone-2.md", "H.8"),
        PlanLink("R-12", "plans/port.md", "A.7"),
        PlanLink("R-12", "plans/milestone-1.md", "A.9"),
        PlanLink("R-18", "plans/milestone-2.md", "G.4"),
        PlanLink("R-20", "plans/shaders.md", None),
    ]


def test_an_item_is_found_on_its_own_checkbox_line():
    plan = "# Plan\n\n- [x] D.5 Done\n- [~] D.6 Block light in the preview\n"
    assert has_item(plan, "D.6")


def test_an_item_is_not_found_in_a_longer_id_or_in_prose():
    plan = "- [ ] D.6b A part\nSee D.6 later.\n- D.6 no box\n"
    assert not has_item(plan, "D.6")

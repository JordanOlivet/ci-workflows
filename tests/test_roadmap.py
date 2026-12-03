from ratchet.roadmap import PlanLink, duplicate_ids, has_item, plan_links, subject_count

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


def test_lines_that_are_not_subjects_are_ignored():
    text = "R-1 named in prose\n- [ ] a box with no ID\n- R-1 a bullet with no box\n- [ ] R-1 The subject\n"
    assert duplicate_ids(text) == {}
    assert subject_count(text) == 1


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

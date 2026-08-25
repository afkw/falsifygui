"""RESULTS.md is the paper's source of truth, so its generator is tested.

The first version silently emitted an empty plausibility section: the rater
writes a summary object, the parser expected a flat row list, and the failure
mode was a missing table rather than an error. A results file that quietly
omits a section is worse than one that crashes, because nobody notices.
"""

import subprocess
import sys
from pathlib import Path

import pytest

REPORT = ["python", "scripts/report_all_results.py"]

# The generator recomputes every figure from outputs/, which is local sweep
# data deliberately not in git. On a machine without it (fresh clone, CI,
# anyone but the sweep runner) the report is legitimately empty, so these
# tests guard the generator only where the data lives.
if not Path("outputs/isolation1_vehicle_opacity_sweep").exists():
    pytest.skip(
        "sweep outputs not present on this machine; RESULTS.md generator "
        "tests only run where the data lives",
        allow_module_level=True,
    )


def _render() -> str:
    r = subprocess.run([sys.executable, "scripts/report_all_results.py"],
                       capture_output=True, text=True, cwd=Path.cwd())
    assert r.returncode == 0, r.stderr
    return r.stdout


def test_every_declared_section_is_present():
    text = _render()
    for heading in ("Opacity ladder", "The cliff", "Minimal pair", "Rule count",
                    "Mechanism test", "Rated plausibility", "Zero-shot control",
                    "Generation rate", "Where the data lives"):
        assert heading in text, f"section '{heading}' missing from RESULTS.md output"


def test_no_section_renders_as_an_empty_table():
    # a heading immediately followed by another heading means the body was dropped
    lines = [l.strip() for l in _render().splitlines() if l.strip()]
    for i, l in enumerate(lines[:-1]):
        if l.startswith("###") and lines[i + 1].startswith(("###", "---", "##")):
            raise AssertionError(f"section rendered with no body: {l}")


def test_key_numbers_survive_regeneration():
    # anchors on results that must not silently change; update deliberately
    text = _render()
    assert "3,874 episodes" in text or "episodes**" in text
    assert "p = 1.45e-11" in text, "minimal-pair grok result changed or vanished"
    assert "ordering held: **False**" in text, "the plausibility control must read as refuted"


def test_marks_derived_vs_graded_provenance():
    text = _render()
    assert "`DERIVED`" in text and "`GRADED`" in text


# --- handoff integrity ---------------------------------------------------
#
# HANDOFF.md and KICKOFF.md are how a cold session inherits this project.
# Their failure mode is going stale silently, which already happened once: an
# earlier HANDOFF duplicated numbers and still claimed sweeps were running
# days after they finished. These check the structural promises only -- that
# the sections a new session is pointed at actually exist.

from pathlib import Path

import pytest


@pytest.mark.parametrize("section", [
    "What the paper is about",
    "Already settled",
    "Rejected approaches",
    "Claims made and retracted",
    "Known weaknesses",
    "Harness behaviour",
    "Standing cautions",
])
def test_handoff_has_the_sections_kickoff_points_at(section):
    assert section in Path("HANDOFF.md").read_text(), (
        f"HANDOFF.md lost the '{section}' section that KICKOFF.md directs a new session to"
    )


def test_handoff_defers_numbers_to_results():
    # the split exists because duplicated numbers went stale; the pointer is
    # the only thing keeping the two files from contradicting each other
    text = Path("HANDOFF.md").read_text()
    assert "RESULTS.md" in text and "authoritative" in text


def test_kickoff_carries_the_calibration_warning():
    # the single most important thing a cold session cannot infer from code
    text = Path("KICKOFF.md").read_text()
    assert "retracted" in text.lower()
    assert "pgrep" in text, "the phantom-process gotcha costs a real debugging detour"


# --- PAPER.md integrity --------------------------------------------------
#
# PAPER.md is the export a writing agent works from. Its failure modes are
# losing a section, referencing a figure that was renamed, or quoting a number
# that no longer matches the generated source. The first two are checkable.

@pytest.mark.parametrize("section", [
    "The one-paragraph version", "The story", "The apparatus", "The findings",
    "Controls and negative results", "Do not claim these",
    "Related work and positioning", "Writing the paper",
    "Concrete material to quote", "Reproduction",
])
def test_paper_has_its_sections(section):
    assert section in Path("PAPER.md").read_text(), f"PAPER.md lost '{section}'"


def test_paper_figure_references_resolve():
    import re
    text = Path("PAPER.md").read_text()
    refs = re.findall(r"!\[[^\]]*\]\((figures/[^)]+)\)", text)
    assert refs, "PAPER.md references no figures"
    for r in refs:
        assert Path(r).exists(), f"PAPER.md references a missing figure: {r}"


def test_paper_defers_to_generated_results():
    # the whole point of the file split: prose must not become the source
    text = Path("PAPER.md").read_text()
    assert "RESULTS.md wins" in text

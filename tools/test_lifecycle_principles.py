"""The lifecycle principles reach every phase skill that must apply them.

Each principle is written once in the software-design-principles catalogue.
The skills of each phase (discover, specify, plan, build, debug, review,
done) link to it with a short prompt worded for that phase. The prompts live
in each skill's references/lifecycle-principles.md, which SKILL.md points
to in one line (progressive disclosure). This test keeps that matrix
honest: every expected link exists, resolves, and the catalogue index lists
every principle file.
"""

import re
import unittest
from pathlib import Path

SKILLS = Path(__file__).resolve().parent.parent / "skills"
CATALOGUE = SKILLS / "software-design-principles" / "references"
PRINCIPLES = CATALOGUE / "principles"

# principle file -> skills whose SKILL.md must link to it
LIFECYCLE_MATRIX = {
    "smallest-complete-change.md": [
        "design-thinking",
        "adzic-bdd",
        "to-tickets",
        "test-driven-development",
        "systematic-debugging",
        "bart-adversarial-reviewer",
    ],
    "clarity-over-brevity.md": [
        "test-driven-development",
        "bart-adversarial-reviewer",
    ],
    "never-cut-floor.md": [
        "design-thinking",
        "adzic-bdd",
        "to-tickets",
        "test-driven-development",
        "bart-adversarial-reviewer",
        "verification-before-completion",
    ],
    "scope-before-code.md": [
        "design-thinking",
        "adzic-bdd",
        "to-tickets",
        "test-driven-development",
        "systematic-debugging",
        "bart-adversarial-reviewer",
        "verification-before-completion",
    ],
    "declared-load.md": [
        "design-thinking",
        "adzic-bdd",
        "to-tickets",
        "bart-adversarial-reviewer",
    ],
    "evidence-first.md": [
        "test-driven-development",
        "systematic-debugging",
        "bart-adversarial-reviewer",
    ],
    "marked-shortcuts.md": [
        "to-tickets",
        "test-driven-development",
        "bart-adversarial-reviewer",
        "verification-before-completion",
    ],
    "declare-the-unchecked.md": [
        "design-thinking",
        "to-tickets",
        "systematic-debugging",
        "bart-adversarial-reviewer",
        "verification-before-completion",
    ],
    "split-before-appending.md": [
        "to-tickets",
        "test-driven-development",
        "bart-adversarial-reviewer",
    ],
    "consolidate-on-third-copy.md": [
        "to-tickets",
        "test-driven-development",
        "bart-adversarial-reviewer",
    ],
    "ratchet-dont-lecture.md": [
        "design-thinking",
        "bart-adversarial-reviewer",
        "verification-before-completion",
    ],
}

LINK = re.compile(r"\]\(([^)#\s]+)(?:#[^)]*)?\)")
LIFECYCLE_REF = "references/lifecycle-principles.md"


def links_in(path: Path) -> list[Path]:
    return [
        (path.parent / target).resolve()
        for target in LINK.findall(path.read_text())
        if not target.startswith(("http://", "https://", "mailto:"))
    ]


def phase_links(skill: str) -> list[Path]:
    """Links in a skill's SKILL.md plus its lifecycle reference, if present."""
    ref = SKILLS / skill / LIFECYCLE_REF
    extra = links_in(ref) if ref.is_file() else []
    return links_in(SKILLS / skill / "SKILL.md") + extra


class TestLifecyclePrinciples(unittest.TestCase):
    def test_each_phase_skill_links_to_its_principles(self):
        for principle, skills in LIFECYCLE_MATRIX.items():
            target = (PRINCIPLES / principle).resolve()
            self.assertTrue(target.is_file(), f"missing principle {principle}")
            for skill in skills:
                with self.subTest(principle=principle, skill=skill):
                    self.assertIn(target, phase_links(skill))

    def test_phase_skills_point_to_their_lifecycle_reference(self):
        """Progressive disclosure: SKILL.md keeps one pointer, detail loads on demand."""
        skills = {s for group in LIFECYCLE_MATRIX.values() for s in group}
        for skill in sorted(skills):
            ref = (SKILLS / skill / LIFECYCLE_REF).resolve()
            with self.subTest(skill=skill):
                self.assertTrue(ref.is_file(), f"{skill} has no {LIFECYCLE_REF}")
                self.assertIn(ref, links_in(SKILLS / skill / "SKILL.md"))

    def test_phase_skill_links_resolve(self):
        """Links from phase skills into the catalogue resolve.

        Only catalogue links count, so an unrelated broken link in a skill
        does not fail this test under a misleading name.
        """
        skills = {s for group in LIFECYCLE_MATRIX.values() for s in group}
        catalogue = CATALOGUE.resolve()
        for skill in sorted(skills):
            for target in phase_links(skill):
                if not target.is_relative_to(catalogue):
                    continue
                with self.subTest(skill=skill, target=target):
                    self.assertTrue(target.exists(), f"{skill} links to missing {target}")

    def test_index_lists_every_principle(self):
        indexed = set(links_in(CATALOGUE / "index.md"))
        for principle in PRINCIPLES.glob("*.md"):
            with self.subTest(principle=principle.name):
                self.assertIn(principle.resolve(), indexed)

    def test_principle_links_resolve(self):
        for principle in PRINCIPLES.glob("*.md"):
            for target in links_in(principle):
                with self.subTest(principle=principle.name, target=target):
                    self.assertTrue(target.exists())


if __name__ == "__main__":
    unittest.main()

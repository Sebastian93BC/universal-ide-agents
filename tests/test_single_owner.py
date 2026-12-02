"""Plan 013: un solo dueño por tema (T49 de la plantilla).

- `evidence-verification` deja de ser una regla siempre activa y queda como skill de revisión.
- `n8n-workflow-engineering` sale de `data-eng-n8n`: lo de n8n lo aporta el proyecto.
- `subagent-orchestration-patterns` sale de los perfiles de proyecto.
"""

from __future__ import annotations

import unittest

from tests._helpers import quiet  # noqa: F401  (carga scripts/ en sys.path)
import uia_lib

PROJECT_PROFILES = ["core", "data-eng-base", "data-eng-n8n", "data-eng-dagster-duckdb"]


class SingleOwnerTest(unittest.TestCase):
  @classmethod
  def setUpClass(cls) -> None:
    cls.assets = uia_lib.inventory()

  def resolve(self, pid: str) -> uia_lib.Selection:
    return uia_lib.resolve_profiles([pid], self.assets)

  def test_evidence_verification_is_not_a_rule(self):
    self.assertNotIn("evidence-verification", self.assets["rule"])
    for pid in uia_lib.list_profiles():
      self.assertNotIn("evidence-verification", self.resolve(pid).rules, pid)

  def test_evidence_verification_is_a_review_skill(self):
    skill = self.assets["skill"].get("evidence-verification")
    self.assertIsNotNone(skill, "falta la skill evidence-verification")
    self.assertEqual(skill.category, "core")
    text = skill.source.joinpath("SKILL.md").read_text(encoding="utf-8")
    description = next(l for l in text.splitlines() if l.startswith("description:"))
    self.assertRegex(description, r"[Rr]evis")
    self.assertIn("evidence-verification", self.resolve("data-eng-n8n").skills)

  def test_n8n_skill_out_of_n8n_profile(self):
    self.assertNotIn("n8n-workflow-engineering", self.resolve("data-eng-n8n").skills)
    self.assertIn("n8n-workflow-engineering", self.resolve("data-eng-full").skills)

  def test_orchestration_skill_out_of_project_profiles(self):
    for pid in PROJECT_PROFILES:
      self.assertNotIn("subagent-orchestration-patterns", self.resolve(pid).skills, pid)
    self.assertIn("subagent-orchestration-patterns", self.resolve("data-eng-full").skills)


if __name__ == "__main__":
  unittest.main()

"""Plan 012: el planner deja de ser un agente y pasa a ser la skill `task-plan`.

El plan lo escribe el IDE. La skill solo da pautas: remite a la guía del proyecto, pregunta y
espera ante preguntas que cambian el camino, y registra la tarea cuando lo diga el AGENTS.md.
"""

from __future__ import annotations

import unittest
from pathlib import Path

from tests._helpers import quiet  # noqa: F401  (carga scripts/ en sys.path)
import uia_lib

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "core" / "skills" / "core" / "task-plan" / "SKILL.md"


def skill_text() -> str:
  return SKILL.read_text(encoding="utf-8") if SKILL.exists() else ""


class PlannerIsNoLongerAnAgentTest(unittest.TestCase):
  def test_no_planner_agent(self):
    self.assertNotIn("planner", uia_lib.inventory()["agent"])

  def test_task_plan_skill_in_core_and_n8n_profile(self):
    assets = uia_lib.inventory()
    self.assertIn("task-plan", assets["skill"])
    self.assertEqual(assets["skill"]["task-plan"].category, "core")
    self.assertIn("task-plan", uia_lib.resolve_profiles(["data-eng-n8n"], assets).skills)


class TaskPlanSkillTest(unittest.TestCase):
  def test_defers_to_project_guide(self):
    text = skill_text()
    self.assertIn("El plan de la tarea", text)
    self.assertIn("docs/standards/naming-and-structure.md", text)

  def test_asks_and_waits_without_branches(self):
    text = skill_text()
    self.assertRegex(text, r"pregunta y espera")
    self.assertRegex(text, r"[Nn]unca planifiques ramas por cada respuesta posible")

  def test_registration_follows_agents_md(self):
    text = skill_text()
    self.assertRegex(text, r"[Rr]egistra la tarea cuando y donde lo diga el `?AGENTS\.md`? del proyecto")
    self.assertRegex(text, r"[Ss]i no lo dice, no la registres")

  def test_no_old_structure(self):
    text = skill_text()
    self.assertTrue(text, "la skill task-plan no existe")
    for old in ("Parser V5", "[VERIFICADO]", "Research Before Implementation", "Hallazgos"):
      self.assertNotIn(old, text)


if __name__ == "__main__":
  unittest.main()

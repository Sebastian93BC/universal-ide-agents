"""Plan 010: la nota de traspaso sigue el AGENTS.md del proyecto.

La skill `session-handoff` tiene que decir cuatro cosas: que el AGENTS.md del proyecto
manda sobre la sección y el orden, que sin indicación la entrada más reciente va al final,
que lo descartado tiene su campo, y que al retomar se lee la última entrada.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "core" / "skills" / "core" / "session-handoff" / "SKILL.md"


def skill_text() -> str:
  return SKILL.read_text(encoding="utf-8")


def section(text: str, start: str, end: str | None = None) -> str:
  """Texto entre el encabezado `## start` y el encabezado `## end` (o el final).

  Se corta en un encabezado concreto y no en cualquier `## `, porque el bloque de
  ejemplo de la skill contiene un `## Traspaso` que no es un encabezado de la skill.
  """
  stop = rf"^## {re.escape(end)}\b" if end else r"\Z"
  match = re.search(rf"^## {re.escape(start)}\b(.*?)(?={stop})", text, re.M | re.S)
  return match.group(1) if match else ""


class HandoffSkillTest(unittest.TestCase):
  def test_project_agents_md_takes_precedence(self):
    where = section(skill_text(), "Dónde", "Formato")
    self.assertRegex(where, r"AGENTS\.md`? del proyecto designa")
    self.assertIn("usa esos", where)

  def test_default_form_puts_latest_entry_last(self):
    text = skill_text()
    self.assertIn("al final", section(text, "Formato", "Reglas"))
    self.assertNotIn("arriba", text, "el orden antiguo (la más reciente arriba) sigue en la skill")

  def test_default_form_has_discarded_field(self):
    form = section(skill_text(), "Formato", "Reglas")
    self.assertIn("Descartado:", form)
    self.assertIn("Dónde quedó:", form)

  def test_discarded_is_always_written(self):
    rules = section(skill_text(), "Reglas")
    self.assertRegex(rules, r"Lo descartado siempre va en su campo")

  def test_resuming_reads_last_entry_first(self):
    rules = section(skill_text(), "Reglas")
    self.assertRegex(rules, r"Al retomar una tarea.*última entrada.*antes de afirmar")


if __name__ == "__main__":
  unittest.main()

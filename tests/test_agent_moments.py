"""Plan 015 (opción B con R2): cada agente del perfil de la plantilla dice su momento.

El chat no lanza agentes por su cuenta. La descripción de cada uno, que el IDE ve siempre, dice
en qué momento recomendarlo y que se lanza solo si la persona dice que sí.
"""

from __future__ import annotations

import re
import unittest

from tests._helpers import quiet  # noqa: F401  (carga scripts/ en sys.path)
import uia_lib

MOMENTS = {
    "code-reviewer": r"diseñada y optimizada, antes del paso a la herramienta de ETL o del despliegue",
    "data-modeling-architect": r"varias colecciones u operaciones",
    "docs-steward": r"antes de publicar una versión",
}
LAUNCH_ONLY_IF_YES = "lánzalo solo si la persona dice que sí"


def agent_text(name: str) -> str:
  return uia_lib.inventory()["agent"][name].source.read_text(encoding="utf-8")


def header(text: str, key: str) -> str:
  match = re.search(rf"^{key}:\s*(.*)$", text, re.M)
  return match.group(1) if match else ""


class AgentMomentsTest(unittest.TestCase):
  def test_each_agent_states_its_moment_and_waits(self):
    for name, moment in MOMENTS.items():
      description = header(agent_text(name), "description")
      self.assertRegex(description, moment, name)
      self.assertIn("Recomiéndalo", description, name)
      self.assertIn(LAUNCH_ONLY_IF_YES, description, name)
      # ": " dentro de un escalar YAML sin comillas es un error para un parser estricto.
      self.assertNotIn(": ", description, name)

  def test_no_agent_invites_proactive_delegation(self):
    for name, asset in uia_lib.inventory()["agent"].items():
      description = header(asset.source.read_text(encoding="utf-8"), "description")
      self.assertNotRegex(description.lower(), r"proactiv", name)

  def test_docs_steward_is_read_only(self):
    tools = header(agent_text("docs-steward"), "tools")
    self.assertEqual(tools, '["read", "search"]')

  def test_code_reviewer_covers_pipelines_and_personal_data(self):
    text = agent_text("code-reviewer").lower()
    for needle in ("missing != null", "whenmatched", "salidas vacías", "reintentos", "datos personales"):
      self.assertIn(needle, text)


if __name__ == "__main__":
  unittest.main()

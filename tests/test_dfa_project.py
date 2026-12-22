"""Plan 015: el perfil `dfa-project` para los proyectos de template-data-flow-automation.

Solo lo que el proyecto usa: tres agentes que se recomiendan en su momento, cinco skills,
dos reglas, el guardián y ningún servidor MCP.
"""

from __future__ import annotations

import json
import shutil
import unittest

from tests._helpers import make_project, quiet
import check
import deploy
import uia_lib

AGENTS = {"code-reviewer", "data-modeling-architect", "docs-steward"}
SKILLS = {"session-handoff", "task-plan", "evidence-verification", "universal-ide-agents-usage",
          "mongodb-schema-design"}
RULES = {"three-level-limits", "mongodb-bson-and-merge-invariants"}


class DfaProjectProfileTest(unittest.TestCase):
  def test_resolves_to_exactly_these_assets(self):
    sel = uia_lib.resolve_profiles(["dfa-project"])
    self.assertEqual(sel.resolved, ["dfa-project"])
    self.assertEqual(sel.agents, AGENTS)
    self.assertEqual(sel.skills, SKILLS)
    self.assertEqual(sel.rules, RULES)
    self.assertEqual(sel.mcp, set())

  def test_usage_skill_says_recommend_not_launch(self):
    text = (uia_lib.CORE_DIR / "skills/core/universal-ide-agents-usage/SKILL.md").read_text(encoding="utf-8")
    self.assertIn("dfa-project", text)
    self.assertRegex(text, r"[Ll]os agentes se recomiendan, no se lanzan")
    self.assertIn("solo si la persona dice que sí", text)


class CierreEnLaSesionTest(unittest.TestCase):
  """Plan 020 (decisión T62): el cierre de tarea se queda en la sesión."""

  def test_dfa_no_invoca_al_agente(self):
    contract = (uia_lib.REPO_ROOT / "docs/template-dfa-contract.md").read_text(encoding="utf-8")
    sec6 = contract[contract.index("## 6."):contract.index("## 7.")]
    self.assertIn("T62", sec6)
    self.assertIn("No invoca a `knowledge-harvester`", sec6)
    self.assertNotRegex(sec6, r"`dfa task close` invoca")
    self.assertNotIn("CANDIDATOS-HUB", sec6)
    self.assertIn("3. Descartado (T62)", contract)
    self.assertNotIn("knowledge-harvester", uia_lib.resolve_profiles(["dfa-project"]).agents)

  def test_el_agente_no_nombra_a_dfa(self):
    agent = (uia_lib.CORE_DIR / "agents/core/knowledge-harvester.agent.md").read_text(encoding="utf-8")
    self.assertNotIn("dfa", agent)

  def test_la_cosecha_lee_el_conocimiento_del_proyecto(self):
    example = json.loads((uia_lib.REPO_ROOT / "harvester/sources.example.json").read_text(encoding="utf-8"))
    self.assertIn("docs/project/knowledge.md", example["includePatterns"])


class DfaProjectDeployTest(unittest.TestCase):
  def setUp(self) -> None:
    self.project = make_project()

  def tearDown(self) -> None:
    shutil.rmtree(self.project, ignore_errors=True)

  def test_deploy_and_verify(self):
    code, out = quiet(deploy.main, ["--profile", "dfa-project", str(self.project)])
    self.assertEqual(code, 0, out)
    self.assertEqual({p.stem for p in (self.project / ".claude/agents").iterdir()}, AGENTS)
    self.assertEqual({p.name for p in (self.project / ".claude/skills").iterdir()}, SKILLS)
    self.assertEqual({p.stem for p in (self.project / ".claude/rules").iterdir()}, RULES)
    self.assertEqual({p.name for p in (self.project / ".agents/skills").iterdir()}, SKILLS)
    self.assertTrue((self.project / ".claude/hooks/universal-ide-agents-guard.py").is_file())
    self.assertFalse((self.project / ".claude/mcp.example.json").exists())
    self.assertFalse((self.project / ".agents/mcp_config.example.json").exists())
    manifest = json.loads((self.project / ".agents/universal-ide-agents.json").read_text())
    self.assertEqual(manifest["profiles"], ["dfa-project"])
    code, out = quiet(check.main, ["--project", str(self.project)])
    self.assertEqual(code, 0, out)


if __name__ == "__main__":
  unittest.main()

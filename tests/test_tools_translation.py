"""Plan 009: cada IDE recibe los nombres de herramientas que reconoce."""

from __future__ import annotations

from pathlib import Path
import re
import shutil
import unittest

from tests._helpers import make_project, quiet  # noqa: F401  (carga scripts/ en sys.path)

import check  # noqa: E402
import deploy  # noqa: E402
import uia_lib  # noqa: E402

SAMPLE = """---
name: sample
description: Agente de prueba.
tools: ["read", "search", "edit", "execute"]
---

Cuerpo.
"""


def tools_header(path: Path, fmt: str) -> list[str]:
  return check._declared_tools(path.read_text(encoding="utf-8"), fmt)


class TranslateTest(unittest.TestCase):
  def test_claude_names(self):
    out = uia_lib.translate_tools(SAMPLE, "claude")
    self.assertIn("tools: Read, Grep, Glob, Edit, Write, Bash", out)

  def test_antigravity_block_list(self):
    out = uia_lib.translate_tools(SAMPLE, "antigravity")
    self.assertIn("tools:\n  - view_file\n  - grep_search\n  - replace_file_content\n  - run_command", out)

  def test_vscode_unchanged(self):
    self.assertEqual(uia_lib.translate_tools(SAMPLE, "vscode"), SAMPLE)

  def test_no_tools_line_unchanged(self):
    text = "---\nname: x\ndescription: y\n---\nCuerpo\n"
    self.assertEqual(uia_lib.translate_tools(text, "claude"), text)

  def test_unknown_name_fails(self):
    bad = SAMPLE.replace('"execute"]', '"dagster"]')
    with self.assertRaises(uia_lib.ToolMappingError):
      uia_lib.translate_tools(bad, "claude")


class DeployHeadersTest(unittest.TestCase):
  def setUp(self) -> None:
    self.project = make_project()

  def tearDown(self) -> None:
    shutil.rmtree(self.project, ignore_errors=True)

  def test_three_destinations_have_their_own_names(self):
    code, out = quiet(deploy.main, ["--profile", "core", str(self.project)])
    self.assertEqual(code, 0, out)
    reviewer_claude = self.project / ".claude/agents/code-reviewer.md"
    reviewer_ag = self.project / ".agents/agents/code-reviewer.md"
    reviewer_vs = self.project / ".github/agents/code-reviewer.agent.md"
    claude = tools_header(reviewer_claude, "claude")
    self.assertTrue(claude)
    self.assertTrue(set(claude) <= uia_lib.CLAUDE_KNOWN_TOOLS, claude)
    self.assertIn("Read", claude)
    self.assertNotIn("read", claude)
    ag = tools_header(reviewer_ag, "antigravity")
    self.assertTrue(set(ag) <= uia_lib.ANTIGRAVITY_KNOWN_TOOLS, ag)
    self.assertIn("view_file", ag)
    self.assertIn('"read"', reviewer_vs.read_text(encoding="utf-8"))

  def test_every_deployed_agent_header_is_valid(self):
    code, out = quiet(deploy.main, ["--profile", "data-eng-n8n", str(self.project)])
    self.assertEqual(code, 0, out)
    self.assertEqual(check.check_agent_tools(self.project), [])
    for path in (self.project / ".claude/agents").glob("*.md"):
      self.assertNotRegex(path.read_text(encoding="utf-8"), re.compile(r"^tools:.*\"", re.M), path.name)

  def test_verifier_catches_wrong_name(self):
    quiet(deploy.main, ["--profile", "core", str(self.project)])
    target = self.project / ".claude/agents/code-reviewer.md"
    target.write_text(target.read_text(encoding="utf-8").replace("tools: Read", "tools: Lectura", 1), encoding="utf-8")
    problems = check.check_agent_tools(self.project)
    self.assertTrue(any("Lectura" in p for p in problems), problems)


if __name__ == "__main__":
  unittest.main()

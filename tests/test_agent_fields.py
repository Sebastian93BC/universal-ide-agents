"""model y effort del subagente: solo Claude Code los recibe; Antigravity y Copilot no."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import uia_lib  # noqa: E402

SAMPLE = """---
name: demo
description: Agente de prueba.
tools: ["read", "search"]
model: opus
effort: high
---

# Cuerpo

model: no es un campo aquí
"""


class AgentFieldsTest(unittest.TestCase):
  def test_drop_quita_solo_el_frontmatter(self) -> None:
    out = uia_lib.drop_claude_fields(SAMPLE)
    self.assertNotIn("model: opus", out)
    self.assertNotIn("effort: high", out)
    self.assertIn("model: no es un campo aquí", out)
    self.assertIn("name: demo", out)

  def test_claude_conserva_los_campos(self) -> None:
    out = uia_lib.translate_tools(SAMPLE, "claude")
    self.assertIn("model: opus", out)
    self.assertIn("effort: high", out)

  def test_el_compilado_de_claude_los_tiene_y_los_otros_no(self) -> None:
    sel = uia_lib.resolve_profiles(["core"])
    files = uia_lib.render(sel, targets=("antigravity", "claude", "vscode"))
    self.assertIn(b"effort: medium", files[".claude/agents/implementer.md"])
    self.assertNotIn(b"effort:", files[".agents/agents/implementer.md"])
    self.assertNotIn(b"model:", files[".github/agents/implementer.agent.md"])


if __name__ == "__main__":
  unittest.main()

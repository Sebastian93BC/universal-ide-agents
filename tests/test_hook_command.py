"""Plan 011: el comando del guardián no falla en un proyecto sin despliegue.

El comando de la sección 5 de docs/template-dfa-contract.md se ejecuta tal cual con `sh`,
como lo hace Claude Code. Sin el script debe salir con 0 y no escribir nada; con el script,
debe ejecutar el guardián.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests._helpers import quiet  # noqa: F401  (carga scripts/ en sys.path)

ROOT = Path(__file__).resolve().parent.parent
CONTRACT = ROOT / "docs" / "template-dfa-contract.md"
GUARD_SOURCE = ROOT / "core" / "hooks" / "universal-ide-agents-guard.py"
GUARD_NAME = ".claude/hooks/universal-ide-agents-guard.py"


def contract_command() -> str:
  text = CONTRACT.read_text(encoding="utf-8")
  section = re.search(r"^## 5\. .*?$(.*?)^## 6\.", text, re.M | re.S)
  assert section, "no se encuentra la sección 5 del contrato"
  block = re.search(r"```json\n(.*?)```", section.group(1), re.S)
  assert block, "la sección 5 no tiene bloque JSON"
  hooks = json.loads(block.group(1))["hooks"]["PreToolUse"]
  commands = [h["command"] for entry in hooks for h in entry["hooks"]]
  assert len(commands) == 1, commands
  return commands[0]


def run_hook(command: str, project: Path, event: dict) -> subprocess.CompletedProcess:
  env = {"PATH": os.environ.get("PATH", ""), "CLAUDE_PROJECT_DIR": str(project)}
  return subprocess.run(
      ["sh", "-c", command], input=json.dumps(event), capture_output=True, text=True,
      env=env, timeout=30,
  )


PRINTENV = {"tool_name": "Bash", "tool_input": {"command": "printenv"}}


class HookCommandTest(unittest.TestCase):
  def setUp(self) -> None:
    self.project = Path(tempfile.mkdtemp(prefix="uia-hook-"))
    self.addCleanup(shutil.rmtree, self.project, True)

  def test_contract_command_is_the_guarded_one(self):
    command = contract_command()
    self.assertIn(f"[ ! -f", command)
    self.assertIn("|| python3", command)
    self.assertIn(GUARD_NAME, command)

  def test_without_script_exits_zero_and_writes_nothing(self):
    result = run_hook(contract_command(), self.project, PRINTENV)
    self.assertEqual(result.returncode, 0, result.stderr)
    self.assertEqual(result.stdout, "")
    self.assertEqual(result.stderr, "")
    self.assertEqual(sorted(p.name for p in self.project.iterdir()), [])

  def test_with_script_runs_the_guard(self):
    target = self.project / GUARD_NAME
    target.parent.mkdir(parents=True)
    shutil.copy(GUARD_SOURCE, target)
    result = run_hook(contract_command(), self.project, PRINTENV)
    self.assertEqual(result.returncode, 0, result.stderr)
    decision = json.loads(result.stdout)["hookSpecificOutput"]["permissionDecision"]
    self.assertEqual(decision, "deny")

  def test_guard_header_shows_the_same_command(self):
    # En el código fuente, cada comilla doble del comando va escapada como \\".
    source = GUARD_SOURCE.read_text(encoding="utf-8")
    needle = contract_command().replace('"', '\\\\"')
    self.assertIn(needle, source)


if __name__ == "__main__":
  unittest.main()

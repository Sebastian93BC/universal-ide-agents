"""El hook que fija el modelo de cada subagente en Antigravity."""
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import uia_lib  # noqa: E402

SPEC = importlib.util.spec_from_file_location("models_hook", uia_lib.ANTIGRAVITY_MODELS_HOOK)
hook = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(hook)


def event(**args) -> dict:
  return {"toolCall": {"name": "invoke_subagent", "args": args}}


class ModelsHookTest(unittest.TestCase):
  def test_anade_el_modelo_del_agente(self) -> None:
    out = hook.evaluate(event(TypeName="docs-steward", Prompt="x"))
    self.assertEqual(out, {"decision": "allow", "overwrite": {"Model": "Gemini Hydrogen (Low)"}})

  def test_respeta_un_model_explicito_y_no_opina_de_otros(self) -> None:
    self.assertIsNone(hook.evaluate(event(TypeName="docs-steward", Model="inherit")))
    self.assertIsNone(hook.evaluate(event(TypeName="self")))
    self.assertIsNone(hook.evaluate({"toolCall": {"name": "run_command", "args": {}}}))

  def test_un_error_no_bloquea(self) -> None:
    done = subprocess.run([sys.executable, str(uia_lib.ANTIGRAVITY_MODELS_HOOK)], input="no es json", capture_output=True, text=True)
    self.assertEqual((done.returncode, done.stdout), (0, ""))

  def test_todos_los_agentes_tienen_modelo(self) -> None:
    self.assertEqual(sorted(hook.MODELS), sorted(uia_lib.inventory()["agent"]))

  def test_el_compilado_lo_lleva_y_el_despliegue_lo_conecta(self) -> None:
    sel = uia_lib.resolve_profiles(["dfa-project"])
    files = uia_lib.render(sel, targets=("antigravity",), connect_guard=True)
    self.assertIn(uia_lib.ANTIGRAVITY_MODELS_OUTPUT, files)
    hooks = json.loads(files[uia_lib.ANTIGRAVITY_HOOKS_OUTPUT])
    self.assertEqual(hooks["universal-ide-agents-models"]["PreToolUse"][0]["matcher"], "invoke_subagent")


if __name__ == "__main__":
  unittest.main()

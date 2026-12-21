#!/usr/bin/env python3
"""Modelo y thinking de cada subagente en Antigravity (hook `PreToolUse` de `invoke_subagent`).

El frontmatter de un agente de Antigravity solo admite niveles (`flash`, `pro`…), no un
modelo con su thinking. El parámetro `Model` de `invoke_subagent` sí, y este hook lo añade
según el agente. Un `Model` que ya venga en la llamada se respeta. Si el plan no ofrece el
modelo, la llamada falla con la lista de válidos: basta repetirla pasando `Model`.

Sin nada que cambiar, o ante cualquier error, no escribe nada y sale con 0.
Conexión: `.agents/hooks.json`, que añade el despliegue. Los nombres cambian con las
versiones de Antigravity: revisa la tabla si una invocación deja de funcionar.
"""
import json
import sys

MODELS = {
  "code-reviewer": "Gemini Neon (High)",
  "pipeline-reviewer": "Gemini Neon (High)",
  "data-modeling-architect": "Gemini Neon (High)",
  "data-security-auditor": "Gemini Neon (High)",
  "data-engineer": "Gemini Hydrogen (High)",
  "knowledge-harvester": "Gemini Hydrogen (High)",
  "implementer": "Gemini Hydrogen (Medium)",
  "tdd-cycle": "Gemini Hydrogen (Medium)",
  "pipeline-incident-triage": "Gemini Hydrogen (Medium)",
  "docs-steward": "Gemini Hydrogen (Low)",
}


def evaluate(event: dict) -> dict | None:
  """Respuesta del hook, o None si no hay nada que cambiar."""
  call = event.get("toolCall") or {}
  args = call.get("args") or {}
  if call.get("name") != "invoke_subagent" or args.get("Model"):
    return None
  model = MODELS.get(args.get("TypeName"))
  if model is None:
    return None
  return {"decision": "allow", "overwrite": {"Model": model}}


def main() -> int:
  try:
    result = evaluate(json.load(sys.stdin))
  except Exception:  # un error del hook no puede bloquear la invocación
    result = None
  if result is not None:
    print(json.dumps(result))
  return 0


if __name__ == "__main__":
  sys.exit(main())

"""Plan 016: cada cabecera de skill, agente o regla es YAML válido para un lector estricto.

Un ": " dentro de una descripción sin comillas lo rechaza un lector YAML estricto. Claude Code lo
tolera; de los demás IDE no hay garantía. Se comprueba de dos maneras:

- un comprobador de biblioteca estándar, que corre siempre (el verificador solo necesita python3);
- PyYAML `safe_load`, cuando está instalado. CI lo instala, así que allí corre siempre.
"""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FOLDERS = [
    "core/agents", "core/skills", "core/rules",
    ".agents/agents", ".agents/skills", ".agents/rules",
    ".claude/agents", ".claude/skills", ".claude/rules",
    ".github/agents", ".github/skills", ".github/instructions",
]
KEY_RE = re.compile(r"^([A-Za-z_][\w-]*):(?:[ \t]+(.*))?$")
LIST_ITEM_RE = re.compile(r"^[ ]+- (.*)$")
PLAIN_START = set("`@&*!%|>,[]{}#'\"")

try:
  import yaml  # type: ignore
except ImportError:  # pragma: no cover - depende de la máquina
  yaml = None


def frontmatters() -> dict[str, str]:
  out: dict[str, str] = {}
  for folder in FOLDERS:
    for path in sorted((ROOT / folder).rglob("*.md")):
      text = path.read_text(encoding="utf-8")
      if not text.startswith("---\n"):
        continue
      end = text.find("\n---\n", 4)
      if end != -1:
        out[path.relative_to(ROOT).as_posix()] = text[4:end + 1]
  return out


def plain_scalar_problem(value: str) -> str | None:
  """Lo que un lector estricto rechaza en un escalar sin comillas, o None."""
  if not value:
    return None
  if value[0] in PLAIN_START or value[:2] in ("- ", "? ", ": "):
    return f"empieza por un indicador de YAML: {value[:20]!r}"
  if ": " in value or "\t" in value:
    return f"lleva ': ' dentro: ...{value[max(0, value.find(': ') - 25):value.find(': ') + 10]!r}..."
  if value.endswith(":"):
    return "termina en ':'"
  if " #" in value:
    return "lleva ' #', que YAML lee como comentario"
  return None


def value_problem(value: str) -> str | None:
  value = value.strip()
  if value[:1] in ('"', "'"):
    return None if len(value) > 1 and value[-1] == value[0] else "comillas sin cerrar"
  if value[:1] in ("[", "{"):
    try:
      json.loads(value)
    except ValueError:
      return "lista o mapa en línea que no es JSON"
    return None
  return plain_scalar_problem(value)


def strict_problems(frontmatter: str) -> list[str]:
  """Comprobador de biblioteca estándar para las cabeceras de este repositorio."""
  problems: list[str] = []
  for n, line in enumerate(frontmatter.splitlines(), 1):
    if not line.strip() or line.lstrip().startswith("#"):
      continue
    key = KEY_RE.match(line)
    item = LIST_ITEM_RE.match(line)
    value = (key.group(2) or "") if key else item.group(1) if item else None
    if value is None:
      problems.append(f"línea {n}: no es 'clave: valor' ni un elemento de lista")
      continue
    problem = value_problem(value or "")
    if problem:
      problems.append(f"línea {n} ({key.group(1) if key else 'lista'}): {problem}")
  return problems


# Muestra: (válida para el comprobador, la carga PyYAML).
SAMPLES = {
    "description: Uso normal, con comas (y paréntesis) y $merge.\n": (True, True),
    "description: Assets en Dagster — recursos con dg.EnvVar.\n": (True, True),
    'applyTo: "**/*.py,**/*.sh"\n': (True, True),
    'tools: ["read", "search"]\n': (True, True),
    "tools:\n  - view_file\n  - grep_search\n": (True, True),
    "description: Assets en Dagster: recursos.\n": (False, False),
    "description: Contratos (contract: enforced: true).\n": (False, False),
    "description: `name` al principio.\n": (False, False),
    # PyYAML la carga, pero corta la descripción en el " #" sin avisar: el comprobador la rechaza.
    "description: texto # con almohadilla\n": (False, True),
}


class FrontmatterYamlTest(unittest.TestCase):
  def test_checker_agrees_with_strict_reader_on_samples(self):
    for sample, (valid, loads) in SAMPLES.items():
      self.assertEqual(not strict_problems(sample), valid, sample)
      if yaml is not None:
        try:
          yaml.safe_load(sample)
          parsed = True
        except yaml.YAMLError:
          parsed = False
        self.assertEqual(parsed, loads, f"PyYAML no coincide: {sample}")

  def test_every_frontmatter_passes_the_checker(self):
    found = frontmatters()
    self.assertGreater(len(found), 100)
    bad = {path: strict_problems(fm) for path, fm in found.items()}
    bad = {path: problems for path, problems in bad.items() if problems}
    self.assertEqual(bad, {}, f"{len(bad)} cabeceras no válidas")

  def test_every_frontmatter_loads_with_pyyaml(self):
    if yaml is None:
      self.skipTest("PyYAML no está instalado; CI lo instala y lo comprueba")
    bad: dict[str, str] = {}
    for path, fm in frontmatters().items():
      try:
        data = yaml.safe_load(fm)
        if not isinstance(data, dict):
          bad[path] = "no es un mapa"
      except yaml.YAMLError as exc:
        bad[path] = str(exc).splitlines()[0]
    self.assertEqual(bad, {}, f"{len(bad)} cabeceras no válidas")


if __name__ == "__main__":
  unittest.main()

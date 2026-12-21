"""Biblioteca común de universal-ide-agents: inventario de core/, perfiles y compilación.

La usan `validate_and_build.py` (compila todo hacia este repositorio),
`deploy.py` (compila el subconjunto de un perfil hacia un proyecto) y
`check.py` (verifica que lo compilado coincide con core/). Así las tres
herramientas producen exactamente los mismos archivos.

Solo biblioteca estándar.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re

REPO_ROOT = Path(__file__).resolve().parent.parent
CORE_DIR = REPO_ROOT / "core"
PROFILES_DIR = REPO_ROOT / "profiles"
MCP_TEMPLATE = CORE_DIR / "mcp" / "templates" / "data-eng-full.mcp.json"
GUARD_HOOK = CORE_DIR / "hooks" / "universal-ide-agents-guard.py"
# Conecta el guardián en Antigravity (plan 022). Solo lo escribe el despliegue en un proyecto.
ANTIGRAVITY_HOOKS = CORE_DIR / "hooks" / "antigravity.hooks.json"
ANTIGRAVITY_MODELS_HOOK = CORE_DIR / "hooks" / "universal-ide-agents-models.py"
CHANGELOG = REPO_ROOT / "CHANGELOG.md"
SANITIZATION_RULES = REPO_ROOT / "harvester" / "schema" / "sanitization_rules.json"
# Términos propios de quien mantiene el repositorio (sus clientes); ignorado por git.
SANITIZATION_LOCAL = REPO_ROOT / "harvester" / "sanitization.local.json"

# Categorías que solo sirven dentro de este repositorio y nunca se despliegan.
HUB_ONLY_CATEGORIES = {"hub"}

TARGETS = ("antigravity", "claude", "vscode")
TARGET_ROOTS = {"antigravity": ".agents", "claude": ".claude", "vscode": ".github"}

# Subcarpetas que la compilación gestiona por completo en cada raíz.
MANAGED_SUBDIRS = {
    "antigravity": ("skills", "rules", "agents", "hooks"),
    "claude": ("skills", "rules", "agents", "hooks"),
    "vscode": ("skills", "instructions", "agents"),
}
MCP_OUTPUTS = {
    "antigravity": ".agents/mcp_config.example.json",
    "claude": ".claude/mcp.example.json",
}
GUARD_OUTPUT = ".claude/hooks/universal-ide-agents-guard.py"
ANTIGRAVITY_GUARD_OUTPUT = ".agents/hooks/universal-ide-agents-guard.py"
ANTIGRAVITY_HOOKS_OUTPUT = ".agents/hooks.json"
ANTIGRAVITY_MODELS_OUTPUT = ".agents/hooks/universal-ide-agents-models.py"
MANIFEST_PATH = ".agents/universal-ide-agents.json"
ROOT_FILES = ("AGENTS.md", "CLAUDE.md", "GEMINI.md")

# Copias de conflicto de sincronización (iCloud, Finder): "SKILL 2.md", "init_skill 3.py".
SYNC_DUPLICATE_RE = re.compile(r" \d+(\.[^/]*)?$")
IGNORED_NAMES = {".DS_Store", "__pycache__"}

FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)


class ProfileError(ValueError):
  """Perfil inexistente, ciclo de `extends` o referencia a un activo que no existe."""


@dataclass(frozen=True)
class Asset:
  kind: str  # "agent" | "skill" | "rule"
  name: str
  category: str
  source: Path  # archivo (agente, regla) o carpeta (skill)


def is_sync_duplicate(name: str) -> bool:
  return bool(SYNC_DUPLICATE_RE.search(name))


def parse_frontmatter(text: str) -> dict[str, str]:
  match = FRONTMATTER_RE.match(text)
  if not match:
    return {}
  data: dict[str, str] = {}
  for line in match.group(1).splitlines():
    if ":" in line:
      key, val = line.split(":", 1)
      data[key.strip()] = val.strip().strip('"').strip("'")
  return data


def sha256(data: bytes) -> str:
  return "sha256:" + hashlib.sha256(data).hexdigest()


def source_version() -> str:
  """Primera versión `## X.Y.Z` del CHANGELOG."""
  if CHANGELOG.exists():
    m = re.search(r"^##\s+(\d+\.\d+\.\d+[\w.-]*)", CHANGELOG.read_text(encoding="utf-8"), re.MULTILINE)
    if m:
      return m.group(1)
  return "0.0.0"


def load_sanitization_rules() -> dict:
  """Reglas de sanitización: las públicas más las locales (harvester/sanitization.local.json).

  El archivo local solo aporta listas que se suman a las públicas
  (`forbiddenClientTerms`, `forbiddenSecretPatterns`, `forbiddenPathPatterns`).
  """
  rules = json.loads(SANITIZATION_RULES.read_text(encoding="utf-8")) if SANITIZATION_RULES.exists() else {}
  if SANITIZATION_LOCAL.exists():
    local = json.loads(SANITIZATION_LOCAL.read_text(encoding="utf-8"))
    for key in ("forbiddenClientTerms", "forbiddenSecretPatterns", "forbiddenPathPatterns"):
      merged = list(rules.get(key, []))
      merged += [v for v in local.get(key, []) if v not in merged]
      rules[key] = merged
  return rules


def client_term_regexes(rules: dict) -> list[re.Pattern]:
  """El guion bajo cuenta como separador: "proyectos_acme" contiene "acme"."""
  return [re.compile(rf"(?<![A-Za-z0-9]){rx}(?![A-Za-z0-9])", re.IGNORECASE) for rx in rules.get("forbiddenClientTerms", [])]



# --- Herramientas de los agentes (plan 009) ----------------------------------
# core/ usa los nombres de VS Code Copilot. Cada IDE recibe los suyos.
CORE_TOOLS = ("read", "search", "edit", "execute")
CLAUDE_TOOLS = {
    "read": ["Read"],
    "search": ["Grep", "Glob"],
    "edit": ["Edit", "Write"],
    "execute": ["Bash"],
}
ANTIGRAVITY_TOOLS = {
    "read": ["view_file"],
    # Antigravity no siempre entrega grep_search: se busca con comandos (plan 026).
    "search": ["grep_search", "run_command"],
    "edit": ["replace_file_content"],
    "execute": ["run_command"],
}
# Nombres válidos de Claude Code que usa el verificador (documentación de subagentes).
CLAUDE_KNOWN_TOOLS = {"Read", "Grep", "Glob", "Edit", "Write", "Bash", "NotebookEdit", "WebFetch", "WebSearch", "TodoWrite", "Skill", "ToolSearch"}
ANTIGRAVITY_KNOWN_TOOLS = {name for names in ANTIGRAVITY_TOOLS.values() for name in names}


class ToolMappingError(ValueError):
  """Un agente declara un nombre de herramienta que no se sabe traducir."""


def _frontmatter_tools(text: str) -> tuple[str, list[str]] | None:
  """Línea `tools:` del frontmatter y su lista de nombres, o None si el agente no declara tools."""
  match = FRONTMATTER_RE.match(text)
  if not match:
    return None
  for line in match.group(1).splitlines():
    if line.startswith("tools:"):
      raw = line[len("tools:"):].strip()
      try:
        names = json.loads(raw) if raw else []
      except json.JSONDecodeError as exc:
        raise ToolMappingError(f"tools no es una lista JSON: {raw!r}") from exc
      return line, names
  return None


def translate_tools(text: str, target: str) -> str:
  """Reescribe la línea `tools:` del frontmatter para el IDE de destino."""
  found = _frontmatter_tools(text)
  if found is None:
    return text
  line, names = found
  unknown = [n for n in names if n not in CORE_TOOLS]
  if unknown:
    raise ToolMappingError(f"nombre de herramienta sin traducción: {unknown} (válidos: {list(CORE_TOOLS)})")
  if target == "vscode":
    return text
  if target == "claude":
    out: list[str] = []
    for n in names:
      for tool in CLAUDE_TOOLS[n]:
        if tool not in out:
          out.append(tool)
    replacement = f"tools: {', '.join(out)}" if out else "tools:"
  elif target == "antigravity":
    out = []
    for n in names:
      for tool in ANTIGRAVITY_TOOLS[n]:
        if tool not in out:
          out.append(tool)
    replacement = "tools:" + "".join(f"\n  - {tool}" for tool in out) if out else "tools: []"
  else:
    raise ToolMappingError(f"destino desconocido: {target}")
  return text.replace(line, replacement, 1)


# Campos que solo entiende Claude Code (`model` y `effort` del subagente). Antigravity y
# Copilot no los aceptan con estos valores, así que se quitan de su frontmatter.
CLAUDE_ONLY_FIELDS = ("model:", "effort:")


def drop_claude_fields(text: str) -> str:
  """Quita `model:` y `effort:` del frontmatter (no del cuerpo) para los IDE que no los usan."""
  match = FRONTMATTER_RE.match(text)
  if not match:
    return text
  kept = [line for line in match.group(1).splitlines() if not line.startswith(CLAUDE_ONLY_FIELDS)]
  return "---\n" + "\n".join(kept) + "\n---\n" + text[match.end():]


# --- Inventario --------------------------------------------------------------

def inventory() -> dict[str, dict[str, Asset]]:
  """Todos los activos de core/, por tipo y nombre."""
  assets: dict[str, dict[str, Asset]] = {"agent": {}, "skill": {}, "rule": {}}
  for f in sorted((CORE_DIR / "agents").glob("*/*.agent.md")):
    name = f.name[: -len(".agent.md")]
    assets["agent"][name] = Asset("agent", name, f.parent.name, f)
  for f in sorted((CORE_DIR / "skills").glob("*/*/SKILL.md")):
    assets["skill"][f.parent.name] = Asset("skill", f.parent.name, f.parent.parent.name, f.parent)
  for f in sorted((CORE_DIR / "rules").glob("*/*.rule.md")):
    name = f.name[: -len(".rule.md")]
    assets["rule"][name] = Asset("rule", name, f.parent.name, f)
  return assets


def skill_files(skill_dir: Path) -> list[Path]:
  """Archivos de una skill, sin basura del sistema ni copias de conflicto."""
  files = []
  for p in sorted(skill_dir.rglob("*")):
    rel = p.relative_to(skill_dir)
    if any(part in IGNORED_NAMES or is_sync_duplicate(part) for part in rel.parts):
      continue
    if p.is_file() and not p.name.endswith((".pyc", ".pyo")):
      files.append(p)
  return files


# --- Perfiles ----------------------------------------------------------------

@dataclass
class Selection:
  profiles: list[str]
  resolved: list[str]
  agents: set[str]
  skills: set[str]
  rules: set[str]
  mcp: set[str]


def list_profiles() -> list[str]:
  return sorted(p.stem for p in PROFILES_DIR.glob("*.json"))


def _load_profile(pid: str) -> dict:
  path = PROFILES_DIR / f"{pid}.json"
  if not path.exists():
    raise ProfileError(f"perfil '{pid}' no existe (disponibles: {', '.join(list_profiles())})")
  data = json.loads(path.read_text(encoding="utf-8"))
  if data.get("profileId") != pid:
    raise ProfileError(f"profiles/{pid}.json declara profileId '{data.get('profileId')}'")
  return data


def resolve_profiles(profile_ids: list[str], assets: dict[str, dict[str, Asset]] | None = None) -> Selection:
  """Une uno o varios perfiles, siguiendo `extends`. Falla ante cualquier referencia rota."""
  assets = assets or inventory()
  sel = Selection(list(profile_ids), [], set(), set(), set(), set())
  mcp_available = set(json.loads(MCP_TEMPLATE.read_text(encoding="utf-8"))["mcpServers"])

  def pick(kind: str, categories: list[str], names: list[str], pid: str) -> set[str]:
    out: set[str] = set()
    known_cats = {a.category for a in assets[kind].values()}
    for cat in categories:
      if cat in HUB_ONLY_CATEGORIES:
        raise ProfileError(f"[{pid}] la categoría '{cat}' es solo de este repositorio y no se despliega")
      if cat not in known_cats:
        raise ProfileError(f"[{pid}] categoría de {kind} inexistente: '{cat}'")
      out |= {n for n, a in assets[kind].items() if a.category == cat}
    for n in names:
      if n not in assets[kind]:
        raise ProfileError(f"[{pid}] {kind} inexistente: '{n}'")
      if assets[kind][n].category in HUB_ONLY_CATEGORIES:
        raise ProfileError(f"[{pid}] '{n}' es solo de este repositorio y no se despliega")
      out.add(n)
    return out

  def visit(pid: str, stack: tuple[str, ...]) -> None:
    if pid in stack:
      raise ProfileError("ciclo en extends: " + " -> ".join(stack + (pid,)))
    if pid in sel.resolved:
      return
    data = _load_profile(pid)
    for parent in data.get("extends", []):
      visit(parent, stack + (pid,))
    sel.agents |= pick("agent", data.get("agentCategories", []), data.get("agents", []), pid)
    sel.skills |= pick("skill", data.get("skillCategories", []), data.get("skills", []), pid)
    sel.rules |= pick("rule", data.get("ruleCategories", []), data.get("rules", []), pid)
    for server in data.get("mcpTemplates", []):
      if server not in mcp_available:
        raise ProfileError(f"[{pid}] servidor MCP sin plantilla: '{server}'")
      sel.mcp.add(server)
    sel.resolved.append(pid)

  if not profile_ids:
    raise ProfileError("hace falta al menos un perfil")
  for pid in profile_ids:
    visit(pid, ())
  return sel


def full_selection(assets: dict[str, dict[str, Asset]] | None = None) -> Selection:
  """Todo core/, incluidos los activos del hub (para compilar este repositorio)."""
  assets = assets or inventory()
  mcp_all = set(json.loads(MCP_TEMPLATE.read_text(encoding="utf-8"))["mcpServers"])
  return Selection(["*"], ["*"], set(assets["agent"]), set(assets["skill"]), set(assets["rule"]), mcp_all)


# --- Compilación -------------------------------------------------------------

def render(selection: Selection, targets: tuple[str, ...] | list[str] = TARGETS,
           assets: dict[str, dict[str, Asset]] | None = None, connect_guard: bool = False) -> dict[str, bytes]:
  """Archivos compilados {ruta relativa: contenido} para la selección y los IDE pedidos.

  Con `connect_guard` (el despliegue en un proyecto) añade `.agents/hooks.json`, que
  conecta el guardián en Antigravity. La compilación de este repositorio no lo añade:
  como en Claude Code, aquí está el script pero nada lo conecta.
  """
  assets = assets or inventory()
  out: dict[str, bytes] = {}

  for name in sorted(selection.skills):
    sdir = assets["skill"][name].source
    for f in skill_files(sdir):
      rel = f.relative_to(sdir).as_posix()
      data = f.read_bytes()
      for t in targets:
        out[f"{TARGET_ROOTS[t]}/skills/{name}/{rel}"] = data

  for name in sorted(selection.agents):
    text = assets["agent"][name].source.read_text(encoding="utf-8")
    if "antigravity" in targets:
      out[f".agents/agents/{name}.md"] = translate_tools(drop_claude_fields(text), "antigravity").encode("utf-8")
    if "claude" in targets:
      out[f".claude/agents/{name}.md"] = translate_tools(text, "claude").encode("utf-8")
    if "vscode" in targets:
      out[f".github/agents/{name}.agent.md"] = translate_tools(drop_claude_fields(text), "vscode").encode("utf-8")

  for name in sorted(selection.rules):
    data = assets["rule"][name].source.read_bytes()
    if "antigravity" in targets:
      out[f".agents/rules/{name}.md"] = data
    if "claude" in targets:
      out[f".claude/rules/{name}.md"] = data
    if "vscode" in targets:
      out[f".github/instructions/{name}.instructions.md"] = data

  if selection.mcp:
    template = json.loads(MCP_TEMPLATE.read_text(encoding="utf-8"))
    servers = {k: v for k, v in template["mcpServers"].items() if k in selection.mcp}
    data = (json.dumps({"mcpServers": servers}, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    for t, path in MCP_OUTPUTS.items():
      if t in targets:
        out[path] = data

  if "claude" in targets and GUARD_HOOK.exists():
    out[GUARD_OUTPUT] = GUARD_HOOK.read_bytes()
  if "antigravity" in targets and GUARD_HOOK.exists():
    out[ANTIGRAVITY_GUARD_OUTPUT] = GUARD_HOOK.read_bytes()
    if connect_guard:
      out[ANTIGRAVITY_HOOKS_OUTPUT] = ANTIGRAVITY_HOOKS.read_bytes()
  if "antigravity" in targets and selection.agents:
    out[ANTIGRAVITY_MODELS_OUTPUT] = ANTIGRAVITY_MODELS_HOOK.read_bytes()

  return out


def managed_files_on_disk(root: Path, targets: tuple[str, ...] | list[str] = TARGETS) -> dict[str, Path]:
  """Archivos presentes en las subcarpetas gestionadas (y ejemplos MCP) de `root`."""
  found: dict[str, Path] = {}
  for t in targets:
    for sub in MANAGED_SUBDIRS[t]:
      base = root / TARGET_ROOTS[t] / sub
      if base.is_dir():
        for p in base.rglob("*"):
          if p.is_file() and p.name not in IGNORED_NAMES and "__pycache__" not in p.parts:
            found[p.relative_to(root).as_posix()] = p
    if t in MCP_OUTPUTS and (root / MCP_OUTPUTS[t]).is_file():
      found[MCP_OUTPUTS[t]] = root / MCP_OUTPUTS[t]
  return found


def root_file_hashes(project: Path) -> dict[str, str | None]:
  return {
      name: (sha256((project / name).read_bytes()) if (project / name).is_file() else None)
      for name in ROOT_FILES
  }

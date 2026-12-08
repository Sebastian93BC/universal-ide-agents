#!/usr/bin/env python3
"""Guardián de límites en tres niveles para Claude Code y Antigravity (hook PreToolUse).

Aplica las comprobaciones de la regla `three-level-limits`:

- Nunca (deny): leer `.env`/`.env.*` (salvo `.env.example`), imprimir secretos,
  borrar colecciones o tablas, leer el llavero (el programa `security` salvo
  `list-keychains` sin `-s` y `show-keychain-info`; el almacén de dfa,
  `data_flow_automation.store` y `MacKeychain`; la carpeta `Keychains` y los
  archivos `.keychain`/`.keychain-db`) y `dfa secret` salvo `dfa secret log`.
- Preguntar primero (ask): escribir en bases de ambientes del cliente,
  desplegar, `git commit` / `git push`, `docker run` sin `--rm` y borrar
  volúmenes de Docker (`docker volume rm|remove|prune`,
  `docker system prune --volumes`, `docker compose down -v`).
- Siempre (ask si no se cumple): editar archivos solo en la rama `local`
  cuando esa rama existe.

Buscar o leer el nombre de un comando (`grep`, `cat`, `git log`...) no es ejecutarlo:
esos tramos no cuentan para ambientes, despliegues, git, borrados, `security` ni
`dfa secret`. Leer un `.env` o un llavero sigue prohibido. El cuerpo de un heredoc que escriben cat o tee es texto, y nombrar
la variable de un secreto en un texto que no la expande no es imprimirla.

Lee el evento JSON de stdin y, si hay algo que decir, escribe en stdout
`{"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": ..., ...}}`.
Es una segunda capa, no una frontera de seguridad. Solo biblioteca estándar.

Se conecta desde `.claude/settings.json` del proyecto:

  "hooks": {"PreToolUse": [{"matcher": "Bash|Read|Grep|Glob|Edit|Write|MultiEdit|NotebookEdit",
    "hooks": [{"type": "command",
      "command": "[ ! -f \\"$CLAUDE_PROJECT_DIR/.claude/hooks/universal-ide-agents-guard.py\\" ] || python3 \\"$CLAUDE_PROJECT_DIR\\"/.claude/hooks/universal-ide-agents-guard.py"}]}]}

En Antigravity (`--antigravity`, plan 022) lo conecta `.agents/hooks.json`, que despliega
la capa (fuente: `core/hooks/antigravity.hooks.json`). Antigravity lanza el hook desde
`.agents/`. Traduce sus herramientas a las de Claude Code (`ANTIGRAVITY_TOOLS`) y responde
`{"decision": "deny"|"force_ask", "reason": ...}`; sin objeción o ante un error, nada y
código 0, porque allí `{}` deniega y un código distinto de 0 bloquea la llamada.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys

# --- Nunca: credenciales -----------------------------------------------------

ENV_FILE_RE = re.compile(r"^\.env(\.[A-Za-z0-9_.-]+)?$")
ENV_ALLOWED = {".env.example"}
ENV_IN_COMMAND_RE = re.compile(
    r"(?:^|[\s'\"=/<>:(])(\.env(?:\.[A-Za-z0-9_-]+)*)(?=$|[\s'\";|&)<>])"
)
# Comandos que mencionan .env sin revelar su contenido.
ENV_SAFE_COMMANDS = {"ls", "test", "[", "stat"}
ENV_SAFE_GIT = {"check-ignore", "status"}

PRINTENV_RE = re.compile(r"(?:^|[;&|(]\s*|\s)(printenv)\b")
ENV_ALONE_RE = re.compile(r"(?:^|[;&|(]\s*)env\s*(?:$|[;&|)])")
SECRET_VAR = r"[A-Za-z0-9_]*(?:KEY|TOKEN|SECRET|PASSWORD|PASSWD|PASS|URI)[A-Za-z0-9_]*"
# Plan 019: se busca en el texto que el shell expande (sin comillas simples, sin `\$`, sin
# comentarios) y en la misma línea. Nombrar la variable en un texto literal no la imprime.
ECHO_SECRET_RE = re.compile(
    r"\b(?:echo|printf)\b[^;&|\n]*\$\{?" + SECRET_VAR + r"\}?", re.IGNORECASE
)
SECRET_EXPANSION_RE = re.compile(r"(?<!\\)\$\{?" + SECRET_VAR + r"\}?", re.IGNORECASE)

# Heredoc: `<<EOF`, `<<-EOF`, `<<'EOF'`, `<<"EOF"`, `<<\EOF` (no `<<<`). Con el delimitador
# entre comillas o con `\`, el cuerpo no se expande.
HEREDOC_RE = re.compile(r"(?<!<)<<(?!<)(-?)[ \t]*(?:'([^'\n]+)'|\"([^\"\n]+)\"|\\(\w+)|(\w+))")
# El cuerpo que cat o tee escriben es texto; el que recibe un shell, mongosh o psql se ejecuta.
HEREDOC_TEXT_CONSUMERS = {"cat", "tee"}
SHELLS = {"sh", "bash", "zsh", "dash", "ksh"}
# Redirige la salida estándar a un archivo. `>&2`, `>/dev/stderr` o `>/dev/tty` no cuentan:
# también acaban en el historial.
FILE_REDIRECT_RE = re.compile(r"(?<![0-9&])1?>>?[ \t]*(?!&|/dev/(?:stdout|stderr|tty|fd/[12])\b)\S")
HERESTRING_SECRET_RE = re.compile(
    r"\b(?:cat|tee)\b[^;&|\n]*<<<[^;&|\n]*\$\{?" + SECRET_VAR + r"\}?", re.IGNORECASE
)

# --- Nunca: el llavero y los secretos de dfa (plan 021) -------------------------

# Subcomandos de `security` según `man security` (macOS). Solo pasan dos, y
# `list-keychains` sin `-s`, que reescribe la lista de búsqueda de llaveros.
SECURITY_SUBCOMMANDS = frozenset("""
help list-keychains default-keychain login-keychain create-keychain delete-keychain lock-keychain
unlock-keychain set-keychain-settings set-keychain-password show-keychain-info dump-keychain
create-keypair add-generic-password add-internet-password add-certificates find-generic-password
delete-generic-password set-generic-password-partition-list find-internet-password
delete-internet-password set-internet-password-partition-list find-key set-key-partition-list
find-certificate find-identity delete-certificate delete-identity set-identity-preference
get-identity-preference create-db export import cms install-mds add-trusted-cert remove-trusted-cert
dump-trust-settings user-trust-settings-enable trust-settings-export trust-settings-import verify-cert
authorize authorizationdb execute-with-privileges leaks smartcards list-smartcards export-smartcard error
""".split())
SECURITY_ALLOWED = {"list-keychains", "show-keychain-info"}
# El programa, solo o con su ruta (`/usr/bin/security`).
SECURITY_RE = re.compile(r"(?<![\w.$-])(?:[\w.~-]*/)*security(?![\w.-])")
# Principio de un comando: inicio del tramo (también tras `sudo`, `env`, `xargs`... o
# `VAR=valor`) o justo después de `$(`, de una comilla invertida o de un `(` que abre.
COMMAND_START_RE = re.compile(
    r"(?:^|\$\(|`|(?:^|\s)[({])\s*"
    r"(?:(?:sudo|env|command|exec|nohup|time|xargs)(?:\s+-\S+)*\s+|\w+=\S*\s+)*$"
)
SECURITY_INTERACTIVE_RE = re.compile(r"-[hilqv]*[ip][hilqv]*")
# El almacén de secretos de dfa, que llama a `security` por dentro: el comando no lo nombra.
DFA_KEYCHAIN_API_RE = re.compile(
    r"\bMacKeychain\b|\bdata_flow_automation\.store\b"
    r"|\bfrom\s+data_flow_automation\s+import\b[^;\n]*\bstore\b"
)
# La carpeta `Keychains` o un archivo de llavero. APFS no distingue mayúsculas.
KEYCHAIN_RE = re.compile(r"(?<![\w.-])Keychains(?![\w.-])|\.keychain(?:-db)?(?![\w-])", re.IGNORECASE)
# `dfa secret` y lo que lo sigue: solo pasa `log`, que muestra nombres y nunca valores.
DFA_SECRET_RE = re.compile(r"\bdfa(?:\s+--?[\w-]+(?:=\S+)?)*\s+secret\b(?:\s+([^\s;&|)]+))?")
DFA_SECRET_ALLOWED = {"log"}

# --- Nunca: borrar colecciones o tablas -------------------------------------

DROP_RES = [
    re.compile(r"\.drop\(\s*\)"),
    re.compile(r"\bdropCollection\b"),
    re.compile(r"\bdropDatabase\b"),
    re.compile(r"\bDROP\s+(?:TABLE|SCHEMA|DATABASE|COLLECTION|VIEW)\b", re.IGNORECASE),
    re.compile(r"\bTRUNCATE\b", re.IGNORECASE),
]

# --- Preguntar primero -------------------------------------------------------

CLIENT_ENV_RE = re.compile(r"--env(?:\s+|=)['\"]?(development|quality|production)\b")
DB_CLIENT_RE = re.compile(r"(?:^|[\s;&|(])(mongosh|mongo|psql)(?=\s|$)")
DB_URI_RE = re.compile(r"(?:mongodb(?:\+srv)?|postgres(?:ql)?)://([^/\s'\"?]+)")
HOST_FLAG_RE = re.compile(r"(?:--host(?:\s+|=)|\s-h\s+)['\"]?([^\s'\";|&]+)")
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "[::1]", "0.0.0.0"}

DEPLOY_RES = [
    re.compile(r"\bdfa\s+deploy\b"),
    re.compile(r"\bdeploy_n8n(?:\.sh)?\b"),
    re.compile(r"\bkubectl\s+(?:apply|replace|rollout|delete)\b"),
    re.compile(r"\bhelm\s+(?:install|upgrade)\b"),
    re.compile(r"\bdocker\s+push\b"),
    re.compile(r"\bdg\s+deploy\b"),
]
GIT_WRITE_RE = re.compile(
    r"\bgit\b(?:\s+(?:-[Cc]\s+\S+|--?[A-Za-z][\w-]*(?:=\S+)?))*\s+(commit|push)\b"
)

# Docker: el binario al principio del segmento (con `sudo` delante o sin él), para no
# confundirlo con un `docker run` citado dentro de un echo o de un texto.
DOCKER_RE = re.compile(r"^(?:sudo\s+(?:-\S+\s+)*)?(docker-compose|docker)\s+(.*)$", re.S)
RM_FLAGS = {"--rm", "--rm=true", "--rm=1"}

# Buscar o leer el nombre de un comando no es ejecutarlo (plan 018). Los tramos que
# empiezan por uno de estos comandos no cuentan para ambientes, despliegues, git ni
# borrados. No entran sed, awk, echo, xargs ni los intérpretes: pueden ejecutar.
# Tampoco alcanza a las credenciales: leer un .env es justo lo prohibido.
READ_ONLY_COMMANDS = {"grep", "egrep", "fgrep", "rg", "ag", "ack", "cat", "less", "more",
                      "head", "tail", "wc", "ls", "stat", "file", "find", "git"}
READ_ONLY_GIT = {"grep", "log", "show", "diff", "blame", "status"}
FIND_ACTIONS = {"-exec", "-execdir", "-ok", "-okdir", "-delete"}
SUBSHELL_RE = re.compile(r"\$\(|`|<\(|>\(")

EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
PATH_TOOLS = {"Read", "Grep", "Glob"} | EDIT_TOOLS

# --- Antigravity (plan 022) ---------------------------------------------------

# Herramientas de Antigravity vistas en una carpeta de prueba (Antigravity IDE 2.10.0):
# nombre -> (herramienta de Claude Code, {argumento de Antigravity: argumento de Claude Code}).
# Solo se miran esos argumentos: el texto que escriben write_file o edit_file no cuenta.
ANTIGRAVITY_TOOLS = {
    "run_command": ("Bash", {"CommandLine": "command"}),
    "read_file": ("Read", {"Path": "file_path"}),
    "write_file": ("Write", {"Path": "file_path"}),
    "edit_file": ("Edit", {"Path": "file_path"}),
}
# Mandan texto a una orden que ya corre (zsh, python3): todo su texto se revisa como Bash.
# En Antigravity IDE 2.10.0 es `manage_task` con {"Action": "send_input", "Input": ...};
# `send_command_input` está en el binario de agy.
ANTIGRAVITY_INPUT_TOOLS = {"manage_task", "send_command_input"}
# En una herramienta desconocida, un argumento de orden se revisa como Bash, uno de patrón
# de archivos (el `Includes` de grep_search, una lista) como el glob de Grep y uno de ruta
# como ruta; sea texto o lista de textos. El texto que se busca (Query, Pattern) no es una
# ruta: no cuenta.
COMMAND_ARG_RE = re.compile(r"command|input", re.IGNORECASE)
GLOB_ARG_RE = re.compile(r"glob|include", re.IGNORECASE)
PATH_ARG_RE = re.compile(r"path|dir|file", re.IGNORECASE)


def _is_env_path(path: str) -> bool:
  name = os.path.basename(path.rstrip("/"))
  return bool(ENV_FILE_RE.match(name)) and name not in ENV_ALLOWED


def _segments(command: str) -> list[str]:
  return [s.strip() for s in re.split(r"&&|\|\||[;|\n]", command) if s.strip()]


def _heredocs(command: str) -> tuple[str, list[str]]:
  """Quita del comando el cuerpo de los heredoc que solo son texto (los escriben cat o tee).

  Devuelve el comando sin esos cuerpos y, aparte, los que expanden variables y salen por
  la salida estándar (`cat <<EOF` sin redirigir), que sí imprimen lo que nombran. Un
  cuerpo sin comillas con `$(...)` o comillas invertidas ejecuta algo: se queda.
  """
  lines = command.split("\n")
  kept: list[str] = []
  printed: list[str] = []
  i = 0
  while i < len(lines):
    line = lines[i]
    kept.append(line)
    i += 1
    for m in HEREDOC_RE.finditer(line):
      strip_tabs, expands = m.group(1) == "-", m.group(5) is not None
      delimiter = next(g for g in m.group(2, 3, 4, 5) if g)
      body: list[str] = []
      closing: str | None = None
      while i < len(lines):
        candidate = lines[i].lstrip("\t") if strip_tabs else lines[i]
        i += 1
        if candidate == delimiter:
          closing = lines[i - 1]
          break
        body.append(lines[i - 1])
      before = re.split(r"&&|\|\||[;|]", line[:m.start()])[-1]
      after = re.split(r"&&|\|\||[;|]", line[m.end():])[0]
      words = before.split()
      consumer = os.path.basename(words[0]) if words else ""
      text = "\n".join(body)
      if consumer in HEREDOC_TEXT_CONSUMERS and not (expands and SUBSHELL_RE.search(text)):
        if expands and not FILE_REDIRECT_RE.search(before + after):
          printed.append(text)
      else:
        if consumer in SHELLS and expands:
          body = [b.replace("\\$", "$") for b in body]
        kept.extend(body)
      if closing is not None:
        kept.append(closing)
  return "\n".join(kept), printed


def _expanded_text(command: str) -> str:
  """Lo que el shell expande: sin comillas simples, sin `\$` y sin comentarios."""
  out: list[str] = []
  quote: str | None = None
  i, n = 0, len(command)
  while i < n:
    c = command[i]
    if quote == "'":
      if c == "'":
        quote = None
      elif c == "\n":
        out.append(c)
      i += 1
      continue
    if c == "\\":
      i += 2
      continue
    if quote == '"':
      if c == '"':
        quote = None
      out.append(c)
    elif c == "'":
      quote = "'"
    elif c == '"':
      quote = '"'
      out.append(c)
    elif c == "#" and (i == 0 or command[i - 1] in " \t\n;&|("):
      end = command.find("\n", i)
      i = n if end == -1 else end
      continue
    else:
      out.append(c)
    i += 1
  return "".join(out)


def _git_subcommand(words: list[str]) -> str | None:
  """El subcomando de git, o None si una opción podría ejecutar algo (`-c`)."""
  skip = False
  for word in words[1:]:
    if skip:
      skip = False
    elif word == "-c" or word.startswith("--config-env"):
      return None
    elif word in ("-C", "--git-dir", "--work-tree", "--namespace"):
      skip = True
    elif not word.startswith("-"):
      return word
  return None


def _only_reads(segment: str) -> bool:
  """El tramo solo lee o busca: nombrar un comando ahí no es ejecutarlo."""
  if SUBSHELL_RE.search(segment):
    return False
  words = segment.split()
  first = os.path.basename(words[0]) if words else ""
  if first not in READ_ONLY_COMMANDS:
    return False
  if first == "find":
    return not FIND_ACTIONS & set(words)
  if first == "rg":
    return not any(w == "--pre" or w.startswith("--pre=") for w in words)
  if first == "git":
    return _git_subcommand(words) in READ_ONLY_GIT
  return True


def _executed(command: str) -> list[str]:
  return [s for s in _segments(command) if not _only_reads(s)]


def _search(rx: re.Pattern[str], segments: list[str]) -> re.Match[str] | None:
  for segment in segments:
    m = rx.search(segment)
    if m:
      return m
  return None


def _env_read_in_command(command: str) -> str | None:
  for segment in _segments(command):
    hits = [m.group(1) for m in ENV_IN_COMMAND_RE.finditer(segment)]
    hits = [h for h in hits if h not in ENV_ALLOWED]
    if not hits:
      continue
    words = segment.split()
    first = words[0] if words else ""
    if first in ENV_SAFE_COMMANDS:
      continue
    if first == "git" and len(words) > 1 and words[1] in ENV_SAFE_GIT:
      continue
    return hits[0]
  return None


def _security_call(segment: str) -> str | None:
  """El uso del programa `security` que el punto 10 bloquea, o None.

  Al principio de un comando solo pasan `list-keychains` (sin `-s`) y `show-keychain-info`.
  En otro sitio (`bash -c '…'`, `subprocess.run(['security', …])`) se bloquea si lo sigue
  un subcomando de verdad: `git commit -m "fix security issue"` no lo usa.
  """
  for m in SECURITY_RE.finditer(segment):
    tokens = re.findall(r"[^\s'\",\[\]()`]+", segment[m.end():])
    interactive, i = False, 0
    while i < len(tokens) and tokens[i].startswith("-"):
      interactive = interactive or bool(SECURITY_INTERACTIVE_RE.fullmatch(tokens[i]))
      i += 1
    sub = tokens[i] if i < len(tokens) else None
    allowed = sub in SECURITY_ALLOWED and not (sub == "list-keychains" and "-s" in tokens[i + 1:])
    if interactive:
      return "security -i"
    if COMMAND_START_RE.search(segment[:m.start()]):
      if not allowed:
        return f"security {sub}" if sub else "security"
    elif sub in SECURITY_SUBCOMMANDS and not allowed:
      return f"security {sub}"
  return None


def _keychain_named(command: str) -> str | None:
  """La palabra que nombra la carpeta `Keychains` o un archivo de llavero (punto 10).

  Cuenta en todos los tramos, también en los que solo leen: leer es justo lo prohibido.
  No cuenta en `security list-keychains|show-keychain-info`, que reciben el llavero.
  """
  for segment in _segments(command):
    m = KEYCHAIN_RE.search(segment)
    if not m:
      continue
    if SECURITY_RE.match(segment) and not SUBSHELL_RE.search(segment) and _security_call(segment) is None:
      continue
    return next((w for w in segment.split() if KEYCHAIN_RE.search(w)), m.group(0))
  return None


def _dfa_secret(segments: list[str]) -> str | None:
  """`dfa secret` con cualquier subcomando salvo `log` (punto 11)."""
  for segment in segments:
    for m in DFA_SECRET_RE.finditer(segment):
      if m.group(1) not in DFA_SECRET_ALLOWED:
        return f"dfa secret {m.group(1)}" if m.group(1) else "dfa secret"
  return None


def _remote_db(command: str) -> str | None:
  # El cliente y la variable se buscan en lo que el shell expande: `echo 'mongosh "$URI"'`
  # solo nombra el comando. La URI y el host, en el comando tal cual (van entre comillas).
  expanded = _expanded_text(command)
  if not DB_CLIENT_RE.search(expanded):
    return None
  for host_part in DB_URI_RE.findall(command):
    host = host_part.split("@")[-1].split(",")[0]
    host = host.rsplit(":", 1)[0] if host.count(":") == 1 else host
    if host not in LOCAL_HOSTS:
      return f"servidor '{host}'"
  for host in HOST_FLAG_RE.findall(command):
    if host.split(":")[0] not in LOCAL_HOSTS:
      return f"servidor '{host}'"
  if re.search(r"(?:mongosh|mongo|psql)\s+[^|;&\n]*\$", expanded):
    return "una URI tomada de una variable"
  return None


def _docker_asks(command: str) -> list[str]:
  """Contenedores que dejan volúmenes huérfanos y borrados de volúmenes."""
  out: list[str] = []
  for segment in _segments(command):
    m = DOCKER_RE.match(segment)
    if not m:
      continue
    binary, rest = m.groups()
    words = rest.split()
    if binary == "docker-compose":
      words = ["compose", *words]
    sub = [w for w in words if not w.startswith("-")]
    if sub[:1] == ["run"] or sub[:2] == ["container", "run"]:
      if not RM_FLAGS & set(words):
        out.append("Preguntar primero: 'docker run' sin --rm deja volúmenes anónimos huérfanos cuando se borra el contenedor. Los temporales, con --rm.")
    elif sub[:2] in (["volume", "rm"], ["volume", "remove"], ["volume", "prune"]):
      out.append(f"Preguntar primero: 'docker volume {sub[1]}' borra volúmenes, también los de la herramienta local cuando está apagada.")
    elif sub[:2] == ["system", "prune"] and "--volumes" in words:
      out.append("Preguntar primero: 'docker system prune --volumes' borra volúmenes, también los de la herramienta local cuando está apagada.")
    elif sub[:1] == ["compose"] and "down" in sub and ({"-v", "--volumes"} & set(words)):
      out.append("Preguntar primero: 'docker compose down -v' borra los volúmenes del proyecto de compose.")
  return out


def _git(cwd: str, *args: str) -> str | None:
  try:
    out = subprocess.run(
        ["git", "-C", cwd, *args], capture_output=True, text=True, timeout=3
    )
  except (OSError, subprocess.SubprocessError):
    return None
  return out.stdout.strip() if out.returncode == 0 else None


def evaluate(event: dict) -> tuple[str, str] | None:
  """Devuelve (decisión, razón) o None si no hay nada que objetar."""
  tool = event.get("tool_name", "")
  tool_input = event.get("tool_input") or {}
  cwd = event.get("cwd") or os.getcwd()
  deny: list[str] = []
  ask: list[str] = []

  if tool in PATH_TOOLS:
    for key in ("file_path", "path", "notebook_path"):
      value = tool_input.get(key)
      if isinstance(value, str) and _is_env_path(value):
        deny.append(f"Nunca leas credenciales: '{value}' es un archivo de entorno. De .env.example lee solo los nombres.")
    pattern = tool_input.get("glob") or tool_input.get("pattern")
    if tool in {"Grep", "Glob"} and isinstance(pattern, str) and re.search(r"(^|/)\.env(\b|\*)", pattern) and ".env.example" not in pattern:
      deny.append("Nunca leas credenciales: el patrón incluye archivos .env.")
    # Punto 10. El `pattern` de Grep es el texto que se busca, no una ruta: no cuenta.
    paths = [tool_input.get(k) for k in ("file_path", "path", "notebook_path")]
    paths.append(tool_input.get("glob") if tool == "Grep" else tool_input.get("pattern") if tool == "Glob" else None)
    hit = next((p for p in paths if isinstance(p, str) and KEYCHAIN_RE.search(p)), None)
    if hit:
      deny.append(f"Nunca leas el llavero: '{hit}' está en Keychains o es un archivo de llavero. Para saber si el llavero está, dfa doctor.")

  if tool == "Bash":
    command, printed_heredocs = _heredocs(str(tool_input.get("command", "")))
    env_hit = _env_read_in_command(command)
    if env_hit:
      deny.append(f"Nunca leas credenciales: el comando abre '{env_hit}'. Usa los comandos de dfa, que usan la credencial sin mostrarla.")
    if (PRINTENV_RE.search(command) or ENV_ALONE_RE.search(command)
        or ECHO_SECRET_RE.search(_expanded_text(command))
        or HERESTRING_SECRET_RE.search(_expanded_text(command))
        or any(SECRET_EXPANSION_RE.search(body) for body in printed_heredocs)):
      deny.append("Nunca imprimas un secreto: el comando muestra variables de entorno.")
    executed = _executed(command)
    security = next((s for s in map(_security_call, executed) if s), None)
    if security:
      deny.append(f"Nunca leas el llavero: '{security}'. Usa los comandos de dfa, que leen el secreto sin mostrarlo; para saber si el llavero está, dfa doctor.")
    m = _search(DFA_KEYCHAIN_API_RE, executed)
    if m:
      deny.append(f"Nunca leas el llavero: '{m.group(0)}' lo lee por dentro con security. Usa los comandos de dfa, que leen el secreto sin mostrarlo.")
    keychain = _keychain_named(command)
    if keychain:
      deny.append(f"Nunca leas el llavero: el comando nombra '{keychain}'. Para saber si el llavero está, dfa doctor.")
    secret = _dfa_secret(executed)
    if secret:
      deny.append(f"Nunca guardes ni cambies un secreto: '{secret}' lo ejecuta la persona en su terminal. Solo 'dfa secret log' está permitido.")
    for rx in DROP_RES:
      m = _search(rx, executed)
      if m:
        deny.append(f"Nunca borres una colección o tabla existente ('{m.group(0)}'). Crea una nueva y migra.")
        break
    m = _search(CLIENT_ENV_RE, executed)
    if m:
      ask.append(f"Preguntar primero: el comando actúa sobre el ambiente del cliente '{m.group(1)}'.")
    remote = _remote_db(command)
    if remote:
      ask.append(f"Preguntar primero: cliente de base de datos contra {remote}, que no es local.")
    for rx in DEPLOY_RES:
      m = _search(rx, executed)
      if m:
        ask.append(f"Preguntar primero: '{m.group(0)}' es un despliegue.")
        break
    ask.extend(_docker_asks(command))
    m = _search(GIT_WRITE_RE, executed)
    if m:
      ask.append(f"Preguntar primero: 'git {m.group(1)}' lo decide el usuario.")

  if tool in EDIT_TOOLS and not deny:
    branch = _git(cwd, "rev-parse", "--abbrev-ref", "HEAD")
    has_local = _git(cwd, "rev-parse", "--verify", "--quiet", "refs/heads/local")
    if branch and has_local and branch != "local":
      ask.append(f"Siempre en la rama local: la rama activa es '{branch}'.")

  if deny:
    return "deny", " ".join(deny)
  if ask:
    return "ask", " ".join(ask)
  return None


def _antigravity_to_claude(event: dict) -> list[dict]:
  """Las llamadas de Claude Code equivalentes a una de Antigravity, para `evaluate`."""
  call = event.get("toolCall")
  args = call.get("args") if isinstance(call, dict) else None
  if not isinstance(args, dict):
    return []
  name = call.get("name")
  cwd = event.get("cwd") or next(iter(event.get("workspacePaths") or []), None)

  def claude(tool: str, tool_input: dict) -> dict:
    return {"tool_name": tool, "tool_input": tool_input, "cwd": cwd}

  if name in ANTIGRAVITY_TOOLS:
    tool, mapping = ANTIGRAVITY_TOOLS[name]
    tool_input = {dst: args[src] for src, dst in mapping.items() if isinstance(args.get(src), str)}
    return [claude(tool, tool_input)] if tool_input else []
  texts = [(key, item) for key, value in args.items()
           for item in (value if isinstance(value, list) else [value]) if isinstance(item, str)]
  if name in ANTIGRAVITY_INPUT_TOOLS:
    return [claude("Bash", {"command": value}) for _, value in texts]
  out: list[dict] = []
  for key, value in texts:
    if COMMAND_ARG_RE.search(key):
      out.append(claude("Bash", {"command": value}))
    elif GLOB_ARG_RE.search(key):
      out.append(claude("Grep", {"glob": value}))
    elif PATH_ARG_RE.search(key):
      out.append(claude("Read", {"file_path": value}))
  return out


def evaluate_antigravity(event: dict) -> dict | None:
  """La respuesta para Antigravity, o None si no hay nada que objetar.

  "Preguntar primero" es `force_ask`: con `ask`, Antigravity no pregunta si su
  preset de permisos ya lo permite.
  """
  deny: list[str] = []
  ask: list[str] = []
  for claude_event in _antigravity_to_claude(event):
    result = evaluate(claude_event)
    if result:
      (deny if result[0] == "deny" else ask).append(result[1])
  if deny:
    return {"decision": "deny", "reason": " ".join(deny)}
  if ask:
    return {"decision": "force_ask", "reason": " ".join(ask)}
  return None


def main(argv: list[str] | None = None) -> int:
  argv = sys.argv[1:] if argv is None else argv
  if "--antigravity" in argv:
    # En Antigravity, `{}` deniega y un código distinto de 0 bloquea la llamada. Sin
    # objeción, o ante cualquier error del guardián, nada en stdout y código 0: deja
    # pasar, como Claude Code.
    try:
      event = json.load(sys.stdin)
      result = evaluate_antigravity(event) if isinstance(event, dict) else None
    except Exception:  # noqa: BLE001 - el guardián es una segunda capa; no debe bloquear al agente
      result = None
    if result:
      sys.stdout.write(json.dumps(result, ensure_ascii=False))
    return 0
  try:
    event = json.load(sys.stdin)
  except (json.JSONDecodeError, ValueError) as exc:
    print(f"universal-ide-agents-guard: evento no válido ({exc})", file=sys.stderr)
    return 0
  result = evaluate(event)
  if result:
    decision, reason = result
    json.dump(
        {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": decision,
                "permissionDecisionReason": reason,
            }
        },
        sys.stdout,
        ensure_ascii=False,
    )
  return 0


if __name__ == "__main__":
  sys.exit(main())

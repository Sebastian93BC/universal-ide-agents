---
titulo: Contrato con template-data-flow-automation
estado: vigente
revisado: 2026-12-09
para: ambos
etiquetas: [contrato, guardian]
---

# Contrato con `template-data-flow-automation`

Este documento dice qué da `universal-ide-agents` a los proyectos que genera la plantilla y qué espera de ella y de su CLI `dfa`. Es la parte que la plantilla puede dar por fija; lo que todavía es provisional está marcado.

## 1. Las tres capas y de quién es cada archivo

El `AGENTS.md` del proyecto tiene la capa de la plantilla y la del cliente; la plantilla ya menciona en su capa que existe esta capa genérica. **Este repositorio no escribe en `AGENTS.md`, `CLAUDE.md` ni `GEMINI.md`.** Su capa vive en archivos propios bajo `.agents/`, `.claude/` y `.github/`, que los IDE cargan solos.

| Archivo o carpeta del proyecto | Dueño |
| :--- | :--- |
| `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `.claude/settings.json` | La plantilla (y el cliente en su sección de `AGENTS.md`). |
| Lo listado en `.agents/universal-ide-agents.json` | Este repositorio, a través del despliegue. |
| Cualquier otro archivo bajo `.agents/`, `.claude/`, `.github/` | El proyecto. El despliegue no lo toca. Si choca con uno suyo, se detiene. |

## 2. Inclusión

La URL del submódulo es HTTPS. El repositorio es público y el clon anónimo funciona (comprobado el 2026-11-25), así que no hace falta llave:

```bash
git submodule add https://github.com/Sebastian93BC/universal-ide-agents.git .modules/universal-ide-agents
```

Para actualizar: `git submodule update --remote .modules/universal-ide-agents` y volver a desplegar.

### 2.1 Quien prefiere SSH

La URL en `.gitmodules` se queda en HTTPS, para que el proyecto no dependa de la forma de autenticarse de cada máquina. Cada máquina que clone o actualice el submódulo puede pedir a git que use SSH para GitHub:

```bash
git config --global url."git@github.com:".insteadOf "https://github.com/"
```

Esto reescribe todas las URL de GitHub por SSH en esa máquina. Si prefieres limitarlo a una organización, usa el patrón completo:

```bash
git config --global url."git@github.com:Sebastian93BC/".insteadOf "https://github.com/Sebastian93BC/"
```

### 2.2 Repositorios privados: deploy keys de solo lectura

Si el submódulo o el proyecto que lo contiene es privado, no uses la llave personal del usuario. Usa una **deploy key**, que GitHub asocia a un solo repositorio:

1. Genera una llave dedicada para ese repositorio, sin frase de paso si la va a usar un proceso automático: `ssh-keygen -t ed25519 -f ~/.ssh/id_ed25519_deploy_<repo> -C "deploy <repo>"`.
2. En el repositorio, **Settings → Deploy keys → Add deploy key**, pega la parte `.pub`. Deja **sin marcar** *Allow write access*: la llave solo lee.
3. Como una llave no sirve para varios repositorios, asigna un alias en `~/.ssh/config` para que git use esa llave y no la predeterminada:

```text
Host github.com-<repo>
    HostName github.com
    User git
    IdentityFile ~/.ssh/id_ed25519_deploy_<repo>
    IdentitiesOnly yes
```

4. Reescribe la URL solo para ese repositorio:

```bash
git config --global url."git@github.com-<repo>:Sebastian93BC/<repo>.git".insteadOf "https://github.com/Sebastian93BC/<repo>.git"
```

Con esto, la URL del submódulo sigue en HTTPS y git la traduce a SSH con la llave de solo lectura. Así un proceso automático nunca tiene la llave personal del usuario.

## 3. Despliegue

```bash
.modules/universal-ide-agents/scripts/deploy-to-project.sh --profile dfa-project .
```

- **Perfil.** Los proyectos de la plantilla usan `dfa-project`, que despliega solo lo que el proyecto usa:
  - tres agentes de solo lectura que el chat recomienda en su momento y lanza solo si la persona dice que sí: `code-reviewer` antes del paso a la herramienta o del despliegue, `data-modeling-architect` cuando la tarea toca varias colecciones u operaciones, y `docs-steward` antes de publicar una versión;
  - las skills `task-plan`, `session-handoff`, `evidence-verification`, `universal-ide-agents-usage` y `mongodb-schema-design`;
  - las reglas `three-level-limits` y `mongodb-bson-and-merge-invariants`;
  - el guardián, y ningún servidor MCP.

  Los perfiles `data-eng-*` son para otros proyectos. Para módulos con Dagster aún no hay un perfil de la plantilla: se decide cuando haya un proyecto así.
- **Qué escribe.** Solo bajo `.agents/`, `.claude/` y `.github/`: agentes, skills, reglas, el guardián (`.claude/hooks/universal-ide-agents-guard.py` y `.agents/hooks/universal-ide-agents-guard.py`), `.agents/hooks.json`, que lo conecta en Antigravity (sección 5.1), los ejemplos MCP filtrados por perfil y el manifiesto. No crea `plans/` ni toca la raíz.
- **Idempotente.** Con la misma fuente y los mismos perfiles, volver a desplegar no cambia ningún byte, tampoco la fecha del manifiesto.
- **Limpieza.** Borra lo que desplegó antes y ya no toca, por ejemplo al cambiar de perfil. Conserva y avisa si alguien lo editó.
- **Conflictos.** Si un archivo destino existe y no es suyo, o lo editó alguien, no escribe nada y sale con código 2. `--force` sobrescribe.
- **Códigos de salida.** `0` bien; `1` error de uso o de perfil; `2` conflicto; `3` cambió un archivo raíz durante el despliegue, lo que no debe ocurrir nunca.
- `--dry-run` muestra el plan sin escribir.

### El manifiesto `.agents/universal-ide-agents.json`

```json
{
  "schemaVersion": "1.0.0",
  "source": "universal-ide-agents",
  "sourceUrl": "https://github.com/Sebastian93BC/universal-ide-agents",
  "version": "3.0.0",
  "profiles": ["dfa-project"],
  "resolvedProfiles": ["dfa-project"],
  "targets": ["antigravity", "claude", "vscode"],
  "deployedAt": "2026-11-25",
  "rootFiles": {"AGENTS.md": "sha256:…", "CLAUDE.md": "sha256:…", "GEMINI.md": "sha256:…"},
  "files": {".claude/rules/three-level-limits.md": "sha256:…"}
}
```

`rootFiles` guarda la huella de los tres archivos raíz en el momento del despliegue, para que el verificador compruebe que no cambiaron. `files` es lo que es de este repositorio.

## 4. Verificación (para `dfa doctor`)

```bash
python3 .modules/universal-ide-agents/scripts/check.py --project .
```

Comprueba que el manifiesto existe y está completo, que cada archivo desplegado está y no se editó (si se editó, avisa), que `CLAUDE.md` y `GEMINI.md` son punteros de una línea, el tope de líneas de `AGENTS.md`, que cada skill tiene su `name` igual a su carpeta y que no hay copias de conflicto (`SKILL 2.md`). Sale con 1 si algo falla.

Los cambios en `AGENTS.md`, `CLAUDE.md` o `GEMINI.md` desde el último despliegue **no son un fallo**: la plantilla los actualiza con `copier update` y el cliente edita su capa. El verificador lo muestra como aviso informativo. Solo el propio despliegue debe no tocar esos archivos, y eso lo garantiza con su código de salida 3, no el verificador.

## 5. El guardián de límites

La regla `three-level-limits` tiene once límites y cada uno se comprueba en el guardián, `universal-ide-agents-guard.py`. En Claude Code, el despliegue deja el script en `.claude/hooks/`, pero conectarlo es cosa de `.claude/settings.json`, que es de la plantilla:

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Bash|Read|Grep|Glob|Edit|Write|MultiEdit|NotebookEdit",
        "hooks": [
          {"type": "command", "command": "[ ! -f \"$CLAUDE_PROJECT_DIR/.claude/hooks/universal-ide-agents-guard.py\" ] || python3 \"$CLAUDE_PROJECT_DIR\"/.claude/hooks/universal-ide-agents-guard.py"}
        ]
      }
    ]
  }
}
```

El comando comprueba primero que el script existe. En un proyecto recién generado, antes de desplegar la capa, el script no existe: sin esa comprobación, `python3` falla en cada llamada a una herramienta y el agente queda bloqueado. Con el archivo ausente, el comando no hace nada y sale con código 0. Con el archivo presente, la parte `||` ejecuta el guardián.

El guardián es una segunda capa, no una frontera: la frontera es que el agente no tenga el secreto (modelo "usar sin leer", decisión T30 de la plantilla).

### 5.1 En Antigravity

Comprobado el 2026-12-08 en Antigravity IDE 2.10.0, en una carpeta de prueba.

- **Quién lo conecta:** el despliegue escribe `.agents/hooks.json`, que es de la capa, como el resto de `.agents/`. La plantilla no tiene que hacer nada.
- **Si el proyecto ya tiene su propio `.agents/hooks.json`:** el despliegue lo trata como conflicto y no escribe nada (código 2).
- **El script** va en `.agents/hooks/universal-ide-agents-guard.py`.
- **La orden** sale con código 0 si falta el script o falta `python3`. Antigravity la lanza desde `.agents/`.
- **Las herramientas de Antigravity se revisan como las de Claude Code:**
  - `run_command` como Bash;
  - `read_file`, `write_file` y `edit_file` como Read, Write y Edit, mirando solo su `Path`;
  - el texto que se escribe en una orden ya abierta (`manage_task` con `send_input`, y `send_command_input`) como Bash;
  - en una herramienta desconocida, los argumentos de orden (`Command`, `Input`), de patrón de archivos (`Glob`, `Include`, como el `Includes` de `grep_search`) y de ruta (`Path`, `Dir`, `File`), sean texto o lista de textos.
- **Respuestas:**
  - para bloquear, `deny`;
  - para preguntar, `force_ask`: con `ask`, el preset `Auto` no pregunta;
  - sin objeción, nada y código 0.
- **Dos diferencias con Claude Code, comprobadas:** en Antigravity, `{}` deniega y un código distinto de 0 bloquea la llamada. Por eso el guardián se traga sus propios errores y sale con 0: si falla, deja pasar, como en Claude Code.

### 5.2 Modelo de cada agente

**Claude Code:** `model` y `effort` van en el frontmatter de cada agente de `.claude/agents/`.

**Antigravity:** su frontmatter solo admite niveles (`flash`, `pro`…), así que el despliegue conecta en `.agents/hooks.json` un segundo hook, `universal-ide-agents-models.py`, que añade el parámetro `Model` a `invoke_subagent` según el agente. La tabla está en `core/hooks/universal-ide-agents-models.py`. Un `Model` que venga en la llamada se respeta. Si el plan no ofrece el modelo, la invocación falla con la lista de válidos y se repite pasando `Model`. Los agentes no deben llevar `model:`, porque anularía el parámetro. Comprobado el 2026-12-21 con la CLI `agy` 1.6.1 y en Antigravity.

**Búsqueda en Antigravity:** los agentes con `search` reciben `grep_search` y `run_command`, porque Antigravity no siempre entrega `grep_search`. Por eso, en Antigravity, los agentes de revisión no son de solo lectura por su lista de herramientas: los límites los ponen el guardián y los permisos de comandos del IDE.

## 6. Cierre de tarea: en la sesión

El cierre de una tarea lo hace el agente de la sesión, no `dfa` (decisión T62 de la plantilla).

- **`dfa task close`** comprueba que la tarea puede cerrarse, marca el plan como cerrado, cierra la línea de la tarea en `tasks/registry.md` y mueve la carpeta a `tasks/closed/` (decisión T72). No invoca a `knowledge-harvester` ni a ningún agente, no redacta conocimiento y no hace commits.
- **El agente de la sesión** escribe, según el `AGENTS.md` del proyecto, el conocimiento de la tarea, el del proyecto (`docs/project/knowledge.md`, decisiones T37 y T72) y, en la línea de la tarea en `tasks/registry.md`, «Qué cambió» y los commits (T72).
- **El perfil `dfa-project` no despliega `knowledge-harvester`**, y no hay que añadirlo.

Fuera de la plantilla, el modo cierre-tarea de `knowledge-harvester` sigue disponible para quien lo invoque: su mensaje, su procedimiento y su bloque de respuesta están en `core/agents/core/knowledge-harvester.agent.md`, sección 1. La cosecha periódica de este repositorio (`scripts/harvest.py`) no depende de ese bloque: recorre las carpetas configuradas, `docs/project/knowledge.md` incluido.

## 7. Nota de traspaso

La skill `session-handoff` deja al final de la sesión, en el archivo de estado de la tarea, dónde quedó el trabajo y qué se decidió. Para no suponer nombres, usa el archivo que designe la capa de la plantilla en `AGENTS.md`; si no hay ninguno designado, pregunta. **Pendiente en la plantilla:** escribir en su capa cuál es ese archivo (hoy sería el `plan.md` de la tarea).

## 8. Lo que la plantilla tiene que hacer

1. Incluir el submódulo por HTTPS en `.modules/universal-ide-agents` (sección 2).
2. Conectar el guardián en su `.claude/settings.json` (sección 5).
   - Si el equipo o un proceso automático clona por SSH, aplicar la sección 2.1 o 2.2 en esa máquina.
3. Descartado (T62): `dfa task close` no invoca a ningún agente; el cierre lo escribe la sesión (sección 6).
4. En `dfa doctor`, llamar a `check.py --project` (sección 4).
5. Designar en su capa de `AGENTS.md` el archivo de estado de la tarea para la nota de traspaso (sección 7).
6. Su capa de `AGENTS.md` repite hoy los límites. Que digan lo mismo que la regla `three-level-limits`; si una cambia, cambiar la otra.
7. La optimización de consultas es de su estándar `docs/standards/mongodb-query-optimization.md`; por eso `dfa-project` no despliega la skill `mongodb-query-optimizer`.
8. Al desplegar, usar `--profile dfa-project` (sección 3). Nunca `data-eng-full`.
9. Su `AGENTS.md` nombra los momentos de control (el plan, la revisión antes de desplegar, la documentación antes de una versión y el modelo de datos cuando la tarea toca varias colecciones), sin nombrar agentes. Cada agente de `dfa-project` dice en su descripción a qué momento corresponde.

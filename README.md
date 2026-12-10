# universal-ide-agents

![Logo de universal-ide-agents](docs/img/logo.svg)

**Agentes, skills y reglas de ingeniería de datos que se escriben una vez y se instalan en Claude Code, Antigravity y GitHub Copilot a la vez.**

[![make check](https://github.com/Sebastian93BC/universal-ide-agents/actions/workflows/check.yml/badge.svg)](https://github.com/Sebastian93BC/universal-ide-agents/actions/workflows/check.yml)
[![Versión 3.1.0](https://img.shields.io/badge/versión-3.1.0-4F46E5)](CHANGELOG.md)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Claude Code, Antigravity y GitHub Copilot](https://img.shields.io/badge/IDE-Claude_Code_·_Antigravity_·_Copilot-0EA5A4)](docs/multi-ide-consumption.md)
[![Licencia MIT](https://img.shields.io/badge/licencia-MIT-blue)](LICENSE)

**[Empezar](#empezar)** · [Ver un ejemplo](#un-proyecto-de-principio-a-fin) · [El catálogo](docs/asset-catalog.md)

## Contenido

- [Sobre el proyecto](#sobre-el-proyecto)
  - [Qué trae](#qué-trae)
  - [Hecho con](#hecho-con)
- [Empezar](#empezar)
  - [Requisitos](#requisitos)
  - [Instalación](#instalación)
- [Uso](#uso)
  - [Un proyecto de principio a fin](#un-proyecto-de-principio-a-fin)
  - [Si algo falla](#si-algo-falla)
  - [Quitar la capa](#quitar-la-capa)
  - [Cosechar conocimiento de tus carpetas](#cosechar-conocimiento-de-tus-carpetas)
- [Estructura del repositorio](#estructura-del-repositorio)
- [Hoja de ruta](#hoja-de-ruta)
- [Contribuir](#contribuir)
- [Licencia](#licencia)
- [Contacto](#contacto)
- [Más documentación](#más-documentación)

## Sobre el proyecto

![Un núcleo común, core/, se compila a las carpetas que lee cada IDE](docs/img/architecture-overview.svg)

Cada IDE con agentes de IA busca sus instrucciones en un sitio y con un formato propios: Claude Code en `.claude/`, Antigravity en `.agents/`, GitHub Copilot en `.github/`. Mantener a mano tres copias de cada agente, skill y regla en cada proyecto acaba en copias que ya no dicen lo mismo. Este repositorio lo resuelve así:

- **Una sola fuente.** Todo se escribe una vez en `core/` y se compila al nombre, la carpeta y el formato que espera cada IDE.
- **Perfiles.** Cada proyecto recibe solo lo que usa: el núcleo, más MongoDB y modelado, más la herramienta con la que orquesta.
- **La instalación no toca lo del proyecto.** Escribe solo en `.agents/`, `.claude/` y `.github/`, nunca en `AGENTS.md`, `CLAUDE.md` ni `GEMINI.md`. Si encuentra un archivo que no es suyo, se detiene sin escribir nada.
- **Los agentes trabajan con límites.** Una regla dice qué hacer siempre, qué preguntar antes y qué nunca, y un guardián lo hace cumplir en Claude Code y en Antigravity.
- **Lo aprendido vuelve a la fuente.** El harvester recorre tus proyectos y encuentra lo que vale la pena generalizar en `core/`.

Es la capa de agentes de los proyectos que genera `template-data-flow-automation`, y sirve igual en cualquier otro proyecto.

### Qué trae

- **10 agentes:** un implementador, revisores de código y de pipelines, un auditor de seguridad de datos, un especialista en TDD, uno de documentación, uno de triaje de incidentes, uno de modelado de datos, un ingeniero de datos y un curador de conocimiento.
- **42 skills:** instrucciones que el agente carga solo cuando el tema aparece. MongoDB, modelado de datos, n8n, Dagster, DuckDB y Parquet, dbt, Spark, Kafka, Docker, la nota de traspaso entre sesiones y las pautas para el plan de una tarea.
- **7 reglas:** se aplican siempre o según el tipo de archivo. Entre ellas, los límites del agente: trabajar en la rama `local`; preguntar antes de escribir en una base del cliente, desplegar o hacer commit; nunca leer credenciales ni el llavero, ni borrar una colección.
- **El guardián:** un hook que bloquea o pide confirmación según esos límites, para Claude Code y Antigravity.
- **Plantillas de servidores MCP** para MongoDB, DuckDB, Dagster, dbt, PostgreSQL, Docker y Context7: de solo lectura donde hay datos, y sin credenciales escritas.

Qué hace cada uno está en [docs/asset-catalog.md](docs/asset-catalog.md).

### Hecho con

- [Python](https://www.python.org/), solo con la biblioteca estándar: compilar, desplegar, verificar, el guardián y el harvester.
- [Submódulos de git](https://git-scm.com/book/es/v2/Herramientas-de-Git-Subm%C3%B3dulos), para llevar la capa a cada proyecto y actualizarla.
- [Claude Code](https://docs.claude.com/en/docs/claude-code/overview), [Antigravity](https://antigravity.google/) y [GitHub Copilot](https://docs.github.com/es/copilot) en VS Code, los tres IDE a los que se compila.
- [GitHub Actions](https://docs.github.com/es/actions), que corre `make check` en cada push y pull request.

## Empezar

### Requisitos

- **git**, para el submódulo.
- **python3**, 3.9 o posterior. Solo biblioteca estándar: no se instala ningún paquete.
- **Un IDE de los tres:** Claude Code, Antigravity o VS Code con GitHub Copilot. El guardián actúa en Claude Code y en Antigravity.
- **make**, opcional, solo para desarrollar este repositorio.

### Instalación

Desde la raíz de tu proyecto:

1. Añade la capa como submódulo. Funciona por HTTPS, sin llave SSH.

   ```bash
   git submodule add https://github.com/Sebastian93BC/universal-ide-agents.git .modules/universal-ide-agents
   ```

   Si no quieres un submódulo, clónalo en cualquier carpeta y usa esa ruta en los pasos siguientes.

2. Elige el perfil. Parte del base y añade la herramienta con la que orquestas; si usas varias, sepáralas con comas.

   | Perfil | Para qué proyecto |
   | :--- | :--- |
   | `dfa-project` | Los de `template-data-flow-automation`: solo lo que usan. |
   | `core` | Cualquiera: el plan de la tarea, la revisión, la nota de traspaso y los límites. |
   | `data-eng-base` | Datos sin herramienta de orquestación todavía: `core` más MongoDB y modelado. |
   | `data-eng-n8n` | Con n8n. Hoy igual que el base: lo de n8n lo aporta el proyecto. |
   | `data-eng-dagster-duckdb` | El base más Dagster, DuckDB y Parquet. |
   | `data-eng-lakehouse` | El de Dagster más dbt, Spark, Kafka y Airflow. |
   | `data-eng-full` | Todo. Útil para explorar, no para un proyecto real. |

3. Mira lo que haría, sin escribir nada.

   ```bash
   .modules/universal-ide-agents/scripts/deploy-to-project.sh --dry-run --profile data-eng-n8n .
   ```

4. Instálalo.

   ```bash
   .modules/universal-ide-agents/scripts/deploy-to-project.sh --profile data-eng-n8n .
   ```

   Escribe bajo `.agents/` (Antigravity), `.claude/` (Claude Code) y `.github/` (Copilot), y deja la lista de lo instalado en `.agents/universal-ide-agents.json`. Con `--target claude` (o `antigravity`, `vscode`) instala solo para un IDE.

5. Comprueba que quedó bien.

   ```bash
   python3 .modules/universal-ide-agents/scripts/check.py --project .
   ```

   Verifica la lista, que cada archivo instalado sigue igual y que `AGENTS.md`, `CLAUDE.md` y `GEMINI.md` no cambiaron.

6. Activa el guardián en Claude Code. En Antigravity ya está activo: lo conecta `.agents/hooks.json`, que escribió el paso 4. En Claude Code, el script `.claude/hooks/universal-ide-agents-guard.py` ya está instalado; añade a `.claude/settings.json` el bloque `hooks` de [docs/template-dfa-contract.md](docs/template-dfa-contract.md), sección 5.

7. Opcional: los servidores MCP. Copia el ejemplo instalado (`.claude/mcp.example.json` o `.agents/mcp_config.example.json`) a la ruta de tu IDE y define las variables de entorno que pide; la guía de uso dice cuál es cada ruta.

El paso a paso con más detalle, incluidos cambiar de perfil e instalar varios, está en [docs/usage-guide.md](docs/usage-guide.md).

## Uso

### Un proyecto de principio a fin

En un proyecto con n8n, de añadir la capa a traer una versión nueva:

```bash
# 1. Añadir la capa como submódulo
git submodule add https://github.com/Sebastian93BC/universal-ide-agents.git .modules/universal-ide-agents

# 2 y 3. Elegir el perfil y ver qué haría, sin escribir nada
.modules/universal-ide-agents/scripts/deploy-to-project.sh --dry-run --profile data-eng-n8n .

# 4. Instalarla
.modules/universal-ide-agents/scripts/deploy-to-project.sh --profile data-eng-n8n .

# 5. Comprobar el proyecto
python3 .modules/universal-ide-agents/scripts/check.py --project .

# 6. Guardarlo con tu propio commit: el despliegue no hace commits
git add .gitmodules .modules .agents .claude .github
git commit -m "chore: universal-ide-agents"

# 7. Más adelante, traer la versión nueva y repetir 3 a 6
git submodule update --remote .modules/universal-ide-agents
```

Esto es lo que imprime cada paso en un proyecto nuevo. El `--dry-run` dice qué perfiles resolvió, cuánto instala y cada archivo que crearía:

```console
$ .modules/universal-ide-agents/scripts/deploy-to-project.sh --dry-run --profile data-eng-n8n .
[dry-run] universal-ide-agents 3.1.0 -> /ruta/a/mi-proyecto
[dry-run] perfiles: data-eng-n8n (resueltos: core, data-eng-base, data-eng-n8n); IDE: antigravity, claude, vscode
[dry-run] 10 agentes, 20 skills, 5 reglas, MCP: context7, mongodb
[dry-run] crear      .agents/agents/code-reviewer.md
[dry-run] crear      .agents/agents/data-engineer.md
…
[dry-run] crear      .github/skills/universal-ide-agents-usage/SKILL.md
[dry-run] resumen: 114 nuevos, 0 actualizados, 0 borrados, 0 sin cambios
```

La instalación imprime lo mismo sin `[dry-run]`, y la comprobación revisa el resultado:

```console
$ python3 .modules/universal-ide-agents/scripts/check.py --project .
== Verificación del proyecto mi-proyecto ==
[OK]    manifiesto del despliegue
[OK]    AGENTS.md, CLAUDE.md y GEMINI.md (informativo)
[OK]    archivos desplegados (113)
[OK]    punteros de una línea
[OK]    AGENTS.md dentro del tope
[OK]    name de skill igual a carpeta
[OK]    tools de los agentes válidos en cada IDE
[OK]    sin copias de conflicto (SKILL 2.md)

[OK] Todo en orden (0 aviso(s)).
```

Son 113 archivos desplegados y no 114 porque el manifiesto, `.agents/universal-ide-agents.json`, no se cuenta a sí mismo.

Al actualizar, el `--dry-run` muestra solo lo que cambia. Este proyecto tenía la versión anterior al guardián de Antigravity:

```console
$ git submodule update --remote .modules/universal-ide-agents
Submodule path '.modules/universal-ide-agents': checked out 'd103578e1ea7eb1430d0eb4f4eb2bf06222677d9'
$ .modules/universal-ide-agents/scripts/deploy-to-project.sh --dry-run --profile data-eng-n8n .
[dry-run] universal-ide-agents 3.1.0 -> /ruta/a/mi-proyecto
[dry-run] perfiles: data-eng-n8n (resueltos: core, data-eng-base, data-eng-n8n); IDE: antigravity, claude, vscode
[dry-run] 10 agentes, 20 skills, 5 reglas, MCP: context7, mongodb
[dry-run] crear      .agents/hooks.json
[dry-run] crear      .agents/hooks/universal-ide-agents-guard.py
[dry-run] actualizar .agents/rules/three-level-limits.md
[dry-run] actualizar .agents/universal-ide-agents.json
[dry-run] actualizar .claude/hooks/universal-ide-agents-guard.py
[dry-run] actualizar .claude/rules/three-level-limits.md
[dry-run] actualizar .github/instructions/three-level-limits.instructions.md
[dry-run] resumen: 2 nuevos, 5 actualizados, 0 borrados, 107 sin cambios
```

Lo que ya no corresponde al perfil se borra. Un archivo instalado que editaste a mano no se pisa: el despliegue lo marca como conflicto y se detiene.

### Si algo falla

El despliegue sale con código 2 y no escribe nada si encuentra un conflicto:

- **Un archivo que no es de la capa**, con el mismo nombre que uno que instalaría. Revísalo y renómbralo si puedes.
- **Un archivo de la capa que editaste** desde el último despliegue. Lleva tus cambios a otro sitio.

En los dos casos, `--force` sobrescribe. El resto de los mensajes y qué hacer con cada uno está en [docs/usage-guide.md](docs/usage-guide.md), sección 10.

### Quitar la capa

Borra los archivos que lista `.agents/universal-ide-agents.json`, el propio manifiesto y, si quieres, el submódulo.

### Cosechar conocimiento de tus carpetas

El harvester alimenta este repositorio con lo que aprendes en tus proyectos. Recorre las carpetas que le indiques (proyectos, cursos, memorias de los IDE), encuentra los archivos de agentes, reglas o memorias nuevos o cambiados desde la última vez, y escribe un informe en `harvester/inbox/<fecha>/harvest_report.md`, donde marca los que mencionan a tus clientes. Después, el agente `knowledge-harvester` generaliza lo útil y lo lleva a `core/`.

```bash
python3 scripts/harvest.py --init            # crea harvester/sources.local.json desde el ejemplo
python3 scripts/harvest.py --check-config    # qué carpetas y cuántos archivos leería, sin escribir nada
python3 scripts/harvest.py                   # cosecha y escribe el informe
python3 scripts/harvest.py --mark-processed  # además recuerda lo visto, para informar solo de cambios
```

Qué lee se configura en `harvester/sources.local.json`, que git ignora. Otro archivo, con `--config RUTA` o la variable `UIA_HARVEST_CONFIG`.

| Campo | Qué hace |
| :--- | :--- |
| `watchRoots` | Las carpetas que recorre. Cada una lleva `id`, `path` (admite `~`), `category` (`projects`, `courses`, `research` o `agent-memory`) y `maxDepth`. |
| `includePatterns` | Qué archivos lee, como patrones (`AGENTS.md`, `.claude/**/*.md`, `**/memory/*.md`), a cualquier profundidad. Cada carpeta puede tener los suyos. |
| `fileExtensions`, `excludeDirs` | Las extensiones admitidas y las carpetas que se saltan, como `node_modules` o `.venv`. |

Los nombres de tus clientes van en `harvester/sanitization.local.json` (`{"forbiddenClientTerms": ["ACME"]}`), que git ignora. Se suman a los de `harvester/schema/sanitization_rules.json` y los usan el informe, el validador y el escáner. El harvester nunca recorre este mismo repositorio.

## Estructura del repositorio

```text
universal-ide-agents/
├── core/                    la fuente; se edita solo aquí
│   ├── agents/              los agentes, por categoría
│   ├── skills/              las skills, por categoría
│   ├── rules/               las reglas, con su trigger
│   ├── hooks/               el guardián y su conexión con cada IDE
│   ├── mcp/                 el catálogo y la plantilla de servidores MCP
│   └── playbooks/           incidentes de producción ya resueltos
├── profiles/                qué incluye cada perfil
├── scripts/                 compilar, desplegar, verificar, escanear y cosechar
├── tests/                   las pruebas que corre make check
├── harvester/               la configuración del harvester
├── docs/                    la guía de uso, el catálogo, la guía por IDE y el contrato
├── .agents/                 la copia para Antigravity, generada desde core/
├── .claude/                 la copia para Claude Code, generada desde core/
├── .github/                 la copia para Copilot, generada desde core/, y el workflow
├── Makefile                 make check, el verificador único
├── CHANGELOG.md             qué cambió en cada versión
├── CONTRIBUTING.md          cómo contribuir y publicar una versión
├── LICENSE                  MIT
└── AGENTS.md                las reglas para los agentes que trabajan aquí
```

Las copias de `.agents/`, `.claude/` y `.github/` están en git para que el repositorio funcione en los tres IDE al abrirlo, y no se editan a mano. Por ejemplo, la regla `core/rules/core/three-level-limits.rule.md` se copia como `.agents/rules/three-level-limits.md`, `.claude/rules/three-level-limits.md` y `.github/instructions/three-level-limits.instructions.md`.

## Hoja de ruta

Versión actual: `3.1.0`, del 2026-11-25. Lo hecho desde entonces está en la sección `Unreleased` del [CHANGELOG](CHANGELOG.md). El repositorio todavía no tiene etiquetas de git, así que los proyectos siguen `main`.

- [x] Una fuente compilada para Claude Code, Antigravity y GitHub Copilot
- [x] Perfiles, despliegue con manifiesto y verificación del proyecto
- [x] Límites del agente con el guardián en Claude Code
- [x] El guardián también en Antigravity
- [x] Harvester para cosechar conocimiento de los proyectos
- [x] En uso en un proyecto piloto de `template-data-flow-automation`
- [ ] Probar en el piloto el guardián del llavero y el de Antigravity
- [ ] Primera etiqueta de versión, para que cada proyecto fije el submódulo a una versión

## Contribuir

La guía está en [CONTRIBUTING.md](CONTRIBUTING.md): el entorno, cómo editar `core/` y generar las copias, `make check`, los commits y cómo se publica una versión. Lo que cambia entre versiones se anota en el [CHANGELOG](CHANGELOG.md). Las instrucciones para los agentes que trabajan aquí están en [AGENTS.md](AGENTS.md).

## Licencia

Distribuido bajo la licencia MIT. Ver [LICENSE](LICENSE).

## Contacto

Juan Sebastián Bustos Cordero · [@Sebastian93BC](https://github.com/Sebastian93BC)

Repositorio: [github.com/Sebastian93BC/universal-ide-agents](https://github.com/Sebastian93BC/universal-ide-agents). Errores y propuestas, en sus [issues](https://github.com/Sebastian93BC/universal-ide-agents/issues).

## Más documentación

| Documento | Cuándo leerlo |
| :--- | :--- |
| [docs/usage-guide.md](docs/usage-guide.md) | Para instalar, elegir perfil, desplegar, verificar, actualizar y quitar la capa en un proyecto. |
| [docs/asset-catalog.md](docs/asset-catalog.md) | Para saber qué hace cada agente, skill y regla, y qué incluye cada perfil. |
| [docs/multi-ide-consumption.md](docs/multi-ide-consumption.md) | Para saber qué archivo va a qué carpeta en cada IDE y qué carga cada uno. |
| [docs/template-dfa-contract.md](docs/template-dfa-contract.md) | Si integras la instalación en una plantilla de proyectos: el manifiesto, la verificación, el guardián y el cierre de tarea. |
| [core/mcp/catalog.md](core/mcp/catalog.md) | Para configurar los servidores MCP con seguridad. |
| [core/playbooks/data-engineering-production-playbook.md](core/playbooks/data-engineering-production-playbook.md) | Para incidentes de producción ya resueltos: síntoma, causa y arreglo. |
| [CHANGELOG.md](CHANGELOG.md) | Para ver qué cambió en cada versión. |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Para proponer un cambio o publicar una versión. |

<!-- markdownlint-disable MD033 -->

# Changelog

Release journal for `universal-ide-agents`.

This file follows Semantic Versioning and records meaningful changes to the shared VS Code, Claude Code, and Antigravity asset library.

---

## Unreleased

### Changed

- **Neutral base agents.** The seven agents of the base profile no longer name Dagster, dbt, DuckDB, PySpark, Airflow or n8n. Each agent reads the tool declared by the module (`module.yaml`) and asks when none is declared.
- **Tool-specific content moved to profile skills.** Dagster and dbt verification (`dg check defs`, `dbt parse`, backfills, DuckDB write concurrency) is in the new skill `dagster-dbt-verification`, which only the Dagster profile receives. n8n content (Always Output Data with `$merge`/`$out`, `$expr` with `$dateFromString`) is in `n8n-workflow-engineering`, section 3.
- **`mongodb-query-optimizer`** aligned with the project standard `docs/standards/mongodb-query-optimization.md`: diagnostics, ESR operators, cost of indexes and the dummy-base rule. Index on moving windows removed; see `mongodb-rolling-window-precalc`.
- **Handoff note follows the project's `AGENTS.md`.** `session-handoff` defers to the section and order that the project's `AGENTS.md` designates. Without one, the default form puts the latest entry last and always has a `Descartado:` field; resuming a task reads the last entry first.
- **Guard hook command safe before deploy.** The hook command in `docs/template-dfa-contract.md` (section 5) runs the guard only if the file exists. Before the layer is deployed, the old command exited with code 2 and blocked every tool call.
- **Single branch.** `main` replaces `development`, `quality` and `production`.
- **One owner per topic.** `evidence-verification` is no longer an always-on rule over every file: it is a skill (profile `core`) loaded for reviews. As a rule it shaped plans with tagged-finding tables nobody asked for, and a rule cannot be limited to reviews in Claude Code or Copilot. `n8n-workflow-engineering` leaves `data-eng-n8n`, which is now the same as `data-eng-base`: n8n conventions belong to the project's own n8n tooling. `subagent-orchestration-patterns` moves from `core` to `automation-infra`, so no project profile deploys it. Both remain in `data-eng-full`.
- **MongoDB rule split.** `mongodb-bson-and-merge-invariants` keeps BSON semantics, `$merge` and cents. Its `$merge` item now forbids both `whenMatched: "merge"` and `"replace"`, and in template projects defers to `docs/standards/traceability-metadata.md`. Sharding and CSFLE move to the new rule `mongodb-sharding-and-csfle-invariants`, still in `data-eng-base`.
- **Agents recommended, not launched.** The descriptions of `code-reviewer`, `data-modeling-architect` and `docs-steward` state each agent's moment in the flow and that the chat recommends it in one line and launches it only if the person says yes. The moments: before the step to the ETL tool or the deployment, when a task touches several collections or operations, and before a release. `code-reviewer` absorbs the pipeline criteria of `pipeline-reviewer` and the personal-data checks. `docs-steward` is now read-only and proposes corrections without applying them.
- **Guard: Docker.** The guard asks before `docker run` without `--rm` (removing such a container leaves orphan anonymous volumes) and before deleting volumes (`docker volume rm|remove|prune`, `docker system prune --volumes`, `docker compose down -v`), which also takes the local tool's volumes while it is stopped. Two new limits in `three-level-limits` (now nine).
- **Guard in Antigravity.** Deploy now writes `.agents/hooks.json` (source `core/hooks/antigravity.hooks.json`), which runs the same guard from `.agents/hooks/` with `--antigravity`; the hub build compiles the script but not the connection, as in Claude Code. An existing foreign `.agents/hooks.json` is a conflict. The adapter maps `run_command` to Bash, `read_file`/`write_file`/`edit_file` to Read/Write/Edit (only their `Path`), the text written into an already running command (`manage_task` with `send_input` in Antigravity IDE 2.10.0, and `send_command_input`) to Bash, and, for unknown tools, `Command`/`Input` arguments to Bash, `Glob`/`Include` arguments (such as the `Includes` list of `grep_search`) to a Grep glob and `Path`/`Dir`/`File` arguments to paths, whether text or a list of texts. It answers `deny` or `force_ask` (`ask` does not ask under the `Auto` preset), and nothing with exit 0 when it has no objection: in Antigravity `{}` denies and a non-zero exit blocks the call, so the guard swallows its own errors and lets the call through, as in Claude Code. The hook command exits 0 when the script or `python3` is missing. Verified on Antigravity IDE 2.10.0 in a throwaway folder.
- **Guard: keychain and `dfa secret`.** Two new "never" limits in `three-level-limits` (now eleven). Point 10, never read the keychain: the guard denies the `security` program except `list-keychains` without `-s` and `show-keychain-info`, and any path in a `Keychains` folder or to a `.keychain`/`.keychain-db` file, by tool (Read, Grep, Glob, Edit, Write) or by command, read-only commands included. It also denies `dfa`'s secret store, `data_flow_automation.store` and `MacKeychain`, which call `security` internally, inline, in `python -c`, in a heredoc fed to an interpreter, in `bash -c` or in a message. A script written to a file and run later still passes; the template accepts that for `local` (T63). With the template's decision T63 the `local` item trusts `security`, so an unlocked keychain hands it over without a dialog. Point 11, never store or change a secret: `dfa secret` is denied with any subcommand except `log`, which only shows names. `dfa mongo --env local`, `dfa env`, `dfa doctor` and `dfa secret log` still pass without asking; tests pin it. `dfa` itself calls `security` as a subprocess, which the guard does not see. The guard's docstring now lists `Glob` in the hook matcher, as `hooks.json` and the contract do.
- **Task close stays in the session (template decision T62).** `docs/template-dfa-contract.md` section 6: `dfa task close` only checks that the task can close and marks the plan closed; the session agent writes the task knowledge, `plans/knowledge.md` and the `plans/registry.md` line following the project's `AGENTS.md`. The message and response block that `dfa` was to exchange with `knowledge-harvester` leave the contract, and section 8, item 3 is marked discarded. The agent keeps its task-close mode for use outside the template; the phrases saying `dfa` invokes it or reads its report are gone. `harvester/sources.example.json` adds `plans/knowledge.md` to `includePatterns`; the periodic harvest never depended on `CANDIDATOS-HUB`.
- **Template paths (template decision T72, `v0.1.1`).** Template projects keep every task in `tasks/` (closed ones in `tasks/closed/`), the registry in `tasks/registry.md` and the project knowledge in `docs/project/knowledge.md`. `docs/template-dfa-contract.md` section 6, `task-plan` and `harvester/sources.example.json` cite the new paths.

- **Model and effort per agent (Claude Code).** The ten agents declare `model` and `effort` in their frontmatter: `sonnet` for the implementation and test agents, `opus` for the analysis and review agents, with `effort` from `low` to `high`. The compiled copy in `.claude/agents/` keeps both fields; `.agents/` and `.github/` drop them, since Antigravity and Copilot do not take these values. Test: `tests/test_agent_fields.py`.
- **Model per agent in Antigravity.** Deploy adds a second hook to `.agents/hooks.json`, `universal-ide-agents-models.py`, which sets the `Model` parameter of `invoke_subagent` per agent (Antigravity frontmatter only takes tiers). An explicit `Model` wins. A model the plan does not offer makes the call fail with the list of valid names. Verified with `agy` 1.6.1 on a deployed throwaway project and in Antigravity.
- **Search for Antigravity agents.** `search` now compiles to `grep_search` plus `run_command`: Antigravity 2.10.0 / `agy` 1.6.1 accept `grep_search` but do not always provide it, so read-only agents could not search. As a consequence those agents are no longer read-only by tool list in Antigravity; the guard and the IDE's command permissions apply. Claude Code is unchanged.

### Removed

- **Agent `planner`.** It clashed with the IDEs' own plan mode: in the pilot its second plan (517 lines, 17 steps) was discarded. Replaced by the skill `task-plan` (profile `core`), short guidelines for the plan the IDE writes: the form and place come from the project's guide, open questions that change the path are asked before planning, and the task is registered when the project's `AGENTS.md` says so.

### Added

- **Header on documents for people.** `docs/*.md` start with a five-field header (`titulo`, `estado`, `revisado`, `para`, `etiquetas` from a ten-word vocabulary), the same form as the template's documents. `make check` requires it (`check.py`, `check_doc_headers`); agents, skills and rules keep the front matter their IDE expects. `README.md`, `CHANGELOG.md` and `CONTRIBUTING.md` carry no header, as in the template: they are the repository's front page on GitHub, which would show it as a table.
- **README rewritten from scratch** in plain Markdown, with the template's v0.1.0 README as the model and Best-README-Template as the content reference: badges, table of contents, about and built with, requirements and numbered installation, an end-to-end example with the real output of each command (add, profile, dry run, install, check, update), repository structure, roadmap with the current version, contributing, license, contact and further documentation. New `CONTRIBUTING.md` (environment, `make check`, commits, documents, releasing) and `docs/img/logo.svg`. The architecture diagram shows the current counts (10 agents, 42 skills, 7 rules) and the seven real profiles.
- **Profile `dfa-project`** for `template-data-flow-automation` projects: an explicit list with no `extends`. Three agents that are recommended at their moment (`code-reviewer`, `data-modeling-architect`, `docs-steward`), the skills `task-plan`, `session-handoff`, `evidence-verification`, `universal-ide-agents-usage` and `mongodb-schema-design`, the rules `three-level-limits` and `mongodb-bson-and-merge-invariants`, the guard, and no MCP servers. `docs/template-dfa-contract.md` now deploys it; `knowledge-harvester` is not included until `dfa task close` exists.
- Skills `universal-ide-agents-usage`, `git-tags-and-releases` and `gitlab-ssh-access` (profile `core`).
- `docs/usage-guide.md`: installation, profiles, deploy, verify, update, troubleshooting.
- Test `tests/test_neutral_agents.py`: the base profile must not name any ETL tool.

### Fixed

- **Guard: naming a secret's variable in text that does not expand it is not printing it.** The `echo`/`printf` check crossed line breaks and ignored quoting, so a heredoc that wrote a script mentioning `$MONGODB_URI`, `echo 'mongosh "$MONGODB_URI"'`, `\$MONGODB_URI` or a comment were all denied. The guard now looks at the text the shell expands (no single quotes, no `\$`, no comments) on one line. The body of a heredoc written by `cat` or `tee` is text for every check, unless its delimiter is unquoted and it runs `$(...)` or backticks; bodies fed to a shell, `mongosh` or `psql` still count. New: `cat <<EOF` and `cat <<<` that expand a secret to the output (stdout, `>&2`, `/dev/stderr`) are denied; written to a file, they are not.
- **Guard: searching or reading a command's name is not running it.** Client environments, deployments, `git commit|push` and drops were matched anywhere in the command, so `grep -rn deploy_n8n scripts/` asked for confirmation and `grep -rn dropCollection src/` was denied outright. The guard now checks each segment of the command and skips the ones that start with a read or search command (`grep`, `rg`, `cat`, `head`, `tail`, `ls`, `find` without `-exec` or `-delete`, `git log|grep|show|diff|blame|status`). A segment with a command substitution is never skipped, and reading a `.env` is still denied. `three-level-limits` says so.
- **Task-close consolidation fixes what the task made false.** In `knowledge-harvester` (task-close mode), a new step rereads the project knowledge about what the task touched (operation, collection, file), even when the task's knowledge does not mention it. It updates what the task refines, and strikes only the part that no longer holds (`superado por …`), keeping the rest. Before, it only added: an older line about the same `$merge` stayed false.
- **Agent `tools` translated per IDE.** Agents declared `tools` with VS Code Copilot names, which Claude Code does not recognize, so they started without tools. The build now writes `Read`, `Grep`, `Glob`, `Edit`, `Write` and `Bash` in `.claude/agents/`, and `view_file`, `grep_search`, `replace_file_content` and `run_command` in `.agents/agents/`; Copilot is unchanged. An unknown name fails the build, and `check.py` validates the names for each IDE. Checked in a Claude Code session: subagents started and used their tools.
- **`mongodb-bigdata-patterns` follows the `$merge` rule.** Section 2 recommended `whenMatched: "replace"` or `"keepExisting"`, which contradicted `mongodb-bson-and-merge-invariants` in the same profile. It now uses `whenNotMatched: "insert"` with a `whenMatched` pipeline that names only the operation's fields, and forbids `"replace"` and `"merge"`. A test checks that no skill recommends them.
- **Frontmatter is valid strict YAML.** 19 skill descriptions had ": " inside an unquoted value, which a strict YAML reader rejects (Claude Code tolerated it). They now use " — " instead. New test `tests/test_frontmatter_yaml.py` reads every header in `core/` and the compiled copies with a standard-library checker and, when installed, with PyYAML `safe_load`; CI installs PyYAML.
- `check.py`: changes to `AGENTS.md`, `CLAUDE.md` or `GEMINI.md` since the last deployment are informational, not failures. Only `deploy.py` (exit code 3) protects those files.
- English names for files and folders (`three-level-limits`, `template-dfa-contract`); content stays in Spanish.

---

## 3.1.0 · 2026-11-25

Usable by people other than its maintainer.

### Changed

- **`plans/` is no longer versioned.** It is the maintainer's local task log, names projects and clients, and the repository is public; `.gitignore` now excludes it.
- **README rewritten**: what it is, how to install it in a project (submodule, profile, dry run, deploy, verify, guard, update, remove), how the repository is organized (`core/` vs. the generated `.agents/`, `.claude/`, `.github/`), how to work on it and how to configure the harvester. The technology overview and badges were removed.
- **Harvester configurable by anyone** (`scripts/harvest.py`): configuration from `--config`, `UIA_HARVEST_CONFIG` or `harvester/sources.local.json`; without one it stops and explains instead of scanning the example paths. New `--init` and `--check-config` (shows roots and candidate counts, writes nothing). `includePatterns` (alias of the old, previously ignored `targetPatterns`) now selects files, at any depth and per root; missing roots are reported; the repository never harvests itself. The example configuration is generic.
- **Local client terms**: `harvester/sanitization.local.json` (ignored) adds to the public `forbiddenClientTerms`; the validator, the scanner and the harvester use both. Client terms now match inside snake_case names.
- **The public client-term list is now empty**: it published the very names it protects. Maintainers keep theirs in `harvester/sanitization.local.json`; CI still blocks emails, tenant URLs, tokens, credentials and personal paths.
- **History rewritten** to remove `plans/`, the client-term list, personal paths and client paths from every commit; commit ids from before this release changed.

---

## 3.0.0 · 2026-11-25

Generic layer for projects generated by `template-data-flow-automation` (plan `005`).

### Breaking

- **Deployment no longer touches the project root.** `scripts/deploy-to-project.sh` is now a wrapper of `scripts/deploy.py` and writes only under `.agents/`, `.claude/` and `.github/`. It no longer copies `AGENTS.md`, `CLAUDE.md`, `.antigravity-instructions.md`, `.github/copilot-instructions.md`, `.github/hooks/`, `docs/` or `scripts/`, and no longer scaffolds `plans/`.
- **`--profile` now filters.** Only the agents, skills, rules and MCP servers of the requested profiles are deployed. `data-eng-mongodb` is replaced by `data-eng-base`; the default profile is `data-eng-base`.
- `--clean` is kept for compatibility; pruning what a previous deployment left behind is now the default and is limited to files listed in the manifest.

### Added

- **Deployment manifest** `.agents/universal-ide-agents.json` (version, profiles, date, deployed files, root file hashes). Redeploying with the same source changes nothing; files not owned by the deployment, or edited locally, stop the deployment (exit 2) unless `--force`.
- **Tool-agnostic profiles with `extends`**: `data-eng-base` (core, MongoDB, data modeling) plus `data-eng-n8n` or `data-eng-dagster-duckdb`, combinable (`--profile a,b`). `data-eng-lakehouse` and `data-eng-full` now extend them.
- **Three-level limits** (`core/rules/core/three-level-limits.rule.md`): seven rules, each with one restriction, one reason and a mechanical check in the Claude Code `PreToolUse` guard `core/hooks/universal-ide-agents-guard.py`, deployed to `.claude/hooks/`.
- **Task-close mode for `knowledge-harvester`**: `knowledge-harvester cierre-tarea --tarea … --conocimiento-tarea … --conocimiento-proyecto …`, documented as the contract with `dfa task close` in `docs/template-dfa-contract.md`.
- **`session-handoff` skill**: handoff note in the task before ending a session, for the next session or the other IDE.
- **Single verifier** `make check` (`scripts/check.py` + tests): core validity, compiled output in sync, no sync-conflict copies, one-line pointers, `AGENTS.md` line cap, skill `name` equals folder, profiles resolve, docs indexed and links alive, sensitive data. `check.py --project DIR` verifies a deployed project (manifest present, `AGENTS.md`/`CLAUDE.md`/`GEMINI.md` unchanged).
- **Sensitive data scanner** `scripts/scan_sensitive.py` (emails, tenant URLs, GUIDs, token-shaped strings, credentials in URIs, personal paths, client names), run on every PR by `.github/workflows/check.yml`.
- `scripts/uia_lib.py`: one inventory and one compiler shared by build, deploy and check. Rules now require a valid Antigravity `trigger`; asset names must be unique across categories.

### Changed

- `CLAUDE.md`, `GEMINI.md` and `.github/copilot-instructions.md` are one-line pointers (`@AGENTS.md`); their content moved into `AGENTS.md`. `.antigravity-instructions.md` was removed (Antigravity does not read it).
- Hub-only assets moved to category `hub` and are never deployed: skills `knowledge-harvester` and `skill-creator`, rule `planning-and-versioning`.
- `planner` and `implementer` take the plan location from the project's `AGENTS.md` instead of assuming `plans/{slug}_plan.md`.
- Submodule instructions use HTTPS (`https://github.com/Sebastian93BC/universal-ide-agents.git`) in `.modules/universal-ide-agents`; anonymous clone verified.
- `harvester/sources.example.json` uses generic paths.

### Fixed

- Removed 60 sync-conflict duplicates (`SKILL 2.md`, `SKILL 3.md`, `* 3.py`) from the compiled folders; `.gitignore` and `make check` now catch them.

---

## 2.0.0 · 2026-11-18

<div>

[![Release](https://img.shields.io/badge/release-2.0.0-0F766E?style=for-the-badge)](./README.md) [![Target: Multi-IDE](https://img.shields.io/badge/target-Antigravity%2C%20Claude%20Code%20%26%20VS%20Code-4f46e5?style=for-the-badge&logo=google&logoColor=white)](./docs/asset-catalog.md) [![Domain](https://img.shields.io/badge/domain-Data%20Engineering%20%26%20Lakehouse-1D4ED8?style=for-the-badge)](./core/playbooks/data-engineering-production-playbook.md)

</div>

### Added

- **Single Source of Truth Architecture (`core/`) & Multi-IDE Compiler (`scripts/validate_and_build.py`)**:
  - Centralizes canonical definitions in `core/agents/`, `core/skills/`, `core/rules/`, `core/mcp/`, `core/hooks/`, and `core/playbooks/`.
  - Automatically validates YAML frontmatter, Antigravity `<= 12,000` character limits, zero Mermaid diagrams, and zero forbidden client terms (`harvester/schema/sanitization_rules.json`), compiling output mirrors to `.agents/` (Antigravity), `.claude/` (Claude Code), and `.github/` (VS Code Copilot).
- **Periodic Knowledge & Skill Harvester (`scripts/harvest.py` & `harvester/`)**:
  - Incremental SHA-256 scanner across local project directories, course notes, and IDE memories (`~/.claude/projects/*/memory/`, `~/.gemini/antigravity-ide/knowledge/`).
  - Implements the procedural memory consolidation ETL pipeline (`CREATE` / `UPDATE` / `INVALIDATE`) with client term pre-screening into `harvester/inbox/<YYYY-MM-DD>/harvest_report.md`.
- **11 Canonical Agents (`core/agents/`)**:
  - **Data Engineering**: `data-engineer`, `data-modeling-architect`, `data-security-auditor`, `pipeline-reviewer` (with anti-false-positive evidence tagging `[VERIFICADO]` vs `[INFERIDO]` and 4-tier taxonomy `DEFECTO` / `CONDICIONAL` / `ENDURECIMIENTO` / `PROPUESTA`), and `pipeline-incident-triage`.
  - **Core Lifecycle**: `planner`, `implementer`, `code-reviewer`, `docs-steward`, `tdd-cycle`, and `knowledge-harvester`.
- **25 Modular Data Engineering & Core Skills (`core/skills/<category>/<name>/SKILL.md`)**:
  - **MongoDB Big Data & Transactional**: `mongodb-schema-design`, `mongodb-query-optimizer`, `mongodb-sharding-operations` (2-phase empty collection pre-split), `mongodb-bigdata-patterns` (safe `$merge` pipelines), `mongodb-rolling-window-precalc` (single raw read per day, `$setWindowFields` P95 histograms, monotonic `lastSeen`), and `mongodb-csfle-governance` (`_PLAIN` / `_HASH` / `_ENCRYPTED` + `crypt_shared` errors `31127`, `9710000`, `17217`).
  - **DuckDB / DuckLake, Lakehouse & CDC Streaming**: `duckdb-parquet-optimization` (*Min-Max Zone Maps* vs Hive over-partitioning, single-writer lock), `ducklake-medallion-architecture`, `mongodb-to-duckdb-cdc-offload` (`QUALIFY ROW_NUMBER()` deduplication & tombstones), `pyspark-delta-iceberg-lakehouse` (*Liquid Clustering*, *AQE*, *Deletion Vectors*, *CDF*), and `kafka-debezium-cdc-streaming` (log-based CDC, PK partitioning, `BACKWARD_TRANSITIVE` Schema Registry, Outbox Pattern, DLQ).
  - **Dagster & Orchestration**: `dagster-asset-architecture` (`dg.EnvVar`, `dg check defs`), `dagster-duckdb-dbt-integration` (`concurrency_key`), `medallion-safety-guards` (5 production safety guards), `airflow-dagster-interoperability` (TaskFlow + Astronomer Cosmos), and `ai-pipeline-incident-triage`.
  - **dbt & Data Quality Governance**: `dbt-transactional-microbatch` (dbt 1.9+ `microbatch` + `lookback` + SCD2 snapshots), `dbt-contracts-and-unit-tests` (`contract: {enforced: true}` + native `unit_tests:`), `dbt-duckdb-lakehouse-patterns` (`union_by_name=true`), and `great-expectations-openlineage-quality` (GX 1.3+ & OpenLineage blast radius).
  - **Data Modeling & MDM**: `sql-to-nosql-modeling` (with `scripts/audit_relational_schema.py`), `attribute-pattern-eav`, `polymorphic-schema-design`, `schema-evolution-versioning`, `extended-reference-optimizer`, `polyglot-persistence-strategy`, and `data-mesh-and-mdm-governance` (tripartite 2:1 accounting consolidation without data loss).
  - **Automation, Infra & Core**: `parallel-processing-patterns`, `docker-data-stack` (75% memory rule against OOM `exit 137`), `n8n-workflow-engineering` (stateless Hub-and-Spoke & static checks `S01..S05`), `ml-inference-pipeline-safety` (`sklearn.pipeline.Pipeline` serialization without `fit_transform` in production), `otel-pipeline-observability` (3-level OTel spans: `Module -> Process -> Operation`), `subagent-orchestration-patterns`, `knowledge-harvester`, and `skill-creator`.
- **MCP Catalog, Deployment Profiles & Production Playbook**:
  - Added `core/mcp/catalog.md` and `core/mcp/templates/data-eng-full.mcp.json` (`dbt-mcp`, `mcp-server-dagster`, `mcp-server-duckdb --read-only`, `mongodb-mcp-server`, `postgres-mcp`, `context7`).
  - Added `profiles/` (`core.json`, `data-eng-full.json`, `data-eng-mongodb.json`, `data-eng-lakehouse.json`, `data-eng-n8n.json`).
  - Added `core/playbooks/data-engineering-production-playbook.md` (`INC-01` through `INC-10`) and root `AGENTS.md`.

### Changed

- Upgraded `scripts/deploy-to-project.sh` to support `--target all|antigravity|claude|vscode` and `--profile <profile-id>` while preserving 100% backward compatibility with existing `.githubconfig/universal-ide-agents` submodule consumers.

---

## 0.2.0-dev · 2026-06-13

<div>

[![Release](https://img.shields.io/badge/release-0.2.0--dev-0F766E?style=for-the-badge)](./README.md) [![Target: Multi-IDE](https://img.shields.io/badge/target-VS%20Code%2C%20Claude%20Code%20%26%20Antigravity-4f46e5?style=for-the-badge&logo=google&logoColor=white)](./docs/antigravity-consumption.md) [![Stage](https://img.shields.io/badge/stage-multi--IDE%20expansion-1D4ED8?style=for-the-badge)](./docs/antigravity-consumption.md)

</div>

### Added

- **Claude Code Support**: Added `CLAUDE.md` to bridge repository instructions, agents, and modular scripts to the Claude Code CLI.
- **Data Science / Notebook Methodology**: Native support for the 6-phase experimental notebook lifecycle (Exploration → Extraction → Diagnosis → Lessons → Commits → Promotion).
- **New Agents**:
  - `.github/agents/Code Reviewer.agent.md` focusing on code quality, security (OWASP), accessibility, and design patterns.
  - `.github/agents/Data Science Developer.agent.md` to guide the 6-phase notebook cycle.
  - `.github/agents/Scientific Paper Research.agent.md` relying on the `bgpt` MCP server.
- **New Instructions**:
  - `.github/instructions/Versioning.instructions.md` for `CHANGELOG.md` edits.
  - `.github/instructions/Planning.instructions.md` to route plans to the `plans/` directory.
  - `.github/instructions/NotebookMethodology.instructions.md` for notebooks development.
- **New Automation Tools**:
  - `scripts/save-session-output.sh` to backup plans, walkthroughs, and reviews.
  - `scripts/scaffold-experimental-module.sh` to bootstrap new notebooks folders.
  - `scripts/clean-notebook-outputs.py` to strip cells outputs and metadata.
- **Plans & Traceability Centralization**:
  - `plans/README.md` (dashboard) and `plans/knowledge_base.md` (tech decisions log).
  - `.github/sessions/trace-db.jsonl` log file for agent execution traces.

### Changed

- `scripts/deploy-to-project.sh` expanded to copy `CLAUDE.md` and dynamically rewrite hook commands inside `context.json`.
- `.github/copilot-instructions.md` made IDE-agnostic and expanded to include Claude Code in its scope.
- `.github/agents/Reviewer.agent.md` refactored to focus solely on VS Code assets quality.
- `.github/agents/Feature Builder.agent.md` updated to include `Code Reviewer` in its pipeline.
- `.github/hooks/context.json` updated with `on_complete` hook to automatically save session outputs.

---

## 0.1.2-dev · 2026-05-27

<div>

[![Release](https://img.shields.io/badge/release-0.1.2--dev-0F766E?style=for-the-badge)](./README.md) [![Target: Multi-IDE](https://img.shields.io/badge/target-VS%20Code%20%26%20Antigravity-4f46e5?style=for-the-badge&logo=google&logoColor=white)](./docs/antigravity-consumption.md) [![Stage](https://img.shields.io/badge/stage-multi--IDE%20expansion-1D4ED8?style=for-the-badge)](./docs/antigravity-consumption.md)

</div>

### Added

- Native **Antigravity** compatibility layer to support the Google DeepMind agentic environment.
- `.github/antigravity-instructions.md` & `.antigravity-instructions.md` containing repository-wide instructions, visual standards, and native role configurations (Planner, Implementer, Reviewer, Documentation Steward, Feature Builder).
- `docs/antigravity-consumption.md` — a comprehensive guide detailing how to integrate, configure, and consume these assets inside the Antigravity agentic environment, leveraging standard planning mode files and interactive slash commands (`/grill-me`, `/goal`, `/schedule`).
- Added walkthrough generation to the VS Code custom agent pipeline (`Feature Builder`), creating a matching `.github/sessions/{slug}/walkthrough.md` report at the end of delivery cycles for symmetric parity with Antigravity sessions.

### Changed

- `scripts/deploy-to-project.sh` expanded to map and deploy Antigravity instructions files alongside VS Code custom assets, maintaining idempotency and dry-run safety. Hardened with a signals `trap` on exit for temporary file cleanup and path normalization to prevent double trailing slash comparison bugs.
- `scripts/inject-context.sh` maximum root listed files made configurable via the `MAX_ENTRIES` environment variable (defaulting to 20).
- `README.md` and `docs/asset-catalog.md` updated to reflect the expanded support matrix, target badges, simplified agent layer (Planner, Documentation Steward, Reviewer, Feature Builder), and deprecated install-vscode-assets.sh helper.
- `Feature Builder` orchestration streamlined: removed deleted subagents from core pipeline and updated orchestrator steps (Steps 3, 4, 5) to use native Copilot Plan/Agent Modes or Antigravity's Planning Mode directly with disk-based plan tracking (`.github/sessions/{slug}/plan.md`).
- `Planner` agent upgraded to absorb design self-validation constraints, acting as its own quality validator to check for duplication, portability, and naming convention compliance.
- `Reviewer` agent edit tool guidelines hardened to strictly prevent accidental repository asset edits (strictly limited to writing its own report).
- Corrected `docs/vscode-consumption.md` layout paths from `.config/` to `.githubconfig/` to reflect v0.1.1 rename convention.
- Added warning banner in both `.github/antigravity-instructions.md` and `.antigravity-instructions.md` to prevent future copy-drift.

### Removed

- **Removed `Plan Architect.agent.md`**: Delegated planning validation directly to native Copilot Plan Mode or manual verification.
- **Removed `Implementer.agent.md`**: Scoped execution rules directly into the `Feature Builder` orchestrator, transitioning implementation tasks to native Copilot Agent Mode or Antigravity's Planning Mode.

## 0.1.1 · 2026-03-31

<div>

[![Release](https://img.shields.io/badge/release-0.1.1-0F766E?style=for-the-badge)](./README.md) [![Target](https://img.shields.io/badge/target-VS%20Code-007ACC?style=for-the-badge&logo=visualstudiocode&logoColor=white)](https://code.visualstudio.com/) [![Stage](https://img.shields.io/badge/stage-agent%20evolution%20%26%20deploy%20system-1D4ED8?style=for-the-badge)](./docs/vscode-consumption.md)

</div>

### Added

- `Documentation Steward` agent for source-control-aware updates to `README.md`, `CHANGELOG.md`, and conditional `LICENSE` maintenance.
- Session tracking infrastructure under `.github/sessions/` with an `index.md` trace file for historical context across Feature Builder runs.
- `scripts/deploy-to-project.sh` — canonical deployment script that distributes the full asset surface to consumer projects with explicit path mapping: `.github/` → `.github/`, `docs/` → `.github/docs/`, `scripts/` → `.github/scripts/`. Supports `--dry-run` to preview operations and `--clean` to remove files inside managed directories that no longer exist in the source. Automatically rewrites the hook command path in `context.json` after copying so it resolves correctly inside the consumer project. POSIX-compatible and idempotent.

### Changed

- `Planner` reworked: added `Explore` subagent for codebase research, structured four-phase workflow (Discovery → Alignment → Design → Refinement), session persistence to `.github/sessions/{slug}/plan.md` and `/memories/session/plan.md`, plan style guide, and handoff to `Implementer`.
- `Implementer` reworked: now reads the approved plan from session memory, logs progress to `.github/sessions/{slug}/implementation.md`, and includes expanded tools (web, terminal, memory, GitHub issue/PR access).
- `Feature Builder` expanded to a nine-step workflow with session slug generation (step 0), `Documentation Steward` integration (step 6), and session index logging (step 9). Added `edit` tool.
- `Documentation Guidelines` prompt model updated to `GPT-5.4 (copilot)`.
- `README.md`, asset catalog, and VS Code consumption guide updated to reflect the deploy system, documentation stewardship workflow, and session tracking.
- `scripts/install-vscode-assets.sh` marked deprecated in favor of `scripts/deploy-to-project.sh`.
- Canonical submodule path renamed from `.config/universal-ide-agents/` to `.githubconfig/universal-ide-agents/` to avoid collision with `.config/` directories commonly used by Python, Node.js, and other project toolchains. Updated in `README.md`, `docs/vscode-consumption.md`, and the `deploy-to-project.sh` usage block.

### Fixed

- Corrected `user-invokable` → `user-invocable` in frontmatter of `Feature Builder`, `Plan Architect`, and `Reviewer` agents.

## 0.1.0 · 2026-03-27

<div>

[![Release](https://img.shields.io/badge/release-bootstrap-0F766E?style=for-the-badge)](./README.md) [![Target](https://img.shields.io/badge/target-VS%20Code-007ACC?style=for-the-badge&logo=visualstudiocode&logoColor=white)](https://code.visualstudio.com/) [![Stage](https://img.shields.io/badge/stage-initial%20public%20baseline-1D4ED8?style=for-the-badge)](./docs/vscode-consumption.md)

</div>

### Added

- Root repository identity with `README.md`, `LICENSE`, `.gitignore`, and this changelog.
- A VS Code-first consumption guide for using the repository as a secondary configuration source.
- An asset catalog that documents the current agents, skills, prompts, instructions, hooks, and scripts.
- `scripts/install-vscode-assets.sh` for copying shared assets into target repositories.
- `scripts/inject-context.sh` for hook-driven context injection.
- A roadmap document that captures the next evolution of the repository.

### Changed

- Rewrote `.github/copilot-instructions.md` so it reflects the actual purpose of the repository.
- Improved the metadata and operating rules for the core agents: `Feature Builder`, `Planner`, `Plan Architect`, `Implementer`, and `Reviewer`.
- Upgraded the documentation prompt and documentation instruction guidance for repository consistency.

### Fixed

- Removed naming drift and stale project references inherited from unrelated work.
- Removed accidental workspace artifacts from source control scope.

### Notes

- `v0.1.0` supports VS Code only.
- Support for other editors should land as explicit future milestones, not as implied compatibility.

---

## Tag Convention

- Stable releases: `vMAJOR.MINOR.PATCH`
- Example: `v0.1.0`

## Branch Intent

- One branch: `main`. This repository is not deployed to any environment, so `development`, `quality` and `production` are not used.
- Work is committed to `main`. A release is a tag on a commit of `main`, following the tag convention above.
- Client environments (`development`, `quality`, `production`) are a property of client projects, not of this repository.

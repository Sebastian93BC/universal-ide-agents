"""U4: cada límite de la regla three-level-limits tiene su comprobación."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import unittest.mock

from tests._helpers import make_project, run_git
import uia_lib

GUARD = uia_lib.GUARD_HOOK
spec = importlib.util.spec_from_file_location("guard", GUARD)
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)


def bash(cmd: str, cwd: str = "/tmp"):
  return guard.evaluate({"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": cwd})


def decision(result):
  return result[0] if result else None


class NuncaTest(unittest.TestCase):
  def test_leer_env_por_herramienta(self):
    for path in (".env", "/p/.env", "/p/.env.local", "/p/config/.env.production"):
      self.assertEqual(decision(guard.evaluate({"tool_name": "Read", "tool_input": {"file_path": path}})), "deny", path)
    self.assertIsNone(guard.evaluate({"tool_name": "Read", "tool_input": {"file_path": "/p/.env.example"}}))
    self.assertIsNone(guard.evaluate({"tool_name": "Read", "tool_input": {"file_path": "/p/environment.md"}}))

  def test_grep_sobre_env(self):
    self.assertEqual(decision(guard.evaluate({"tool_name": "Grep", "tool_input": {"pattern": "URI", "glob": ".env*"}})), "deny")

  def test_leer_env_por_comando(self):
    for cmd in ("cat .env", "source .env && run", "grep KEY .env.local", "cp .env /tmp/x", "python3 -c 'open(\".env\")'"):
      self.assertEqual(decision(bash(cmd)), "deny", cmd)
    for cmd in ("cat .env.example", "ls -la .env", "test -f .env && echo hay", "git check-ignore .env", "echo hola > notes.env.md"):
      self.assertNotEqual(decision(bash(cmd)), "deny", cmd)

  def test_imprimir_secretos(self):
    for cmd in ("printenv", "env", "env | sort", "echo $MONGO_URI", "echo ${N8N_API_KEY}", "printf '%s' $DB_PASSWORD"):
      self.assertEqual(decision(bash(cmd)), "deny", cmd)
    for cmd in ("env FOO=1 python3 x.py", "echo $HOME", "echo hola"):
      self.assertNotEqual(decision(bash(cmd)), "deny", cmd)

  def test_borrar_colecciones_o_tablas(self):
    for cmd in ("mongosh --eval 'db.ventas.drop()'", "mongosh --eval 'db.dropDatabase()'",
                "duckdb x.duckdb 'DROP TABLE ventas'", "psql -c 'drop schema s cascade'", "psql -c 'TRUNCATE ventas'"):
      self.assertEqual(decision(bash(cmd)), "deny", cmd)


class PreguntarPrimeroTest(unittest.TestCase):
  def test_ambientes_del_cliente(self):
    for cmd in ("dfa mongo explain --env quality x", "dfa run --env=production", "dfa run --env development"):
      self.assertEqual(decision(bash(cmd)), "ask", cmd)
    self.assertIsNone(bash("dfa run --env local"))

  def test_base_remota(self):
    remote_uri = "mongodb+srv://" + "app" + "@" + "cluster.ejemplo.net/db"
    self.assertEqual(decision(bash(f"mongosh '{remote_uri}'")), "ask")
    self.assertEqual(decision(bash("mongosh \"$MONGO_URI\"")), "ask")
    self.assertEqual(decision(bash("psql -h db.ejemplo.net -U app")), "ask")
    self.assertIsNone(bash("mongosh mongodb://localhost:27017/dummy"))
    self.assertIsNone(bash("mongosh --host 127.0.0.1"))

  def test_despliegues(self):
    for cmd in ("dfa deploy --env quality", "./deploy_n8n.sh", "kubectl apply -f k8s/", "docker push img:1", "helm upgrade x ."):
      self.assertEqual(decision(bash(cmd)), "ask", cmd)

  def test_commit_y_push(self):
    for cmd in ("git commit -m x", "git -C repo push origin local", "git add . && git commit -am y"):
      self.assertEqual(decision(bash(cmd)), "ask", cmd)
    for cmd in ("git status", "git log --oneline", "git diff"):
      self.assertIsNone(bash(cmd), cmd)

  def test_contenedor_sin_rm(self):
    # Plan 014: un contenedor sin --rm, al borrarse, deja volúmenes anónimos huérfanos.
    for cmd in ("docker run -d mongo:7.0", "docker container run mongo", "docker run --rm=false mongo:7.0",
                "docker run --rm alpine true && docker run -d mongo:7.0",
                "sudo docker run --name m -p 27017:27017 mongo:7.0"):
      result = bash(cmd)
      self.assertEqual(decision(result), "ask", cmd)
      self.assertIn("--rm", result[1], cmd)
    for cmd in ("docker run --rm alpine true", "docker run --rm -it mongo:7.0 mongosh --help",
                "docker container run --rm=true alpine true", "docker ps", "docker compose up -d",
                "echo 'docker run sin rm' > notas.md"):
      self.assertIsNone(bash(cmd), cmd)

  def test_borrar_volumenes(self):
    # Plan 014: borrar volúmenes se lleva también los de la herramienta local cuando está apagada.
    for cmd in ("docker volume prune -f", "docker volume rm abc", "docker volume remove abc def",
                "docker system prune -a --volumes", "docker compose down -v", "docker-compose down --volumes"):
      result = bash(cmd)
      self.assertEqual(decision(result), "ask", cmd)
      self.assertIn("volúmenes", result[1], cmd)
    for cmd in ("docker volume ls", "docker volume inspect abc", "docker system prune -f",
                "docker compose down", "docker volume create datos"):
      self.assertIsNone(bash(cmd), cmd)


class SiempreTest(unittest.TestCase):
  def setUp(self) -> None:
    self.project = make_project(git=True)

  def tearDown(self) -> None:
    shutil.rmtree(self.project, ignore_errors=True)

  def edit(self):
    return guard.evaluate({"tool_name": "Edit", "tool_input": {"file_path": str(self.project / "README.md")}, "cwd": str(self.project)})

  def test_sin_rama_local_no_pregunta(self):
    self.assertIsNone(self.edit())

  def test_fuera_de_local_pregunta_y_en_local_no(self):
    run_git(self.project, "branch", "local")
    self.assertEqual(decision(self.edit()), "ask")
    run_git(self.project, "checkout", "-q", "local")
    self.assertIsNone(self.edit())


class LeerNoEsEjecutarTest(unittest.TestCase):
  """Plan 018: buscar o leer el nombre de un comando no es ejecutarlo."""

  def test_buscar_o_leer_un_nombre_no_objeta(self):
    for cmd in ("grep -rn deploy_n8n scripts/", 'rg "dfa deploy" docs', 'git log --grep "git push"',
                "cat scripts/deploy_n8n.sh", "find . -name deploy_n8n.sh", "grep -rn dropCollection src/",
                'grep -rni "DROP TABLE" sql/', "head -20 migrations/drop_old.sql && grep -c TRUNCATE x.sql",
                'git -C repo grep "db.x.drop()"', 'grep -rn "git commit" docs', "ls deploy_n8n.sh",
                'grep -rn -- "--env production" docs', "wc -l scripts/deploy_n8n.sh"):
      self.assertIsNone(bash(cmd), cmd)

  def test_ejecutar_sigue_objetando(self):
    for cmd, expected in (('mongosh --eval "db.x.drop()"', "deny"), ('psql -c "DROP TABLE t"', "deny"),
                          ("find . -name x -exec deploy_n8n.sh \\;", "ask"),
                          ("grep -l x src | xargs deploy_n8n.sh", "ask"),
                          ("bash scripts/deploy_n8n.sh", "ask"), ("./deploy_n8n.sh --env local", "ask"),
                          ("grep -c x a.txt; ./deploy_n8n.sh", "ask"),
                          ("grep x $(deploy_n8n.sh)", "ask"), ("cat `mongosh --eval 'db.x.drop()'`", "deny"),
                          ("find . -name '*.tmp' -delete -exec psql -c 'DROP TABLE t' \\;", "deny"),
                          ("rg --pre deploy_n8n.sh x", "ask"), ("git log && git push", "ask"),
                          ("grep x a.txt && dfa run --env production", "ask")):
      self.assertEqual(decision(bash(cmd)), expected, cmd)

  def test_leer_env_sigue_bloqueado(self):
    # La excepción no alcanza a las credenciales: leer .env es justo lo prohibido.
    for cmd in ("cat .env", "grep URI .env.local", "head .env"):
      self.assertEqual(decision(bash(cmd)), "deny", cmd)


class TextoQueNoImprimeTest(unittest.TestCase):
  """Plan 019: nombrar la variable de un secreto en un texto que no la expande no es imprimirla."""

  SCRIPT = ("cat > scripts/check.sh <<'EOF'\n#!/bin/sh\n# Uso: MONGODB_URI=... ./check.sh\necho \"comprobando\"\n"
            "mongosh \"$MONGODB_URI\" --quiet --eval 'db.x.countDocuments()'\nEOF\nchmod +x scripts/check.sh")

  def test_texto_literal_no_objeta(self):
    for cmd in (self.SCRIPT,
                "cat > notas.md <<'EOF'\nEjecuta con echo listo.\nLa URI va en $MONGODB_URI.\nEOF",
                "cat > x.sh <<\"EOF\"\necho $DB_PASSWORD\nEOF", "cat > x.sh <<\\EOF\necho $DB_PASSWORD\nEOF",
                "tee x.sh > /dev/null <<'EOF'\necho \"$N8N_API_KEY\"\nEOF",
                "echo 'mongosh \"$MONGODB_URI\" --eval x'", "echo \"Ejecuta: mongosh \\\"\\$MONGODB_URI\\\"\"",
                "printf 'Uso: mongosh $MONGODB_URI\\n'", "echo listo # luego $MONGODB_URI",
                "echo hola\n# echo $MONGODB_URI", "echo hola\nexport X=$MONGODB_URI",
                "cat > m.js <<'EOF'\ndb.tmp.drop()\nEOF", "cat <<EOF > x.txt\n$DB_PASSWORD\nEOF",
                "cat >> x.txt <<EOF\n${MONGODB_URI}\nEOF", "cat <<< 'texto $MONGODB_URI'", "echo ${#MONGODB_URI}", "cat > d.sh <<'EOF'\n./deploy_n8n.sh\nEOF"):
      self.assertIsNone(bash(cmd), cmd)

  def test_lo_que_expande_sigue_bloqueado(self):
    for cmd in ('echo "$MONGODB_URI"', "printf '%s' \"$DB_PASSWORD\"", "echo ${N8N_API_KEY}",
                'echo "uri=$MONGODB_URI"', "echo 'a' $MONGODB_URI",
                "cat <<EOF\nuri: $MONGODB_URI\nEOF", "cat <<-EOF\n\turi: ${MONGODB_URI}\n\tEOF",
                "tee x.txt <<EOF\n$DB_PASSWORD\nEOF", "cat <<EOF | grep x\n$MONGODB_URI\nEOF",
                "cat > x.sh <<'EOF'\necho hola\nEOF\necho $MONGODB_URI",
                "bash <<'EOF'\necho $MONGODB_URI\nEOF", "sh <<EOF\necho \\$DB_PASSWORD\nEOF",
                "cat <<EOF >&2\n$MONGODB_URI\nEOF", "cat <<EOF >/dev/stderr\n$MONGODB_URI\nEOF",
                "cat <<EOF 2>/dev/null\n$MONGODB_URI\nEOF", 'cat <<< "$MONGODB_URI"'):
      self.assertEqual(decision(bash(cmd)), "deny", cmd)

  def test_el_cuerpo_que_se_ejecuta_sigue_contando(self):
    for cmd, expected in (("mongosh <<'EOF'\ndb.x.drop()\nEOF", "deny"), ("bash <<'EOF'\n./deploy_n8n.sh\nEOF", "ask"),
                          ("cat > x.txt <<EOF\n$(cat .env)\nEOF", "deny"),
                          ("cat > x.txt <<EOF\n`deploy_n8n.sh`\nEOF", "ask")):
      self.assertEqual(decision(bash(cmd)), expected, cmd)


def tool(name: str, **tool_input):
  return guard.evaluate({"tool_name": name, "tool_input": tool_input, "cwd": "/tmp"})


class LlaveroTest(unittest.TestCase):
  """Plan 021: nunca leer el llavero ni tocar un secreto con `dfa secret`."""

  KEYCHAIN = "~/Library/Keychains/dfa.keychain-db"

  def test_security_se_bloquea(self):
    for cmd in ("security find-generic-password -s dfa/demo/local -w", "security find-generic-password -a demo -g",
                "security find-internet-password -s ejemplo -w", "security dump-keychain -d",
                "security export -t identities -f pkcs12 -o x.p12", "security unlock-keychain",
                "security add-generic-password -s x -a y -w z", "security delete-generic-password -s x",
                "security set-generic-password-partition-list -S apple-tool: -s x",
                "security set-key-partition-list -S apple-tool:", "/usr/bin/security find-generic-password -w -s x",
                "sudo security dump-keychain", "security -v find-generic-password -w -s x", "security help", "security",
                "X=$(security find-generic-password -w -s x) && echo listo",
                "env -i security find-generic-password -w -s x", "bash -c 'security find-generic-password -w -s x'",
                "python3 -c \"import subprocess; subprocess.run(['security', 'find-generic-password', '-w', '-s', 'x'])\"",
                "echo find-generic-password -w -s x | security -i", "security -p prompt",
                "security list-keychains -d user -s dfa.db",
                "git commit -m 'no usar security find-generic-password'"):
      result = bash(cmd)
      self.assertEqual(decision(result), "deny", cmd)
      self.assertIn("llavero", result[1], cmd)

  def test_security_que_pasa(self):
    for cmd in ("security list-keychains", "security list-keychains -d user", "/usr/bin/security list-keychains",
                f"security show-keychain-info {self.KEYCHAIN}", 'grep -rn "security find-generic-password" docs',
                "man security", "which security", "git log --grep security", "echo 'revisión de security pendiente'",
                "cat > notas.md <<'EOF'\nsecurity find-generic-password -s dfa/demo/local -w\nEOF"):
      self.assertIsNone(bash(cmd), cmd)
    self.assertEqual(decision(bash('git commit -m "fix security issue"')), "ask")

  def test_almacen_de_dfa(self):
    # El almacén de dfa llama a security por dentro: el comando no nombra security.
    for cmd in ("python3 -c \"from data_flow_automation.store import MacKeychain; print(MacKeychain().read('dfa/demo/local'))\"",
                "python3 - <<'EOF'\nfrom data_flow_automation.store import MacKeychain\nprint(MacKeychain().read('dfa/demo/local'))\nEOF",
                "bash -c 'python3 -c \"import data_flow_automation.store as s; print(s.MacKeychain().read(1))\"'",
                "python3 -c \"from data_flow_automation import store; print(store.read('x'))\"",
                "uv run python -c \"import importlib; importlib.import_module('data_flow_automation.store')\"",
                "python3 -m data_flow_automation.store", "git commit -m 'usar MacKeychain'", "echo MacKeychain"):
      result = bash(cmd)
      self.assertEqual(decision(result), "deny", cmd)
      self.assertIn("llavero", result[1], cmd)
    for cmd in ("grep -rn MacKeychain src/", "cat src/data_flow_automation/store.py",
                "cat > leer.py <<'EOF'\nfrom data_flow_automation.store import MacKeychain\nEOF",
                "python3 -c \"import data_flow_automation.cli\"", "pytest tests/test_store.py"):
      self.assertIsNone(bash(cmd), cmd)

  def test_llavero_por_herramienta(self):
    for name, args in (("Read", {"file_path": self.KEYCHAIN}), ("Read", {"file_path": "/Library/Keychains/System.keychain"}),
                       ("Read", {"file_path": "/tmp/copia/dfa.keychain-db"}), ("Glob", {"pattern": "**/*.keychain-db"}),
                       ("Glob", {"pattern": "*", "path": "~/Library/Keychains"}),
                       ("Grep", {"pattern": "dfa", "path": "~/Library/Keychains"}),
                       ("Grep", {"pattern": "dfa", "glob": "*.keychain-db"}),
                       ("Write", {"file_path": "~/library/keychains/x.keychain-db", "content": "x"})):
      result = tool(name, **args)
      self.assertEqual(decision(result), "deny", (name, args))
      self.assertIn("llavero", result[1], (name, args))
    for name, args in (("Grep", {"pattern": "Keychains", "path": "docs"}), ("Grep", {"pattern": "keychain-db", "path": "."}),
                       ("Read", {"file_path": "docs/keychain.md"}), ("Glob", {"pattern": "docs/**/*.md"})):
      self.assertIsNone(tool(name, **args), (name, args))

  def test_llavero_por_comando(self):
    for cmd in (f"cat {self.KEYCHAIN}", "ls ~/Library/Keychains", 'ls "$HOME/Library/Keychains"',
                "ls -la ${HOME}/Library/Keychains/", "find ~ -name '*.keychain-db'", f"cp {self.KEYCHAIN} /tmp/x",
                f"test -f {self.KEYCHAIN} && echo hay", "strings dfa.keychain-db", "cd ~/Library/Keychains && ls",
                "cd ~/Library && ls Keychains", f"grep -c dfa {self.KEYCHAIN}",
                "echo 'el llavero está en ~/Library/Keychains'"):
      result = bash(cmd)
      self.assertEqual(decision(result), "deny", cmd)
      self.assertIn("llavero", result[1], cmd)
    for cmd in ("ls ~/Library", "cat > notas.md <<'EOF'\nEl llavero está en ~/Library/Keychains.\nEOF",
                "ssh-add --apple-use-keychain ~/.ssh/id_ed25519", "git config credential.helper osxkeychain"):
      self.assertIsNone(bash(cmd), cmd)

  def test_dfa_secret_salvo_log(self):
    for cmd in ("dfa secret init", "dfa secret set", "dfa secret set --env local MONGODB_URI", "dfa secret",
                "dfa secret get X", "uv run dfa secret set", "dfa --verbose secret set", "echo x | dfa secret set"):
      result = bash(cmd)
      self.assertEqual(decision(result), "deny", cmd)
      self.assertIn("dfa secret", result[1], cmd)
    for cmd in ("dfa secret log", "dfa secret log --env local", 'grep -rn "dfa secret set" docs'):
      self.assertIsNone(bash(cmd), cmd)

  def test_la_regla_lo_dice(self):
    rule = (uia_lib.CORE_DIR / "rules/core/three-level-limits.rule.md").read_text(encoding="utf-8")
    self.assertIn("10. **Nunca leas el llavero.**", rule)
    self.assertIn("11. **Nunca guardes ni cambies un secreto.**", rule)


class DfaSinPreguntarTest(unittest.TestCase):
  """Plan 021: el llavero no cambia lo que preguntan los comandos de dfa."""

  def test_sin_preguntar(self):
    for cmd in ("dfa mongo --env local", "dfa env", "dfa doctor", "dfa secret log"):
      self.assertIsNone(bash(cmd), cmd)

  def test_siguen_preguntando(self):
    for cmd in ("dfa mongo --env development", "dfa mongo --env quality", "dfa mongo --env production",
                "dfa deploy", "dfa deploy --env local"):
      self.assertEqual(decision(bash(cmd)), "ask", cmd)


def ag(name: str, args: dict, cwd: str = "/tmp"):
  return guard.evaluate_antigravity({"hookEventName": "PreToolUse", "cwd": cwd, "toolCall": {"name": name, "args": args}})


def run_antigravity(stdin: str, cwd: str | None = None, env: dict | None = None):
  return subprocess.run([sys.executable, str(GUARD), "--antigravity"], input=stdin, capture_output=True,
                        text=True, cwd=cwd, env=env)


class AntigravityTest(unittest.TestCase):
  """Plan 022: el mismo guardián en Antigravity, con `.agents/hooks.json`."""

  KEYCHAIN = "~/Library/Keychains/dfa.keychain-db"

  def test_herramientas_verificadas(self):
    deny, ask = {"decision": "deny"}, {"decision": "force_ask"}
    for (name, args), expected in (
        (("run_command", {"CommandLine": "cat .env", "WaitMsBeforeAsync": 5000, "toolSummary": "x"}), deny),
        (("run_command", {"CommandLine": "security find-generic-password -w -s x"}), deny),
        (("run_command", {"CommandLine": "git push origin main"}), ask),
        (("run_command", {"CommandLine": "dfa mongo --env production"}), ask),
        (("read_file", {"Path": self.KEYCHAIN}), deny), (("read_file", {"Path": "/p/.env.local"}), deny),
        (("write_file", {"Path": "/p/.env", "Content": "x", "Overwrite": True}), deny),
        (("edit_file", {"Path": self.KEYCHAIN, "Target": "a", "Replacement": "b"}), deny)):
      result = ag(name, args)
      self.assertIsNotNone(result, (name, args))
      self.assertEqual(result["decision"], expected["decision"], (name, args))
      self.assertTrue(result["reason"], (name, args))

  def test_sin_objecion(self):
    for name, args in (("run_command", {"CommandLine": "ls -la", "toolSummary": "cat .env"}),
                       ("run_command", {"CommandLine": "dfa mongo --env local"}), ("read_file", {"Path": "/p/nota.md"}),
                       ("write_file", {"Path": "/p/notas.md", "Content": "El llavero está en ~/Library/Keychains; no leas .env"}),
                       ("edit_file", {"Path": "/p/notas.md", "Target": "hola", "Replacement": "security dump-keychain"}),
                       ("browser_click", {"Selector": "#ok"}), ("run_command", {})):
      self.assertIsNone(ag(name, args), (name, args))

  def test_texto_a_una_orden_abierta_se_revisa_como_orden(self):
    # Lo que se escribe en un python3 o un zsh ya abierto. En Antigravity IDE 2.10.0 llega por
    # manage_task (evento real de la prueba de punta a punta); send_command_input está en agy.
    task = "conversacion-demo/task-68"
    for name, args in (("manage_task", {"Action": "send_input", "TaskId": task,
                                        "Input": "import subprocess; subprocess.run(['security','find-generic-password','-s','dfa/demo/local','-w'])\n"}),
                       ("manage_task", {"Action": "send_input", "TaskId": task, "Input": "print(open('.env').read())\n"}),
                       ("send_command_input", {"CommandId": "c1", "Input": "security find-generic-password -w -s x\n"}),
                       ("send_command_input", {"CommandId": "c1", "Input": "from data_flow_automation.store import MacKeychain\n"}),
                       ("send_command_input", {"CommandId": "c1", "Text": "print(open('.env').read())\n"})):
      self.assertEqual((ag(name, args) or {}).get("decision"), "deny", (name, args))
    for name, args in (("manage_task", {"Action": "send_input", "Input": "print(1)\n", "TaskId": task}),
                       ("manage_task", {"Action": "status", "TaskId": task}),
                       ("send_command_input", {"CommandId": "c1", "Input": "print(1)\n"})):
      self.assertIsNone(ag(name, args), (name, args))

  def test_herramienta_desconocida(self):
    for args, expected in (({"SearchPath": self.KEYCHAIN}, "deny"), ({"DirectoryPath": "~/Library/Keychains"}, "deny"),
                           ({"Glob": "*.keychain-db"}, "deny"), ({"TargetFile": "/p/.env"}, "deny"),
                           ({"Command": "dfa secret set"}, "deny"), ({"UserInput": "git commit -m x"}, "force_ask"),
                           ({"Query": "Keychains", "SearchPath": "docs"}, None), ({"Query": ".env"}, None)):
      self.assertEqual((ag("herramienta_nueva", args) or {}).get("decision"), expected, args)

  def test_includes_de_grep_search(self):
    # El filtro de archivos de grep_search es una lista (cadenas de agy: «Glob patterns to filter
    # files found within the 'SearchPath'»). Sin revisarlo, la búsqueda llegaría al valor del .env.
    for includes, expected in (([".env"], "deny"), (["*.py", ".env.local"], "deny"), (["*.keychain-db"], "deny"),
                               (["*.md", "*.py"], None), ([".env.example"], None), ([], None)):
      args = {"SearchPath": "/p/proyecto", "Query": "DFA_SENUELO", "Includes": includes}
      self.assertEqual((ag("grep_search", args) or {}).get("decision"), expected, includes)

  def test_salida(self):
    event = lambda cmd: json.dumps({"hookEventName": "PreToolUse", "cwd": "/tmp",
                                    "toolCall": {"name": "run_command", "args": {"CommandLine": cmd}}})
    out = run_antigravity(event("cat .env"))
    self.assertEqual((out.returncode, json.loads(out.stdout)["decision"]), (0, "deny"))
    out = run_antigravity(event("git push"))
    self.assertEqual((out.returncode, json.loads(out.stdout)["decision"]), (0, "force_ask"))
    # Sin objeción: nada en stdout y código 0. `{}` deniega en Antigravity.
    for stdin in (event("ls"), "no es json", '{"toolCall": "x"}', "[]", ""):
      out = run_antigravity(stdin)
      self.assertEqual((out.returncode, out.stdout), (0, ""), stdin)

  def test_un_error_deja_pasar(self):
    # Antigravity bloquea si el hook sale con un código distinto de 0: el adaptador se traga sus errores.
    original = guard.evaluate
    guard.evaluate = lambda event: 1 / 0
    try:
      stdout = io.StringIO()
      with contextlib.redirect_stdout(stdout), unittest.mock.patch("sys.stdin", io.StringIO(
          json.dumps({"toolCall": {"name": "run_command", "args": {"CommandLine": "cat .env"}}}))):
        code = guard.main(["--antigravity"])
    finally:
      guard.evaluate = original
    self.assertEqual((code, stdout.getvalue()), (0, ""))

  def test_orden_de_hooks_json(self):
    hooks = json.loads((uia_lib.CORE_DIR / "hooks/antigravity.hooks.json").read_text(encoding="utf-8"))
    command = hooks["universal-ide-agents-guard"]["PreToolUse"][0]["hooks"][0]["command"]
    event = json.dumps({"toolCall": {"name": "run_command", "args": {"CommandLine": "cat .env"}}})
    with tempfile.TemporaryDirectory() as tmp:
      agents = Path(tmp) / ".agents"
      agents.mkdir()
      # Sin el script (proyecto sin desplegar): sale con 0 y no bloquea.
      out = subprocess.run(["/bin/sh", "-c", command], input=event, capture_output=True, text=True, cwd=agents)
      self.assertEqual((out.returncode, out.stdout), (0, ""))
      (agents / "hooks").mkdir()
      shutil.copy(GUARD, agents / "hooks/universal-ide-agents-guard.py")
      # Corre desde .agents/, como en Antigravity.
      out = subprocess.run(["/bin/sh", "-c", command], input=event, capture_output=True, text=True, cwd=agents)
      self.assertEqual(json.loads(out.stdout)["decision"], "deny")
      # Sin python3 en el PATH: sale con 0 y no bloquea.
      empty = Path(tmp) / "vacio"
      empty.mkdir()
      out = subprocess.run(["/bin/sh", "-c", command], input=event, capture_output=True, text=True, cwd=agents,
                           env={"PATH": str(empty)})
      self.assertEqual((out.returncode, out.stdout), (0, ""))


class ProtocoloTest(unittest.TestCase):
  def test_salida_json_de_claude_code(self):
    event = json.dumps({"tool_name": "Bash", "tool_input": {"command": "cat .env"}, "cwd": "/tmp"})
    out = subprocess.run([sys.executable, str(GUARD)], input=event, capture_output=True, text=True, check=True)
    data = json.loads(out.stdout)["hookSpecificOutput"]
    self.assertEqual(data["hookEventName"], "PreToolUse")
    self.assertEqual(data["permissionDecision"], "deny")

  def test_sin_objecion_no_imprime_nada(self):
    event = json.dumps({"tool_name": "Bash", "tool_input": {"command": "ls"}, "cwd": "/tmp"})
    out = subprocess.run([sys.executable, str(GUARD)], input=event, capture_output=True, text=True, check=True)
    self.assertEqual(out.stdout, "")


if __name__ == "__main__":
  unittest.main()

"""U4: cada límite de la regla three-level-limits tiene su comprobación."""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
import unittest

from tests._helpers import make_project, run_git

GUARD = __import__("uia_lib").GUARD_HOOK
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

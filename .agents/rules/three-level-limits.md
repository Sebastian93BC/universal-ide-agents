---
name: three-level-limits
description: Límites del agente en tres niveles (siempre, preguntar primero, nunca). Una restricción y una razón por regla; cada una tiene una comprobación mecánica en el guardián de herramientas.
trigger: always_on
applyTo: "**"
---

# Límites en tres niveles

Cada regla tiene una sola restricción, su razón y cómo se comprueba. El guardián `universal-ide-agents-guard.py` (hook `PreToolUse` de Claude Code, en `.claude/hooks/`, y de Antigravity, en `.agents/hooks/`) aplica las comprobaciones; es una segunda capa, no una frontera de seguridad: la frontera es que el agente no tenga el secreto.

Buscar o leer el nombre de un comando no es ejecutarlo. Para los puntos 2, 3, 4, 9 y 11 y para el programa `security` del punto 10, el guardián no cuenta los tramos que empiezan por `grep`, `rg`, `cat`, `head`, `tail`, `ls`, `find` sin `-exec` ni `-delete`, o `git log|grep|show|diff`. Tampoco cuenta, para ningún punto, el cuerpo de un heredoc que escriben `cat` o `tee`: es texto. Leer un `.env` o un llavero sigue prohibido (puntos 7 y 10).

## Siempre

1. **Trabaja en la rama `local`.** Razón: los ambientes del cliente no son seguros para agentes; en `local` la base es dummy. Comprobación: si existe la rama `local` y la activa es otra, el guardián pide confirmación antes de editar archivos.

## Preguntar primero

2. **Pregunta antes de escribir en una base de un ambiente del cliente.** Razón: es caro de deshacer y afecta datos reales. Comprobación: el guardián pide confirmación para comandos con `--env development|quality|production` y para `mongosh`/`psql` contra un servidor que no sea `localhost`.
3. **Pregunta antes de cualquier despliegue.** Razón: cambia lo que corre en el cliente. Comprobación: el guardián pide confirmación para `dfa deploy`, `deploy_n8n`, `kubectl apply`, `helm upgrade`, `docker push` y `dg deploy`.
4. **Pregunta antes de cualquier commit o push.** Razón: los commits los decide el usuario. Comprobación: el guardián pide confirmación para `git commit` y `git push`.
5. **Pregunta antes de arrancar un contenedor de Docker que no se borra solo.** Razón: al borrar un contenedor arrancado sin `--rm`, sus volúmenes anónimos quedan huérfanos. Haz en su lugar: los contenedores temporales, con `--rm`. Comprobación: el guardián pide confirmación para `docker run` y `docker container run` sin `--rm`.
6. **Pregunta antes de borrar volúmenes de Docker.** Razón: se llevan también los de la herramienta local cuando está apagada. Comprobación: el guardián pide confirmación para `docker volume rm|remove|prune`, `docker system prune --volumes` y `docker compose down -v`.

## Nunca

7. **Nunca leas credenciales.** Razón: un secreto leído ya está fuera de control. Haz en su lugar: de `.env.example` lee solo los nombres. Comprobación: el guardián bloquea la lectura de `.env` y `.env.*` (salvo `.env.example`) por herramienta o por comando.
8. **Nunca imprimas un secreto.** Razón: la salida queda en el historial del IDE. Haz en su lugar: usa los comandos de `dfa`, que usan la credencial sin mostrarla. Comprobación: el guardián bloquea `printenv`, `env` sin argumentos, y `echo`, `printf`, `cat <<EOF` y `cat <<<` que expanden variables con `KEY`, `TOKEN`, `SECRET`, `PASSWORD` o `URI` en el nombre. Nombrar la variable en un texto que no la expande no cuenta: comillas simples, `\$`, un comentario o un heredoc con el delimitador entre comillas (`<<'EOF'`).
9. **Nunca borres una colección o tabla existente.** Razón: no hay vuelta atrás sin respaldo. Haz en su lugar: crea una nueva y migra. Comprobación: el guardián bloquea `drop()`, `dropCollection`, `dropDatabase`, `DROP TABLE|SCHEMA|DATABASE` y `TRUNCATE`.
10. **Nunca leas el llavero.** Razón: con el llavero desbloqueado, el elemento de `local` se lee sin diálogo (decisión T63 de la plantilla). Haz en su lugar: los comandos de `dfa`, que leen el secreto por una tubería sin mostrarlo; para saber si el llavero está, `dfa doctor`. Comprobación: el guardián bloquea el programa `security`, salvo `list-keychains` sin `-s` y `show-keychain-info`; el almacén de `dfa` (`data_flow_automation.store` y `MacKeychain`), que lo llama por dentro; y leer, buscar o listar la carpeta `Keychains` (`~/Library/Keychains`) o un archivo `.keychain` o `.keychain-db`, por herramienta o por comando. Un comando que solo los nombra, como el mensaje de un `git commit -m`, también se bloquea.
11. **Nunca guardes ni cambies un secreto.** Razón: el valor lo escribe la persona; la sesión no debe tenerlo. Haz en su lugar: pide a la persona que ejecute `dfa secret init` o `dfa secret set` en su terminal. Comprobación: el guardián bloquea `dfa secret` con cualquier subcomando salvo `log`, que solo muestra nombres; uno nuevo queda bloqueado hasta que se permita a propósito.

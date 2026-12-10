# Cómo contribuir

Gracias por querer mejorar universal-ide-agents. Esta guía dice cómo preparar el entorno, qué comprobar antes de proponer un cambio y cómo se publica una versión.

## Preparar el entorno

Necesitas git y python3 (3.9 o posterior). Solo se usa la biblioteca estándar: no hay nada que instalar. `make` es opcional y solo guarda atajos.

```bash
git clone https://github.com/Sebastian93BC/universal-ide-agents.git
cd universal-ide-agents
```

## Proponer un cambio

1. Crea una rama desde `main`: `git switch -c feat/<tema>`.
2. Edita en `core/`, que es la fuente. `.agents/`, `.claude/` y `.github/` son copias generadas: no se editan a mano.
   Una skill nueva va en `core/skills/<categoría>/<nombre>/SKILL.md`, y el campo `name` debe ser igual al nombre de la carpeta; si no, el IDE la ignora sin avisar. Añádela a un perfil y a [docs/asset-catalog.md](docs/asset-catalog.md).
3. Genera las copias:

   ```bash
   python3 scripts/validate_and_build.py
   ```

4. Verifica. `make check` comprueba lo mecánico (formato, copias al día, enlaces, que no haya nombres de cliente, correos, tokens ni rutas personales) y corre las pruebas. Lo mismo se ejecuta en cada pull request:

   ```bash
   make check
   ```

5. Anota el cambio en [CHANGELOG.md](CHANGELOG.md), en la sección `Unreleased`.
6. Abre una pull request que diga qué cambia y por qué.

## Contenido público

Este repositorio es público. No incluyas nombres de clientes, datos reales, credenciales ni rutas personales. `make check` lo busca, y el escáner de datos sensibles es `make scan`.

## Mensajes de commit

Se escriben con [Conventional Commits](https://www.conventionalcommits.org/): `feat(core): …`, `fix(deploy): …`, `docs: …`, `test: …`.

## Documentos

Los documentos de `docs/` empiezan con una cabecera de cinco campos: `titulo`, `estado` (`vigente`, `borrador` u `obsoleto`), `revisado`, `para` (`persona`, `agente` o `ambos`) y `etiquetas`, de un vocabulario de diez (`DOC_TAGS` en `scripts/check.py`). `make check` la exige. El `README.md`, el `CHANGELOG.md` y este archivo no la llevan, porque son la portada del repositorio en GitHub. Los agentes, skills y reglas conservan el front matter que pide cada IDE.

## Publicar una versión

1. Pasa la sección `Unreleased` del [CHANGELOG](CHANGELOG.md) a `## X.Y.Z`, con la fecha. El despliegue escribe en el manifiesto de cada proyecto la primera versión que encuentra ahí.
2. Haz el commit y una etiqueta anotada: `git tag -a vX.Y.Z -m "…"`.
3. Súbelos juntos: `git push origin main vX.Y.Z`.

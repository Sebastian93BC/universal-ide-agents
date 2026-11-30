"""Plan 007: los agentes del perfil base no suponen ninguna herramienta de ETL.

Un agente del perfil base no nombra Dagster, dbt, DuckDB, PySpark ni sus comandos.
Lo específico de cada herramienta vive en una skill de su propio perfil, que solo
llega con ese perfil. Un bloque dentro del agente no sirve: se copia igual a todos los
proyectos.
"""

from __future__ import annotations

import re
import unittest

from tests._helpers import quiet  # noqa: F401  (carga scripts/ en sys.path)

import uia_lib  # noqa: E402

TOOL_TERMS = re.compile(
    r"\b(dagster|dbt|duckdb|pyspark|airflow|n8n|dg check|dbt parse|dg dev|dbt run|dg launch)\b", re.IGNORECASE
)


def tool_mentions(text: str) -> list[tuple[int, str]]:
  return [(n, line.strip()) for n, line in enumerate(text.splitlines(), 1) if TOOL_TERMS.search(line)]


def base_profile_agents() -> list[uia_lib.Asset]:
  selection = uia_lib.resolve_profiles(["data-eng-base"])
  assets = uia_lib.inventory()["agent"]
  return [assets[name] for name in sorted(selection.agents)]


class NeutralAgentsTest(unittest.TestCase):
  def test_agents_of_base_profile_name_no_etl_tool(self):
    offenders = {}
    for agent in base_profile_agents():
      hits = tool_mentions(agent.source.read_text(encoding="utf-8"))
      if hits:
        offenders[agent.name] = hits
    self.assertEqual(
        offenders, {},
        "agentes del perfil base que nombran herramientas de ETL",
    )


class DetectorTest(unittest.TestCase):
  def test_detects_tool(self):
    self.assertTrue(tool_mentions("ejecuta dg check defs"))
    self.assertTrue(tool_mentions("usa DuckDB para Parquet"))

  def test_ignores_neutral_text(self):
    self.assertEqual(tool_mentions("ejecuta la verificación que declare el módulo"), [])


if __name__ == "__main__":
  unittest.main()

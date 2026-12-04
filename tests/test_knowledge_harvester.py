"""Plan 018: al cerrar una tarea, la consolidación corrige lo que la tarea vuelve falso.

En la tercera prueba del piloto, la segunda tarea sobre la misma operación añadió su
sección y dejó falsa una línea de la anterior, que su conocimiento no mencionaba. Con la
regla en el cierre del AGENTS.md de la plantilla, la sesión tachó la entrada contradicha
("superado por …") y conservó lo que seguía valiendo. El modo cierre-tarea de
`knowledge-harvester` tiene que hacer lo mismo.
"""

from __future__ import annotations

import re
import unittest

from tests._helpers import quiet  # noqa: F401  (carga scripts/ en sys.path)
import uia_lib


def procedure() -> str:
  text = uia_lib.inventory()["agent"]["knowledge-harvester"].source.read_text(encoding="utf-8")
  match = re.search(r"^### 1\.2 Procedimiento\n(.*?)(?=^### )", text, re.M | re.S)
  return match.group(1) if match else ""


def steps(section: str) -> dict[int, str]:
  return {int(n): body for n, body in re.findall(r"^(\d+)\. (.*?)(?=^\d+\. |\Z)", section, re.M | re.S)}


class CierreTareaReviewsWhatTheTaskMadeFalseTest(unittest.TestCase):
  def test_step_reviews_existing_entries_the_task_touched(self):
    found = [body for body in steps(procedure()).values() if "vuelve falso" in body]
    self.assertEqual(len(found), 1, "falta el paso que revisa lo que la tarea vuelve falso")
    step = found[0]
    self.assertRegex(step, r"aunque el conocimiento de la tarea no la mencione")
    for target in ("operación", "colección", "archivo"):
      self.assertIn(target, step)

  def test_strikes_only_what_stopped_holding(self):
    step = next(body for body in steps(procedure()).values() if "vuelve falso" in body)
    self.assertIn("~~", step)
    self.assertRegex(step, r"[Ss]uperad[oa] por")
    self.assertRegex(step, r"[Cc]onserva lo que sigue valiendo")
    self.assertRegex(step, r"[Nn]unca la borres")

  def test_step_comes_after_contrast_and_before_origin(self):
    numbered = steps(procedure())
    contrast = next(n for n, body in numbered.items() if body.startswith("Contrasta"))
    review = next(n for n, body in numbered.items() if "vuelve falso" in body)
    origin = next(n for n, body in numbered.items() if "origen" in body)
    self.assertEqual((contrast + 1, review + 1), (review, origin))


if __name__ == "__main__":
  unittest.main()

"""Plan 024: los documentos para personas llevan la cabecera de cinco campos y `make check` la exige."""

from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

from tests._helpers import quiet  # noqa: F401  (carga scripts/ en sys.path)

import check

ROOT = Path(__file__).resolve().parent.parent


class DocHeadersTest(unittest.TestCase):
  def setUp(self) -> None:
    self.root = Path(tempfile.mkdtemp(prefix="uia-docs-"))
    self.addCleanup(shutil.rmtree, self.root, True)
    (self.root / "docs").mkdir()
    self.good = (ROOT / "docs/usage-guide.md").read_text(encoding="utf-8")
    (self.root / "docs/a.md").write_text(self.good, encoding="utf-8")

  def test_the_repository_passes(self) -> None:
    self.assertEqual(check.check_doc_headers(), [])
    self.assertGreaterEqual(len(check.people_docs(ROOT)), 6)

  def test_a_document_without_header_fails(self) -> None:
    (self.root / "docs/b.md").write_text("# Sin cabecera\n", encoding="utf-8")
    self.assertEqual(check.check_doc_headers(self.root), ["docs/b.md: sin cabecera (bloque --- al principio)"])

  def test_a_tag_outside_the_vocabulary_fails(self) -> None:
    (self.root / "docs/a.md").write_text(self.good.replace("[instalacion, mantenimiento]", "[instalacion, varios]"), encoding="utf-8")
    self.assertEqual(check.check_doc_headers(self.root), ["docs/a.md: etiqueta fuera del vocabulario: varios"])

  def test_a_wrong_state_or_audience_fails(self) -> None:
    (self.root / "docs/a.md").write_text(self.good.replace("estado: vigente", "estado: listo").replace("para: persona", "para: todos"), encoding="utf-8")
    problems = check.check_doc_headers(self.root)
    self.assertEqual(len(problems), 2)
    self.assertIn("estado", problems[0])
    self.assertIn("para", problems[1])


if __name__ == "__main__":
  unittest.main()

"""Plan 015, decisión 2: la regla de MongoDB se separa.

- `mongodb-bson-and-merge-invariants` se queda con BSON, `$merge` y centavos. Su punto de
  `$merge` remite a `traceability-metadata.md` de la plantilla (T47: ni "merge" ni "replace").
- Sharding y CSFLE pasan a `mongodb-sharding-and-csfle-invariants`, que sigue en los perfiles
  genéricos de datos.
"""

from __future__ import annotations

import re
import unittest

from tests._helpers import quiet  # noqa: F401  (carga scripts/ en sys.path)
import uia_lib


def rule_text(name: str) -> str:
  rule = uia_lib.inventory()["rule"].get(name)
  return rule.source.read_text(encoding="utf-8") if rule else ""


def numbered_item(text: str, number: int) -> str:
  match = re.search(rf"^{number}\. (.*?)(?=^\d+\. |\n\n|\Z)", text, re.M | re.S)
  return match.group(1) if match else ""


class MongoRulesTest(unittest.TestCase):
  def test_bson_rule_without_sharding_or_csfle(self):
    # Los puntos numerados no tratan sharding ni CSFLE; solo una línea final remite a la otra regla.
    text = rule_text("mongodb-bson-and-merge-invariants")
    self.assertTrue(text)
    self.assertFalse(numbered_item(text, 5), "la regla sigue teniendo un punto 5")
    items = "".join(numbered_item(text, n) for n in range(1, 5))
    for word in ("CSFLE", "crypt_shared", "shard", "Sharding"):
      self.assertNotIn(word, items)
    self.assertIn("mongodb-sharding-and-csfle-invariants", text)

  def test_merge_item_defers_to_traceability_standard(self):
    item = numbered_item(rule_text("mongodb-bson-and-merge-invariants"), 3)
    self.assertIn("traceability-metadata.md", item)
    self.assertIn('"replace"', item)
    self.assertIn('"merge"', item)
    self.assertRegex(item, r"[Nn]unca `whenMatched: \"merge\"` ni `\"replace\"`")

  def test_sharding_and_csfle_rule(self):
    text = rule_text("mongodb-sharding-and-csfle-invariants")
    self.assertIn("SHARDING_FILTER", text)
    self.assertIn("31127", text)
    self.assertIn("9710000", text)
    self.assertIn("17217", text)
    self.assertIn("mongodb-sharding-and-csfle-invariants", uia_lib.resolve_profiles(["data-eng-base"]).rules)


if __name__ == "__main__":
  unittest.main()

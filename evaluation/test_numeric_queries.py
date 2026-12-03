"""Regression checks for measurements entered through the buyer search."""
import unittest
from pathlib import Path

from bazario.search import SearchIndex


class NumericQueryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = SearchIndex(Path(__file__).resolve().parents[1] / "data")

    def test_fractional_sizes_remain_exact(self):
        for query, expected in (
            ("Nike sneakers EU 42.5", "EU 42.5"),
            ("BMW wipers 450.5mm", "450.5 mm"),
            ("BMW battery 60,5 Ah", "60.5 Ah"),
        ):
            with self.subTest(query=query):
                result = self.index.search(query)
                self.assertEqual([item["value"] for item in result["constraints"]], [expected])
                self.assertEqual(result["pilot"]["count"], 0)

    def test_equivalent_quantities_return_the_same_items(self):
        for query, variants in (
            ("Samsung power bank 10000 mAh", ("10,000 mAh", "10 000 mAh", "10,000-mAh")),
            ("BMW X5 wipers 450 mm", ("450.0 mm", "450-mm")),
            ("Nike sneakers EU 42", ("42.0", "EU-42")),
        ):
            with self.subTest(query=query):
                start = query.rsplit(" ", 2)[0]
                reference = self.index.search(query)
                self.assertGreater(reference["pilot"]["count"], 0)
                for variant in variants:
                    result = self.index.search(f"{start} {variant}")
                    self.assertEqual(result["pilot"]["count"], reference["pilot"]["count"])
                    self.assertEqual(result["constraints"], reference["constraints"])
                    self.assertEqual([item["sku"] for item in result["pilot"]["items"]],
                                     [item["sku"] for item in reference["pilot"]["items"]])

    def test_other_shoe_scales_do_not_become_eu_sizes(self):
        for query in ("Nike sneakers US 42", "Nike U.K. women’s 8.5", "Nike sneakers 42 UK"):
            with self.subTest(query=query):
                result = self.index.search(query)
                self.assertEqual(result["pilot"]["count"], 0)
                self.assertEqual(result["reason"], "unsupported_shoe_scale")
                self.assertEqual(result["constraints"], [])

    def test_unsupported_measurements_do_not_broaden(self):
        for query in (
            "Samsung charger 65W 220V", "Samsung laptop 999 GB", "Nike sneakers 42½",
            "Nike shoes 42 tablets", "BMW wipers 18 inches", "Samsung charger 10–20 W",
        ):
            with self.subTest(query=query):
                result = self.index.search(query)
                self.assertEqual(result["pilot"]["count"], 0)
                self.assertEqual(result["reason"], "unsupported_measurement")


if __name__ == "__main__":
    unittest.main()

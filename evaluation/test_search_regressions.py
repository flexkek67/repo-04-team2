"""Buyer queries that previously lost a product type or compatibility condition."""

import unittest
from pathlib import Path

from bazario.search import SearchIndex


class SearchRegressions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = SearchIndex(Path(__file__).resolve().parents[1] / "data")

    def test_shirts_keep_their_family_and_size(self):
        for query, size in [("Nike shirt size XXL", "XXL"), ("shirts XL", "XL")]:
            with self.subTest(query=query):
                result = self.index.search(query)
                self.assertTrue(result["pilot"]["items"])
                for item in result["pilot"]["items"]:
                    self.assertIn(item["sku"], self.index.groups["tshirts"])
                    self.assertEqual(self.index.listings[item["sku"]].confirmed["size"][0], size)

    def test_bluetooth_alternatives_have_wireless_evidence(self):
        result = self.index.search("Sony Bluetooth headphones")
        self.assertTrue(result["related_notice"])
        self.assertTrue(result["pilot"]["items"])
        for item in result["pilot"]["items"]:
            self.assertIn(item["sku"], self.index.groups["audio"])
            self.assertEqual(item["evidence"][0]["value"], "wireless")

    def test_bed_linen_is_a_product_type(self):
        bedding = self.index.search("IKEA bedding king")
        linen = self.index.search("IKEA bed linen king")
        self.assertTrue(bedding["pilot"]["items"])
        self.assertEqual(bedding["pilot"], linen["pilot"])
        self.assertEqual(linen["constraints"], [{"label": "Bed size", "value": "king"}])

    def test_known_device_and_vehicle_models(self):
        cases = self.index.search("case for Nova X2")
        self.assertTrue(cases["pilot"]["items"])
        for item in cases["pilot"]["items"]:
            self.assertIn(item["sku"], self.index.groups["phone_cases"])
            self.assertEqual(self.index.listings[item["sku"]].confirmed["model"][0], "Nova X2")
        tyres = self.index.search("tyres for Astra-K")
        self.assertEqual(tyres["constraints"], [{"label": "Vehicle fit", "value": "Astra-K"}])
        self.assertEqual(tyres["pilot"]["count"], 0)
        self.assertTrue(self.index.search("Skoda tires")["pilot"]["items"])

    def test_gift_wording_does_not_hide_a_verified_article(self):
        query = "building blocks 300 pcs 3+ BR-397629"
        exact = self.index.search(query)
        self.assertEqual(exact["pilot"]["count"], 1)
        gift = self.index.search(query + " for a gift")
        self.assertEqual(gift["pilot"]["count"], 1)
        self.assertEqual(gift["pilot"]["items"][0]["sku"], exact["pilot"]["items"][0]["sku"])
        self.assertEqual(gift["constraints"], exact["constraints"])
        wrong = self.index.search(query.replace("300", "999") + " for a gift")
        self.assertEqual(wrong["pilot"]["count"], 0)

    def test_suggested_correction_preserves_the_rest_of_the_query(self):
        failure = self.index.search("kessa boots K E 424077")
        self.assertEqual(failure["reason"], "unsupported_format")
        fixed = self.index.search(failure["suggested_query"])
        self.assertEqual([item["sku"] for item in fixed["pilot"]["items"]], ["K040131"])
        conflict = self.index.search("kessa boots EU 42 K E 424077")
        self.assertEqual(self.index.search(conflict["suggested_query"])["pilot"]["count"], 0)

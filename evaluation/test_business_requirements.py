"""Verify business gates, latency budgets, Demo Day scenarios, and server fallbacks."""

import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from time import perf_counter

from bazario.demo import SCENARIOS
from bazario.search import SearchIndex
from bazario.server import Handler, PAGES, ReviewQueue

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
EVALUATION = ROOT / "evaluation"


class BusinessRequirementTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = SearchIndex(DATA)
        cls.references = {
            row["sku"]: row
            for row in json.loads((DATA / "reference-products.json").read_text(encoding="utf-8"))
        }

    def test_catalog_scope_matches_case_snapshot_without_new_seller_obligations(self):
        self.assertEqual(len(self.index.listings), 73_918)
        self.assertEqual(len(self.index.scope), 27_006)
        self.assertEqual(len(self.index.categories), 6)
        # Listings without structured size/fit attributes remain searchable via title evidence.
        result = self.index.search("stelo winter tyres 205/55/r 16")
        by_sku = {item["sku"]: item for item in result["pilot"]["items"]}
        self.assertIn("K017354", by_sku)
        self.assertNotIn("tyre_size", self.index.listings["K017354"].attributes)
        self.assertEqual(
            by_sku["K017354"]["evidence"],
            [{"label": "Tyre size", "value": "205/55 R16", "source": "Listing title"}],
        )

    def test_zero_wrong_hard_matches_and_retrieval_gates_on_frozen_benchmarks(self):
        defense = json.loads((EVALUATION / "defense-results.json").read_text(encoding="utf-8"))
        stats = defense["stats"]
        self.assertEqual(stats["holdout_incompatible"]["pilot"], 0)
        self.assertEqual(stats["improved_slots_flagged"], 0)
        self.assertGreater(
            stats["holdout_compatible"]["pilot"],
            stats["holdout_compatible"]["baseline"],
        )
        self.assertGreater(
            stats["replay_coverage"]["pilot"],
            stats["replay_coverage"]["baseline"],
        )

        engineering = json.loads((EVALUATION / "results.json").read_text(encoding="utf-8"))
        self.assertTrue(engineering["fixed_offer_gate_passed"])
        self.assertEqual(engineering["summary"]["pilot"]["incompatible_offers_shown"], 0)

    def test_compatible_baseline_order_preserved_to_protect_seller_relevance(self):
        result = self.index.search("arvin jacket black XL")
        pilot_skus = [item["sku"] for item in result["pilot"]["items"]]
        baseline_compatible = [
            item["sku"] for item in result["baseline"]["items"] if item["sku"] in set(pilot_skus)
        ]
        self.assertEqual(pilot_skus[:len(baseline_compatible)], baseline_compatible)
        self.assertGreater(result["suppressed_conflicts"], 0)

    def test_lookup_latency_fits_inside_parallel_40ms_timeout_budget(self):
        inputs = json.loads((EVALUATION / "defense-inputs.json").read_text(encoding="utf-8"))
        queries = [row["query"] for row in inputs["holdout"]] + [
            row["query"] for row in inputs["replay"]
        ]
        durations_ms = []
        for query in queries:
            started = perf_counter()
            self.index.search(query)
            durations_ms.append((perf_counter() - started) * 1000)
        durations_ms.sort()
        p95_ms = durations_ms[int(0.95 * (len(durations_ms) - 1))]
        self.assertLessEqual(p95_ms, 10.0)
        self.assertLessEqual(max(durations_ms), 40.0)

    def test_demo_day_scenarios_and_http_review_queue_fallback(self):
        self.assertEqual([item["id"] for item in SCENARIOS], ["typical", "hard", "failure"])
        with tempfile.TemporaryDirectory() as tmp:
            queue = ReviewQueue(Path(tmp) / "review.sqlite3")
            server = ThreadingHTTPServer(
                ("127.0.0.1", 0),
                partial(Handler, index=self.index, queue=queue, references=self.references),
            )
            base_url = f"http://127.0.0.1:{server.server_port}"
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                for route in PAGES:
                    with urllib.request.urlopen(base_url + route) as response:
                        self.assertEqual(response.status, 200)

                def post_search(query, offset=0):
                    payload = json.dumps({"query": query, "offset": offset}).encode("utf-8")
                    req = urllib.request.Request(
                        base_url + "/api/search",
                        data=payload,
                        headers={"Content-Type": "application/json"},
                        method="POST",
                    )
                    with urllib.request.urlopen(req) as response:
                        self.assertEqual(response.status, 200)
                        return json.loads(response.read().decode("utf-8"))

                typical = post_search("arvin jacket black XL")
                self.assertEqual(typical["pilot"]["count"], 4)
                self.assertEqual(typical["baseline"]["count"], 6)

                hard = post_search("stelo winter tyres 205/55/r 16")
                self.assertEqual(hard["pilot"]["count"], 34)
                self.assertEqual(hard["baseline"]["count"], 0)
                self.assertEqual(hard["suppressed_conflicts"], 5)

                failure = post_search("kessa boots K E 424077")
                self.assertEqual(failure["pilot"]["count"], 0)
                self.assertEqual(failure["reason"], "unsupported_format")
                self.assertEqual(failure["review_id"], "BZ-0001")
                self.assertEqual(failure["suggested_query"], "kessa boots KE-424077")

                recovered = post_search(failure["suggested_query"])
                self.assertEqual([item["sku"] for item in recovered["pilot"]["items"]], ["K040131"])

                # Graceful degradation if the local SQLite review queue is unavailable.
                queue.path = Path("/dev/null/unavailable/review.sqlite3")
                degraded = post_search("kessa boots K E 424077")
                self.assertTrue(degraded["review_error"])
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen(base_url + "/api/review")
                self.assertEqual(ctx.exception.code, 503)
                ctx.exception.close()
            finally:
                server.shutdown()
                server.server_close()


if __name__ == "__main__":
    unittest.main()

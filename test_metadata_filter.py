import importlib.metadata
import json
import unittest
from unittest.mock import patch

from qdrant_client import QdrantClient
from metadata_filter import MetadataIndex, POINTS


class MetadataContract(unittest.TestCase):
    def setUp(self):
        # Local mode must never construct an HTTP client, even without a socket call.
        self.http = patch("httpx.Client", side_effect=AssertionError("HTTP client forbidden"))
        self.http.start()
        self.addCleanup(self.http.stop)

    def test_package_origin(self):
        dist = importlib.metadata.distribution("qdrant-client")
        self.assertEqual(dist.version, "1.17.0")
        origin = json.loads(dist.read_text("direct_url.json"))
        self.assertTrue(origin["url"].endswith("/upstream/qdrant-client"))
        self.assertNotIn("fastembed", {d.metadata["Name"] for d in importlib.metadata.distributions()})
        print("installed qdrant-client 1.17.0 origin:", origin["url"])

    def test_exact_teams_and_repeated_order(self):
        with MetadataIndex() as index:
            for _ in range(3):
                self.assertEqual(index.query("red"), [1, 3])
                self.assertEqual(index.query("blue"), [2])
                self.assertEqual(index.query("green"), [])

    def test_invalid_team_never_queries(self):
        with MetadataIndex() as index, patch.object(index.client, "query_points") as query:
            for team in (None, "", "unknown", "RED", 1, [], {}):
                with self.subTest(team=team), self.assertRaises(ValueError):
                    index.query(team)
            query.assert_not_called()

    def test_bad_vectors_never_query_or_mutate(self):
        for vector in ([], [1], [1, 2, 3], [float("nan"), 1],
                       [float("inf"), 1], [0, 0], [True, 1], ["1", 0], None):
            with self.subTest(vector=vector):
                with patch("metadata_filter.QdrantClient") as client:
                    with self.assertRaises(ValueError):
                        MetadataIndex((*POINTS, (4, vector, "red")))
                    client.assert_not_called()
                with MetadataIndex() as index, patch.object(index.client, "query_points") as query:
                    with self.assertRaises(ValueError):
                        index.query("red", vector)
                    query.assert_not_called()

    def test_bad_insert_team_never_mutates(self):
        with patch("metadata_filter.QdrantClient") as client:
            with self.assertRaises(ValueError):
                MetadataIndex((*POINTS, (4, [1, 0], "unknown")))
            client.assert_not_called()

    def test_no_ties_and_filter_mutant_is_killed(self):
        with MetadataIndex() as index:
            original = index.client.query_points
            response = original("synthetic", query=[1.0, 0.0], limit=3)
            self.assertEqual([p.id for p in response.points], [1, 2, 3])
            scores = [p.score for p in response.points]
            self.assertTrue(all(a > b for a, b in zip(scores, scores[1:])))

            def remove_filter(*args, **kwargs):
                kwargs.pop("query_filter", None)
                return original(*args, **kwargs)

            with patch.object(index.client, "query_points", side_effect=remove_filter):
                # The same red oracle must reject the intentionally broken integration.
                with self.assertRaises(AssertionError):
                    self.assertEqual(index.query("red"), [1, 3])

    def test_cleanup_on_creation_and_query_error(self):
        with patch("metadata_filter.QdrantClient") as factory:
            factory.return_value.upsert.side_effect = RuntimeError("synthetic failure")
            with self.assertRaises(RuntimeError):
                MetadataIndex()
            factory.return_value.close.assert_called_once()
        with patch.object(QdrantClient, "close", autospec=True) as close:
            with self.assertRaises(ValueError):
                with MetadataIndex() as index:
                    index.query("unknown")
            close.assert_called_once()
        with self.assertRaises(RuntimeError):
            with MetadataIndex() as index:
                self.assertFalse(index.client._client.persistent)
                raise RuntimeError("synthetic consumer failure")
        self.assertTrue(index.client._client.closed)

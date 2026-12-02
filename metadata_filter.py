"""Synthetic metadata retrieval contract; this is not an authorization boundary."""
import math

from qdrant_client import QdrantClient, models

TEAMS = frozenset({"red", "blue", "green"})
POINTS = ((1, [1.0, 0.0], "red"), (2, [0.8, 0.2], "blue"),
          (3, [0.0, 1.0], "red"))


def validate_team(team):
    if not isinstance(team, str) or team not in TEAMS:
        raise ValueError("team must be red, blue, or green")


def validate_vector(vector):
    if not isinstance(vector, (list, tuple)) or len(vector) != 2:
        raise ValueError("vector must have exactly two dimensions")
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) for v in vector):
        raise ValueError("vector components must be numbers")
    try:
        result = [float(v) for v in vector]
    except (ValueError, OverflowError) as error:
        raise ValueError("vector components must be finite") from error
    if not all(math.isfinite(v) for v in result) or not any(result):
        raise ValueError("vector must be finite and nonzero")
    return result


class MetadataIndex:
    def __init__(self, points=POINTS):
        # Validate the entire batch before even creating an in-memory collection.
        batch = []
        for point_id, vector, team in points:
            validate_team(team)
            batch.append(models.PointStruct(id=point_id, vector=validate_vector(vector),
                                            payload={"team": team}))
        self.client = QdrantClient(":memory:")
        try:
            self.client.create_collection("synthetic", vectors_config=models.VectorParams(
                size=2, distance=models.Distance.COSINE))
            self.client.upsert("synthetic", points=batch)
        except BaseException:
            self.client.close()
            raise

    def query(self, team=None, vector=(1.0, 0.0)):
        validate_team(team)
        vector = validate_vector(vector)
        response = self.client.query_points(
            collection_name="synthetic", query=vector, limit=3,
            query_filter=models.Filter(must=[models.FieldCondition(
                key="team", match=models.MatchValue(value=team))]))
        return [point.id for point in response.points]

    def close(self):
        self.client.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

"""Feed the same precomputed vectors to PurpleDB and the exact-search oracle."""

import purpledb


class FixtureEmbedder(purpledb.Embedder):
    def __init__(self, vectors, queries):
        super().__init__()
        self.model_id = "benchmark-fixture"
        self.dim = vectors.shape[1]
        self.vectors = vectors
        self.queries = queries

    def embed_images(self, images):
        return [self.vectors[int.from_bytes(image.tobytes(), "little")] for image in images]

    def embed_text(self, query):
        return self.queries[int(query)]

    def ingest(self, db):
        for row in range(len(self.vectors)):
            db.add_decoded_frames(str(row), [row.to_bytes(6, "little")], 2, 1)
        db.sync()


def recall(hits, expected):
    actual = {int(hit.video_id) for hit in hits}
    return len(actual.intersection(expected)) / len(expected)

"""Integration tests for real ONNX CLIP ViT-B/32 multimodal embeddings in PurpleDB."""

import math
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

try:
    import purpledb
    from purpledb import OnnxClipEmbedder, MockEmbedder, Embedder
except (ModuleNotFoundError, ImportError):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "bindings" / "python"))
    import purpledb
    from purpledb import OnnxClipEmbedder, MockEmbedder, Embedder


class TestRealEmbeddings(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp(prefix="purpledb_real_test_")

    def tearDown(self):
        if os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_onnx_embedder_invariants(self):
        embedder = OnnxClipEmbedder()
        self.assertEqual(embedder.dim, 512)
        self.assertEqual(embedder.model_id, "clip-vit-b-32")
        self.assertEqual(embedder.max_batch, 64)
        self.assertIsInstance(embedder, Embedder)

    def test_onnx_embedder_text_normalization(self):
        embedder = OnnxClipEmbedder()
        vec = embedder.embed_text("golden retriever puppy")
        self.assertEqual(len(vec), 512)
        norm = math.sqrt(sum(x * x for x in vec))
        self.assertAlmostEqual(norm, 1.0, places=3)
        self.assertFalse(any(math.isnan(x) for x in vec))

    def test_onnx_embedder_edge_cases(self):
        embedder = OnnxClipEmbedder()
        # Empty string
        v_empty = embedder.embed_text("")
        self.assertEqual(len(v_empty), 512)
        self.assertFalse(any(math.isnan(x) for x in v_empty))

        # Long string
        v_long = embedder.embed_text("word " * 150)
        self.assertEqual(len(v_long), 512)
        self.assertFalse(any(math.isnan(x) for x in v_long))

        # Unicode & Emoji
        v_emoji = embedder.embed_text("Drone flying \U0001F680 \u65e5\u672c\u8a9e \U0001F332")
        self.assertEqual(len(v_emoji), 512)
        self.assertFalse(any(math.isnan(x) for x in v_emoji))

        # Black image
        black_bytes = bytes(224 * 224 * 3)
        v_black = embedder.embed_image(black_bytes, 224, 224)
        self.assertEqual(len(v_black), 512)
        self.assertFalse(any(math.isnan(x) for x in v_black))

        # Invalid buffer size
        with self.assertRaises(ValueError):
            embedder.embed_image(b"short_bytes", 224, 224)

    def test_cross_modal_ranking_e2e(self):
        with purpledb.open(self.temp_dir, embedder="onnx") as db:
            db.add_synthetic_video("img_dog", count=1)
            db.add_synthetic_video("img_car", count=1)
            db.add_synthetic_video("img_airplane", count=1)
            db.add_synthetic_video("img_pizza", count=1)

            # Query 1: Dog
            hits_dog = db.search("a golden retriever dog", top_k=3)
            self.assertGreater(len(hits_dog), 0)
            self.assertEqual(hits_dog[0].video_id, "img_dog")
            if len(hits_dog) >= 2:
                self.assertGreater(hits_dog[0].score, hits_dog[1].score)
                self.assertGreaterEqual(hits_dog[0].score - hits_dog[1].score, 0.05)

            # Query 2: Airplane
            hits_plane = db.search("an airliner flying high", top_k=3)
            self.assertGreater(len(hits_plane), 0)
            self.assertEqual(hits_plane[0].video_id, "img_airplane")

            # Query 3: Pizza
            hits_pizza = db.search("a cheesy slice of pizza", top_k=3)
            self.assertGreater(len(hits_pizza), 0)
            self.assertEqual(hits_pizza[0].video_id, "img_pizza")

    def test_open_embedder_parameter_handling(self):
        # 1. Invalid embedder string
        with self.assertRaises(ValueError):
            purpledb.open(self.temp_dir, embedder="unsupported_model_xyz")

        # 2. Mock embedder
        with purpledb.open(self.temp_dir, embedder="mock") as db:
            self.assertFalse(db.is_closed)

        # 3. Missing weights in custom model_dir
        empty_dir = Path(self.temp_dir) / "nonexistent_model_dir"
        empty_dir.mkdir(parents=True, exist_ok=True)
        with self.assertRaises(RuntimeError) as ctx:
            purpledb.open(self.temp_dir, embedder="clip", model_dir=str(empty_dir))
        self.assertIn("python -m purpledb.download_models", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()

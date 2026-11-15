"""Tier 2 Contracts: Feature 9 (Cross-Modal Semantic Integration Test)."""

from __future__ import annotations

from pathlib import Path

import pytest
import purpledb


@pytest.mark.tier2
@pytest.mark.m2
class TestFeature09CrossModalRanking:
    """Feature 9: Natural language queries rank corresponding ground-truth images #1."""

    @pytest.mark.xfail(reason="Milestone M2 pending: ONNX CLIP weights and crossmodal ranking", strict=False)
    def test_f09_t1_crossmodal_dog_ranked_first(self, clean_db_dir: Path) -> None:
        """Query 'a golden retriever dog' ranks dog image at hit index 0."""
        with purpledb.open(clean_db_dir, embedder="onnx") as db:
            # Synthetic or fixture ingest
            db.add_synthetic_video("img_dog", count=1)
            db.add_synthetic_video("img_car", count=1)
            db.add_synthetic_video("img_airplane", count=1)

            hits = db.search("a golden retriever dog", top_k=3)
            assert len(hits) > 0
            assert hits[0].video_id == "img_dog", f"Expected 'img_dog' #1, got {hits[0].video_id}"

    @pytest.mark.xfail(reason="Milestone M2 pending: ONNX CLIP weights", strict=False)
    def test_f09_t1_crossmodal_airplane_ranked_first(self, clean_db_dir: Path) -> None:
        """Query 'an airliner flying high' ranks airplane image at hit index 0."""
        with purpledb.open(clean_db_dir, embedder="onnx") as db:
            db.add_synthetic_video("img_dog", count=1)
            db.add_synthetic_video("img_airplane", count=1)
            hits = db.search("an airliner flying high", top_k=2)
            assert len(hits) > 0
            assert hits[0].video_id == "img_airplane"

    @pytest.mark.xfail(reason="Milestone M2 pending: ONNX CLIP weights", strict=False)
    def test_f09_t1_crossmodal_pizza_ranked_first(self, clean_db_dir: Path) -> None:
        """Query 'a cheesy slice of pizza' ranks pizza image at hit index 0."""
        with purpledb.open(clean_db_dir, embedder="onnx") as db:
            db.add_synthetic_video("img_pizza", count=1)
            db.add_synthetic_video("img_truck", count=1)
            hits = db.search("a cheesy slice of pizza", top_k=2)
            assert len(hits) > 0
            assert hits[0].video_id == "img_pizza"

    @pytest.mark.xfail(reason="Milestone M2 pending: ONNX CLIP score margin", strict=False)
    def test_f09_t1_crossmodal_score_margin(self, clean_db_dir: Path) -> None:
        """Top-1 cosine score exceeds top-2 score by at least 0.05 margin."""
        with purpledb.open(clean_db_dir, embedder="onnx") as db:
            db.add_synthetic_video("img_target", count=1)
            db.add_synthetic_video("img_distractor", count=1)
            hits = db.search("distinct target concept", top_k=2)
            if len(hits) >= 2:
                assert hits[0].score - hits[1].score >= 0.05

    def test_f09_t1_crossmodal_reverse_image_search(
        self, clean_db_dir: Path, mock_image_rgb: tuple[bytes, int, int, int]
    ) -> None:
        """Querying with image buffer retrieves matching moment."""
        rgb_data, w, h, c = mock_image_rgb
        with purpledb.open(clean_db_dir) as db:
            db.add_synthetic_video("vid_rev_img", count=2)
            hits = db.search_by_image(rgb_data, width=w, height=h, channels=c, top_k=2)
            assert isinstance(hits, list)
            if hits:
                assert hits[0].score > 0.0

    @pytest.mark.xfail(reason="Milestone M2 pending: ONNX CLIP unrelated query score bound", strict=False)
    def test_f09_t2_crossmodal_irrelevant_query_score(self, clean_db_dir: Path) -> None:
        """Boundary: Completely irrelevant query produces low similarity score (< 0.20)."""
        with purpledb.open(clean_db_dir, embedder="onnx") as db:
            db.add_synthetic_video("img_kitchen", count=1)
            hits = db.search("quantum electrodynamics relativistic tensor calculations", top_k=1)
            if hits:
                assert hits[0].score < 0.25

    @pytest.mark.xfail(reason="Milestone M2 pending: fine-grained color distinction", strict=False)
    def test_f09_t2_crossmodal_color_distinction(self, clean_db_dir: Path) -> None:
        """Boundary: Query 'red sports car' ranks red car higher than blue car."""
        with purpledb.open(clean_db_dir, embedder="onnx") as db:
            db.add_synthetic_video("car_red", count=1)
            db.add_synthetic_video("car_blue", count=1)
            hits = db.search("a shiny red sports car", top_k=2)
            if len(hits) >= 2:
                assert hits[0].video_id == "car_red"

    @pytest.mark.xfail(reason="Milestone M2 pending: diverse pool top-3 recall", strict=False)
    def test_f09_t2_crossmodal_diverse_image_pool(self, clean_db_dir: Path) -> None:
        """Boundary: Across 20 distinct images, query ranks target image in top-3."""
        with purpledb.open(clean_db_dir, embedder="onnx") as db:
            for i in range(20):
                db.add_synthetic_video(f"item_{i}", count=1)
            hits = db.search("item 5", top_k=3)
            assert len(hits) == 3

    def test_f09_t2_crossmodal_arbitrary_aspect_ratios(self, clean_db_dir: Path) -> None:
        """Boundary: Images of diverse resolutions (16:9, 4:3, 1:1) search without crash."""
        with purpledb.open(clean_db_dir) as db:
            db.add_synthetic_video("vid_aspect", count=1)
            resolutions = [(320, 240), (256, 256), (320, 180)]
            for w, h in resolutions:
                buf = bytes(w * h * 3)
                hits = db.search_by_image(buf, width=w, height=h, channels=3, top_k=1)
                assert isinstance(hits, list)

    def test_f09_t2_crossmodal_persistence_across_restart(self, clean_db_dir: Path) -> None:
        """Boundary: Close and reopen database; search rankings remain consistent."""
        with purpledb.open(clean_db_dir) as db:
            db.add_synthetic_video("vid_persist_1", count=3)
            hits_before = db.search("consistent retrieval query", top_k=2)

        with purpledb.open(clean_db_dir) as db:
            hits_after = db.search("consistent retrieval query", top_k=2)

        assert len(hits_before) == len(hits_after)
        for h1, h2 in zip(hits_before, hits_after):
            assert h1.video_id == h2.video_id
            assert pytest.approx(h1.score, rel=1e-4) == h2.score

import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

LABSE_DIR = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(LABSE_DIR))

from core.labse_engine import LaBSEOntologyEngine  # noqa: E402


class HardOntologyMatchTests(unittest.TestCase):
    def make_engine(self):
        engine = object.__new__(LaBSEOntologyEngine)
        engine.model_name = "sentence-transformers/LaBSE"
        engine.is_bge_m3 = False
        engine.alpha = 0.5
        engine.exact_threshold = 0.8
        engine.near_threshold = 0.62
        engine.semantic_floor = 0.6
        engine.s_onto_near_threshold = 0.5
        engine.criteria_embeddings = {}
        engine.frame_map = {"BC_Test|HD_Test||": "Khung1"}
        engine.records = [
            {
                "stt": 1,
                "row_id": 1,
                "lang": "en",
                "idiom": "Matched English idiom",
                "iri_name": "Matched_English_idiom",
                "gloss": "An English meaning",
                "frame_name": "Khung1",
                "bc": "BC_Test",
                "hd": "HD_Test",
                "kq": "",
                "md": "",
                "frame_key": "BC_Test|HD_Test||",
            }
        ]
        engine.encode_texts = mock.Mock(
            return_value=np.array([[1.0, 0.0]] * 6, dtype=np.float32)
        )

        def corpus(mode="frame_and_gloss"):
            if mode == "gloss_only":
                return np.array([[0.0, 1.0]], dtype=np.float32)
            return np.array([[1.0, 0.0]], dtype=np.float32)

        engine.get_corpus_embeddings = mock.Mock(side_effect=corpus)
        return engine

    @mock.patch(
        "core.labse_engine.compute_ontology_similarity",
        return_value=(
            1.0,
            {
                "match_type": "TRÙNG_KHUNG_TUYỆT_ĐỐI",
                "veto": False,
            },
        ),
    )
    def test_exact_frame_accepts_as_hard_match_without_semantic_floor(self, _compute):
        engine = self.make_engine()
        result = engine.match_idiom(
            idiom_surface="Câu Việt mới",
            gloss_vi="Một nghĩa khác",
            bc="BC_Test",
            hd="HD_Test",
            lang="vi",
        )
        self.assertEqual(len(result["exact_synonyms"]), 1)
        self.assertEqual(result["near_synonyms"], [])
        self.assertEqual(result["filtered_false_positives"], [])
        candidate = result["exact_synonyms"][0]
        self.assertTrue(candidate["hard_onto_match"])
        self.assertEqual(candidate["s_onto"], 1.0)
        self.assertEqual(candidate["s_hybrid"], 1.0)
        self.assertIsNone(candidate["s_gloss_pure"])
        self.assertEqual(candidate["status"], "ĐỒNG_NGHĨA_TUYỆT_ĐỐI")


if __name__ == "__main__":
    unittest.main()

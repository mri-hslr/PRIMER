from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from core.bkt_parameters import BKTConfigurationError, BKT_MODEL, load_bkt_model


class BKTParameterConfigurationTests(unittest.TestCase):
    def test_versioned_artifact_contains_the_trained_global_parameters(self):
        params = BKT_MODEL.global_parameters
        self.assertEqual(BKT_MODEL.model_version, "primer-assistments-bkt-mle-v1")
        self.assertAlmostEqual(params.l0, 0.7310555051456016)
        self.assertAlmostEqual(params.t, 0.05631278115221382)
        self.assertAlmostEqual(params.g, 0.27415996596787057)
        self.assertAlmostEqual(params.s, 0.21036818041726274)
        self.assertEqual(BKT_MODEL.training_interactions, 209716)

    def test_missing_kc_artifact_uses_global_l0_without_fuzzy_matching(self):
        self.assertEqual(BKT_MODEL.kc_specific_count, 0)
        global_params = BKT_MODEL.parameters_for("c9.poly.value_at_point")
        unrelated_params = BKT_MODEL.parameters_for("value at a point")
        self.assertEqual(global_params, BKT_MODEL.global_parameters)
        self.assertEqual(unrelated_params, BKT_MODEL.global_parameters)

    def test_exact_kc_mapping_overrides_only_l0(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "model.json"
            artifact = {
                "model_version": "unit-test-v1",
                "global": {"L0": .7, "T": .1, "G": .2, "S": .15},
                "kc_l0": {"c9.poly.exact": .42},
                "metadata": {"training_interactions": 10},
            }
            path.write_text(json.dumps(artifact), encoding="utf-8")
            model = load_bkt_model(path)
        self.assertEqual(model.parameters_for("c9.poly.exact").as_record(), {
            "p_l0": .42, "p_t": .1, "p_g": .2, "p_s": .15,
        })
        self.assertEqual(model.parameters_for("c9.poly.exact ").l0, .7)

    def test_invalid_global_and_kc_probabilities_are_rejected(self):
        for target, value in (("L0", 0), ("T", 1), ("G", True), ("S", float("nan"))):
            with self.subTest(parameter=target), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "model.json"
                artifact = {
                    "model_version": "invalid-v1",
                    "global": {"L0": .7, "T": .1, "G": .2, "S": .15},
                    "kc_l0": {},
                    "metadata": {"training_interactions": 10},
                }
                artifact["global"][target] = value
                path.write_text(json.dumps(artifact), encoding="utf-8")
                with self.assertRaises(BKTConfigurationError):
                    load_bkt_model(path)

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "model.json"
            artifact = {
                "model_version": "invalid-v1",
                "global": {"L0": .7, "T": .1, "G": .2, "S": .15},
                "kc_l0": {"c9.poly.exact": 1},
                "metadata": {"training_interactions": 10},
            }
            path.write_text(json.dumps(artifact), encoding="utf-8")
            with self.assertRaises(BKTConfigurationError):
                load_bkt_model(path)

    def test_schema_duplicate_keys_and_missing_artifacts_fail_clearly(self):
        with self.assertRaisesRegex(BKTConfigurationError, "Unable to load"):
            load_bkt_model("does-not-exist.json")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "model.json"
            path.write_text('{"model_version":"a","model_version":"b"}', encoding="utf-8")
            with self.assertRaisesRegex(BKTConfigurationError, "Duplicate key"):
                load_bkt_model(path)

            path.write_text(json.dumps({"model_version": "invalid-v1"}), encoding="utf-8")
            with self.assertRaisesRegex(BKTConfigurationError, "must contain"):
                load_bkt_model(path)

    def test_migration_mirrors_artifact_without_rewriting_history(self):
        root = Path(__file__).resolve().parents[2]
        migration = (root / "db/migrations/007_trained_bkt_global_parameters.sql").read_text()
        self.assertIn("UPDATE bkt_parameters", migration)
        self.assertIn("INSERT INTO bkt_parameters", migration)
        self.assertIn("209716", migration)
        self.assertNotIn("DELETE FROM", migration.upper())
        self.assertNotIn("DROP TABLE", migration.upper())


if __name__ == "__main__":
    unittest.main()

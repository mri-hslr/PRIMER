from __future__ import annotations

import unittest
from contextlib import AbstractContextManager

from core.bkt_parameters import BKT_MODEL
from core.repository import (
    _ensure_mastery_states_in_transaction,
    get_bkt_parameters_in_transaction,
    get_current_mastery_in_transaction,
    upsert_mastery_state_in_transaction,
)


class FakeCursor(AbstractContextManager):
    def __init__(self, result=None):
        self.result = result
        self.sql = None
        self.params = None
        self.executemany_params = None

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def execute(self, sql, params=None):
        self.sql, self.params = sql, params

    def executemany(self, sql, params):
        self.sql, self.executemany_params = sql, list(params)

    def fetchone(self):
        return self.result

    def fetchall(self):
        return self.result or []


class FakeConnection:
    def __init__(self, *results):
        self.results = list(results)
        self.cursors = []

    def cursor(self, **_kwargs):
        result = self.results.pop(0) if self.results else None
        cursor = FakeCursor(result)
        self.cursors.append(cursor)
        return cursor


class BKTRepositoryTests(unittest.TestCase):
    def test_stale_or_manual_database_parameters_fall_back_to_artifact(self):
        conn = FakeConnection({
            "p_l0": .3, "p_t": .2, "p_g": .2, "p_s": .1,
            "source": "manual", "fitted_on_n": None,
        })
        result = get_bkt_parameters_in_transaction(conn, "c9.poly.intro")
        self.assertEqual(result, BKT_MODEL.parameters_for("c9.poly.intro").as_record())

    def test_synced_fitted_database_parameters_match_artifact(self):
        expected = BKT_MODEL.parameters_for("c9.poly.intro").as_record()
        row = {
            **expected,
            "source": "fitted",
            "fitted_on_n": BKT_MODEL.training_interactions,
        }
        conn = FakeConnection(row)
        self.assertEqual(get_bkt_parameters_in_transaction(conn, "c9.poly.intro"), expected)

    def test_mastery_state_is_read_before_legacy_interaction_history(self):
        conn = FakeConnection((.81,), (.62,))
        self.assertEqual(get_current_mastery_in_transaction(conn, 7, "c9.poly.intro", .73), .81)
        self.assertEqual(len(conn.cursors), 1)
        self.assertIn("FROM mastery_state", conn.cursors[0].sql)

    def test_old_interaction_history_is_used_if_state_row_is_absent(self):
        conn = FakeConnection(None, (.62,))
        self.assertEqual(get_current_mastery_in_transaction(conn, 7, "c9.poly.intro", .73), .62)
        self.assertEqual(len(conn.cursors), 2)

    def test_missing_mastery_falls_back_to_selected_l0(self):
        conn = FakeConnection(None, None)
        self.assertEqual(get_current_mastery_in_transaction(conn, 7, "c9.poly.intro", .73), .73)

    def test_state_upsert_does_not_reinitialize_and_is_keyed_by_student_and_kc(self):
        conn = FakeConnection()
        upsert_mastery_state_in_transaction(conn, 7, "c9.poly.intro", .82)
        sql = " ".join(conn.cursors[0].sql.lower().split())
        self.assertIn("on conflict (user_id, concept_id) do update", sql)
        self.assertIn("p_known = excluded.p_known", sql)
        self.assertEqual(conn.cursors[0].params, (7, "c9.poly.intro", .82, .82))

    def test_unseen_kc_states_are_initialized_once_from_exact_model_lookup(self):
        conn = FakeConnection([("c9.poly.intro", None), ("c9.poly.value_at_point", None)])
        _ensure_mastery_states_in_transaction(conn, 9)
        inserted = conn.cursors[-1].executemany_params
        self.assertEqual([row[:2] for row in inserted], [
            (9, "c9.poly.intro"), (9, "c9.poly.value_at_point"),
        ])
        self.assertEqual([row[2] for row in inserted], [BKT_MODEL.global_parameters.l0] * 2)
        self.assertEqual([row[3] for row in inserted], [BKT_MODEL.global_parameters.l0] * 2)
        self.assertEqual([row[4] for row in inserted], ["bkt_prior", "bkt_prior"])
        self.assertIn("on conflict (user_id, concept_id) do nothing", conn.cursors[-1].sql.lower())

    def test_unseen_state_migrates_latest_legacy_mastery_instead_of_resetting_to_prior(self):
        conn = FakeConnection([("c9.poly.intro", .88), ("c9.poly.value_at_point", None)])
        _ensure_mastery_states_in_transaction(conn, 9)
        inserted = conn.cursors[-1].executemany_params
        self.assertEqual(inserted[0][2], .88)
        self.assertEqual(inserted[1][2], BKT_MODEL.global_parameters.l0)
        self.assertEqual(inserted[0][3], .88)
        self.assertEqual(inserted[0][4], "history_replay")
        self.assertEqual(inserted[1][3], BKT_MODEL.global_parameters.l0)
        self.assertEqual(inserted[1][4], "bkt_prior")
        self.assertIn("on conflict (user_id, concept_id) do nothing", conn.cursors[0].sql.lower())

    def test_invalid_mastery_cannot_be_persisted(self):
        for mastery in (-.01, 1.01, float("nan"), True):
            with self.subTest(mastery=mastery), self.assertRaises(ValueError):
                upsert_mastery_state_in_transaction(FakeConnection(), 7, "kc", mastery)


if __name__ == "__main__":
    unittest.main()

# PRIMER

PRIMER is an adaptive tutor for CBSE Class 9 Polynomials. The backend uses Flask, PostgreSQL, psycopg 3, deterministic grading, and a React frontend.

## How the tutor adapts

**Hints and partial credit.** Hints are revealed by the server and counted there. A correct answer after more hints contributes a smaller mastery update; hints never change whether an answer is correct.

**Answer patterns and easier practice.** When a learner repeats a tagged mistake, PRIMER shows a short explanation reviewed from the misconception catalog and selects an easier question. Repeated difficulty can send practice to an easier prerequisite and then return to the original topic.

**Spaced review.** The tutor keeps the highest stored mastery and estimates current mastery with a small daily decay. It can bring back an older concept that has fallen below the review threshold. The stored mastery is never overwritten by decay.

**Learning speed.** After enough answers, PRIMER estimates a bounded learning multiplier from a small grid of possible values. It scales the BKT learning transition and the expected-gain ordering among eligible review topics. With T = 0.056 learning is slow by design, so this feature changes little until real data exists. It is unvalidated.

**Time signals.** The server measures answer time from the first time an assignment is served and ignores client timing for decisions. Very fast or unusually slow times adjust confidence weights. These signals are unvalidated; there is no evidence yet that response time predicts guessing for this age group.

**Sessions and stopping.** Sessions end after inactivity, a configured practice limit, or strong recent performance across reachable concepts. A summary shows progress, recurring answer patterns, and suggested concepts; learners may start another session.

**Tutor chat.** Chat can read learner state, offer a server-counted hint, explain a known mistake, and explain the next adaptive step. It cannot grade or reveal an unanswered answer. When the model is unavailable, the app returns a deterministic prompt. The model guard and rate limiter are safety controls, not learning claims.

**Decision precedence.** STOP > REMEDIATE_MISCONCEPTION > STEP_BACK > REVIEW > NORMAL. A preferred concept overrides step-back and review choices, while a repeated misconception still receives its remediation question. A session stop remains in force.

## TutorConfig defaults

All numeric policy values below are unvalidated heuristics unless marked as a safety/product limit. They are defaults, not validated educational findings.

| Setting | Default | Status |
|---|---:|---|
| remediate_threshold | 0.40 | Unvalidated heuristic |
| practice_threshold | 0.70 | Unvalidated heuristic |
| medium_difficulty_threshold | 0.85 | Unvalidated heuristic |
| mastery_threshold | 0.85 | Unvalidated heuristic |
| hint_weights | [1.0, 0.6, 0.35, 0.15] | Unvalidated heuristic |
| use_time_signals | true | Unvalidated heuristic toggle |
| fallback_response_median_ms | 20000 | Unvalidated heuristic |
| max_valid_response_ms | 1800000 | Safety limit |
| fast_response_floor_ms | 2500 | Unvalidated heuristic |
| fast_response_median_fraction | 0.25 | Unvalidated heuristic |
| fast_correct_weight | 0.8 | Unvalidated heuristic |
| time_history_limit | 10 | Unvalidated heuristic |
| slow_response_floor_ms | 90000 | Unvalidated heuristic |
| slow_response_median_multiple | 3.0 | Unvalidated heuristic |
| slow_correct_weight | 0.9 | Unvalidated heuristic |
| misconception_window | 6 | Unvalidated heuristic |
| misconception_remediation_count | 2 | Unvalidated heuristic |
| misconception_step_back_count | 3 | Unvalidated heuristic |
| wrong_streak_step_back_count | 3 | Unvalidated heuristic |
| step_back_cooldown_questions | 8 | Unvalidated heuristic |
| step_back_return_correct_streak | 2 | Unvalidated heuristic |
| step_back_max_questions | 4 | Unvalidated heuristic |
| adaptive_history_limit | 10 | Unvalidated heuristic |
| decay_per_day | 0.02 | Unvalidated heuristic |
| review_peak_threshold | 0.8 | Unvalidated heuristic |
| review_effective_threshold | 0.6 | Unvalidated heuristic |
| review_cooldown_questions | 4 | Unvalidated heuristic |
| review_assignment_history | 10 | Unvalidated heuristic |
| learn_prior_sigma | 0.5 | Unvalidated heuristic |
| learn_grid_size | 15 | Unvalidated heuristic |
| learn_min_interactions | 5 | Unvalidated heuristic |
| learn_history_limit | 100 | Unvalidated heuristic |
| learn_mult_min | 0.5 | Unvalidated heuristic |
| learn_mult_max | 2.0 | Unvalidated heuristic |
| session_idle_minutes | 30 | Safety/product limit |
| max_questions_per_session | 30 | Safety/product limit |
| session_recent_answers | 5 | Unvalidated heuristic |
| session_min_correct | 4 | Unvalidated heuristic |
| session_reachable_mastery_threshold | 0.6 | Unvalidated heuristic |
| session_stop_mastery_threshold | 0.8 | Unvalidated heuristic |
| session_summary_top_misconceptions | 3 | Unvalidated heuristic |
| session_summary_next_concepts | 3 | Unvalidated heuristic |
| agent_max_tool_calls | 4 | Safety limit |
| agent_timeout_seconds | 10 | Safety limit |
| chat_rate_limit_calls | 20 | Safety limit |
| chat_rate_limit_window_seconds | 300 | Safety limit |

The global BKT parameters in `backend/model_artifacts/bkt_parameters_v1.json` are a stand-in fitted on an Assistments-like dataset. They are not fitted on Class 9 polynomial learners and should only be replaced when appropriate student data is available.

## Development and migrations

Run backend unit tests with `cd backend && python -m pytest -q tests`. Frontend checks run with `cd frontend && npm run lint && npm run build`.

Apply numbered SQL migrations to staging only after taking the normal database backup and confirming the target. Integration tests require an isolated `TEST_DATABASE_URL`; never use the development database for them. Remote integration databases additionally require `PRIMER_ALLOW_REMOTE_TEST_DB=1`, a database name containing `test` that differs from `DATABASE_URL`, and a direct non-pooler host.

Misconception fixes in `content/misconception_fixes.json` require teacher review before classroom use. `PRIMER_EXPORT_SALT` is required for `backend/scripts/export_interactions.py`; exports omit free-text responses and contain salted account hashes.

See [docs/FUTURE_WORK.md](docs/FUTURE_WORK.md) for work that needs a substantially larger real learner dataset.

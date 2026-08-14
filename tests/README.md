# Tests

- `services/ai-verifier/tests/` — real, runnable pytest unit tests (scoring,
  source ranking, prompt-injection detection, evaluator hallucination
  rejection). Run with `pytest -v` from `services/ai-verifier`.
- `services/api/tests/` — real, runnable Node unit test for request
  validation. Run with `npm test` from `services/api`.
- `tests/integration/` — placeholder. A real integration suite would spin up
  docker-compose (Postgres + Redis), run the Node API against a live Python
  service, and assert the full `POST /verifications` → worker → `GET
  /verifications/:id/claims` flow. Not implemented in this pass — see
  `docs/NEXT_STEPS.md`.
- `tests/e2e/` — placeholder for Playwright specs covering login → paste
  text → submit → progress → report → evidence links. Not implemented in
  this pass.

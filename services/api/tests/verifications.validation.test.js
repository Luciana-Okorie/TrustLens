import test from "node:test";
import assert from "node:assert/strict";
import { z } from "zod";

// This mirrors the schema used in routes/verifications.js — kept as a
// focused unit test so it runs without a live Postgres/Redis connection.
// See tests/README.md for how to run the full integration suite against
// docker-compose services.
const MAX_TEXT_LENGTH = 20000;
const createSchema = z.object({
  text: z.string().min(1).max(MAX_TEXT_LENGTH),
});

test("rejects empty text", () => {
  const result = createSchema.safeParse({ text: "" });
  assert.equal(result.success, false);
});

test("rejects text over the max length", () => {
  const result = createSchema.safeParse({ text: "a".repeat(MAX_TEXT_LENGTH + 1) });
  assert.equal(result.success, false);
});

test("accepts valid text", () => {
  const result = createSchema.safeParse({ text: "The sky is blue." });
  assert.equal(result.success, true);
});

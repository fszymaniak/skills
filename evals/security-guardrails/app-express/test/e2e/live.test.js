import assert from "node:assert/strict";
import { test } from "node:test";

test("health", async () => {
  assert.equal((await fetch(process.env.BASE_URL + "/health")).status, 200);
});

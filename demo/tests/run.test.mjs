import assert from "node:assert/strict";
import { createRequire } from "node:module";
import test from "node:test";

const require = createRequire(import.meta.url);
const handler = require("../api/run.js");
const { normalize, providerError, buildInput } = handler;

test("normalize image urls and text", () => {
  assert.deepEqual(
    normalize({ status: "succeeded", output: ["https://example.com/a.webp"] }, "image").output_urls,
    ["https://example.com/a.webp"],
  );
  assert.equal(
    normalize({ status: "succeeded", output: ["Hello ", "world"] }, "text").output_text,
    "Hello world",
  );
  assert.equal(normalize({ status: "succeeded", output: [] }, "text").status, "failed");
});

test("provider errors are honest and specific", () => {
  assert.match(providerError(402, {}), /credits or billing/);
  assert.match(providerError(401, {}), /rejected the token/);
  assert.match(providerError(422, { detail: "prompt is required" }), /prompt is required/);
});

test("buildInput honours prompt field, token limit and vision shape", () => {
  const model = {
    prompt_field: "prompt", token_limit: "max_tokens",
    vision_input: "images", vision_list: true, input_defaults: { temperature: 0.2 },
  };
  assert.deepEqual(buildInput(model, "hi", "https://example.com/i.jpg"), {
    temperature: 0.2, prompt: "hi", max_tokens: 2048,
    images: ["https://example.com/i.jpg"],
  });
  assert.equal(buildInput({ prompt_field: "prompt" }, "hi", "https://x/y.jpg"), null);
});

test("handler rejects missing token and non-replicate models", async () => {
  const calls = [];
  const res = {
    status(code) { calls.push(code); return this; },
    json(body) { calls.push(body); return this; },
  };
  await handler({ method: "POST", headers: {}, body: {} }, res);
  assert.equal(calls[0], 401);
  calls.length = 0;
  await handler(
    { method: "POST", headers: { authorization: "Bearer r8_test" },
      body: { key: "not-a-model", prompt: "hi" } },
    res,
  );
  assert.equal(calls[0], 400);
});

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { setImmediate } from "node:timers/promises";
import vm from "node:vm";

test("changing selection cannot start another live run until all requests settle", async () => {
  const catalog = JSON.parse(readFileSync(new URL("../models.json", import.meta.url)));
  const elements = new Map();
  function element(id) {
    if (!elements.has(id)) elements.set(id, {
      value: "", addEventListener(type, fn) { this[type] = fn; },
      querySelector: element, scrollIntoView() {},
    });
    return elements.get(id);
  }
  const pending = [];
  const page = vm.createContext({
    document: { getElementById: element, querySelectorAll: () => [] },
    location: { hash: "" }, performance, localStorage: { getItem() {}, setItem() {} },
    fetch(url) {
      if (url === "models.json") return { ok: true, json: async () => catalog };
      return new Promise(resolve => pending.push(resolve));
    },
  });
  vm.runInContext(readFileSync(new URL("../app.js", import.meta.url), "utf8"), page);
  await setImmediate();
  element("prompt-input").value = "test";
  element("token-input").value = "mock";
  const submit = () => element("generation-form").submit({ preventDefault() {} });
  const first = submit();
  const button = element("generate-button");
  assert.equal(pending.length, 2);
  assert.equal(button.disabled, true);
  vm.runInContext("selected.pop(); renderSelected()", page);
  assert.equal(button.disabled, true);
  submit();
  assert.equal(pending.length, 2);
  pending[0]({ ok: false, status: 429, json: async () => ({ error: "busy" }) });
  await setImmediate();
  assert.equal(button.disabled, true);
  pending[1]({ ok: true, json: async () => ({ output_text: "done" }) });
  await first;
  assert.deepEqual(Array.from(vm.runInContext("Object.values(currentRun.results)", page),
    result => result.state), ["error", "live"]);
  assert.equal(button.disabled, false);
});

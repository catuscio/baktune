import assert from "node:assert/strict";
import test from "node:test";
import { ComparisonDraft } from "./src/comparisonDraft.ts";

const rows = (ms) => [{ first: 1, last: 2, bar: 1, beat: 2.5, ms }];

test("pending edits collapse to the latest rows without racing disk writes", async () => {
  const calls = [];
  const changes = [];
  const pending = [];
  const draft = new ComparisonDraft(
    2,
    (args) => {
      calls.push(args);
      return new Promise((resolve) => pending.push(resolve));
    },
    (state) => changes.push(state),
  );
  const done = [
    draft.edit(rows(-20)),
    draft.edit(rows(-11)),
    draft.edit(rows(-4)),
    draft.flush(),
  ];
  assert.equal(calls.length, 1);
  assert.equal(draft.active, true);
  pending.shift()({ draftToken: "a" });
  await new Promise(setImmediate);
  assert.deepEqual(calls, [
    { revision: 2, draftToken: null, sections: rows(-20) },
    { revision: 2, draftToken: "a", sections: rows(-4) },
  ]);
  assert.ok(!changes.includes("saved"));
  pending.shift()({ draftToken: "b" });
  assert.deepEqual(await Promise.all(done), [true, true, true, true]);
  assert.equal(changes.at(-1), "saved");
  assert.equal(draft.token, "b");
});

test("a retry retains the last intended edit and the last acknowledged token", async () => {
  const changes = [];
  const calls = [];
  const draft = new ComparisonDraft(
    1,
    async (args) => {
      if (!args) return { draftToken: "original", sections: rows(-12) };
      calls.push(args);
      if (calls.length === 1) throw Error("disk full");
      return { draftToken: "retried" };
    },
    (state) => changes.push(state),
  );
  assert.deepEqual(await draft.restore(), rows(-12));
  assert.equal(changes.at(-1), "restored");
  assert.equal(await draft.edit(rows(-19)), false);
  assert.equal(changes.at(-1), "failed");
  assert.equal(await draft.flush(), true);
  assert.deepEqual(calls[0], calls[1]);
  assert.equal(calls[1].draftToken, "original");
  assert.equal(draft.token, "retried");
  assert.equal(changes.at(-1), "saved");
});

test("draft stays local across an AI comparison and clears only on exact preparation", async () => {
  const calls = [];
  const draft = new ComparisonDraft(
    1,
    async (args) => {
      calls.push(args);
      return { draftToken: "kept" };
    },
    () => {},
  );
  await draft.edit(rows(10));
  draft.prepared(2);
  assert.equal(draft.active, true);
  await draft.edit(rows(9));
  assert.deepEqual(calls[1], {
    revision: 2,
    draftToken: "kept",
    sections: rows(9),
  });
  draft.prepared(3, true);
  assert.equal(draft.active, false);
  assert.equal(draft.token, null);
});

test("a stale editor neither overwrites nor discards the other window's draft", async () => {
  const changes = [];
  let calls = 0;
  const draft = new ComparisonDraft(
    1,
    async () => {
      calls++;
      return { conflict: true };
    },
    (state) => changes.push(state),
  );
  assert.equal(await draft.edit(rows(1)), false);
  assert.equal(await draft.edit(rows(2)), false);
  assert.equal(await draft.flush(), false);
  assert.equal(await draft.discard(), false);
  assert.equal(calls, 1);
  assert.equal(changes.at(-1), "conflict");
  assert.equal(draft.active, true);
});

test("unreadable draft allows opening for playback, and never clears itself", async () => {
  const changes = [];
  const draft = new ComparisonDraft(
    1,
    async () => {
      throw Error("broken");
    },
    (state) => changes.push(state),
  );
  assert.deepEqual(await draft.restore(), []);
  assert.equal(changes.at(-1), "unreadable");
  assert.equal(await draft.flush(), true);
  assert.equal(draft.active, true);
  assert.equal(await draft.edit(rows(-3)), false);
  assert.equal(await draft.flush(), false);
});

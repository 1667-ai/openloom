import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import {
  OpenLoomError, parseOpenLoom, serializeOpenLoom, validateOpenLoom
} from "@1667-ai/openloom";

const sample = name => readFileSync(new URL(`../../examples/${name}.openloom`, import.meta.url), "utf8");

function fails(code) {
  return error => error instanceof OpenLoomError && error.code === code;
}

test("edit one version and preserve the other branches and unknown metadata", () => {
  const document = parseOpenLoom(sample("rewrite"));
  const tree = document.trees[0];
  tree.nodes.after.content[0].text = "green. We boarded.";
  tree.nodes.after.extensions = { editor: { approvals: [true, null] } };
  tree.nodes.before.content.push({ type: "footnote", ref: "note1" });
  tree.nodes.before.generation = { futureField: { data: 2 } };
  const saved = JSON.parse(serializeOpenLoom(document)).trees[0];
  assert.equal(saved.nodes.before.content[0].text, "red. We boarded.");
  assert.equal(saved.nodes.after.content[0].text, "green. We boarded.");
  assert.equal(saved.nodes.after.editedFrom, "before");
  assert.deepEqual(saved.nodes.after.extensions, { editor: { approvals: [true, null] } });
  assert.equal(saved.nodes.before.content[1].ref, "note1");
  assert.equal(saved.nodes.before.generation.futureField.data, 2);
});

test("reject a partial token record when its UTF-8 byte offset splits a character", () => {
  const document = parseOpenLoom(sample("continuations"));
  const sky = document.trees[0].nodes.sky;
  sky.generation.tokens.startByte = 2;
  const { valid, error } = validateOpenLoom(document);
  assert.equal(valid, false);
  assert.equal(error.code, "token_mismatch");
  assert.equal(error.location, "trees[0].nodes[2].generation.tokens");
  assert.doesNotMatch(JSON.stringify(error), /sky|over the bay/);
  assert.throws(() => serializeOpenLoom(document), fails("token_mismatch"));
  sky.generation.tokens.startByte = 5;
  assert.deepEqual(validateOpenLoom(document), { valid: true });
});

test("use primary parents for path selection and all continuation links for cycles", () => {
  const document = parseOpenLoom(sample("convergence"));
  const tree = document.trees[0];
  assert.deepEqual(JSON.parse(serializeOpenLoom(document)).trees[0].currentPath, ["home", "west", "pier"]);
  tree.edges[3].sources[0].role = "context";
  assert.equal(validateOpenLoom(document).error.code, "path");
  tree.edges.push({ type: "continuation", sources: [{nodeId: "pier"}], targetNodeId: "west" });
  assert.equal(validateOpenLoom(document).error.code, "cycle");
});

test("preserve future minor versions on read without guessing how to write them", () => {
  const document = JSON.parse(sample("dialogue"));
  document.version = "2.12";
  document.trees[0].nodes.answer.generation.request.messages[0].speaker = "captain";
  assert.deepEqual(parseOpenLoom(JSON.stringify(document)), document);
  assert.equal(validateOpenLoom(document).valid, false);
  assert.throws(() => serializeOpenLoom(document), OpenLoomError);
  document.version = "3.0";
  assert.throws(() => parseOpenLoom(JSON.stringify(document)), OpenLoomError);
});

test("diagnostics hide prompts, custom request fields, and escaped map keys", () => {
  const document = parseOpenLoom(sample("dialogue"));
  const tree = document.trees[0];
  const id = "private/~1answer";
  tree.nodes[id] = tree.nodes.answer;
  delete tree.nodes.answer;
  tree.nodes[id].id = id;
  tree.currentNodeId = id;
  tree.edges[0].targetNodeId = id;
  tree.nodes[id].generation.request.secret = "never print";
  const { error } = validateOpenLoom(document);
  assert.equal(error.code, "schema");
  assert.equal(error.location, "trees[0].nodes[1].generation.request");
  assert.doesNotMatch(JSON.stringify(error), /private|answer|secret|never print|ferry/);
});

test("IDs can be object property names and absent inherited names cannot be parents", () => {
  const raw = sample("rewrite").replaceAll('"prefix"', '"__proto__"');
  const document = parseOpenLoom(raw);
  assert.deepEqual(JSON.parse(serializeOpenLoom(document)), JSON.parse(raw));
  document.trees[0].edges[0].sources[0].nodeId = "constructor";
  assert.equal(validateOpenLoom(document).error.code, "reference");
});

test("reject malformed inputs before JSON parsing loses evidence", () => {
  const bytes = Buffer.from(sample("continuations"));
  assert.equal(parseOpenLoom(bytes).trees[0].title, "The last ferry");
  bytes[bytes.indexOf("ferry")] = 0xff;
  assert.throws(() => parseOpenLoom(bytes), fails("syntax"));
  assert.throws(() => parseOpenLoom('{"private":'), fails("syntax"));
  assert.throws(() => parseOpenLoom('{"key": 1, "ke\\u0079": 2}'), fails("duplicate_key"));
  assert.throws(() => parseOpenLoom('{"extension": 1e500}'), fails("syntax"));
  assert.throws(() => parseOpenLoom('{"extension": "\\udfff"}'), fails("syntax"));
});

test("reject values JSON would silently replace in an extension", () => {
  for (const value of [Infinity, NaN, undefined, 9007199254740992, 1n, new Map(), new Date(), { toJSON: () => null }]) {
    const document = parseOpenLoom(sample("context"));
    document.extensions = { data: value };
    assert.throws(() => serializeOpenLoom(document), fails("syntax"));
  }
});

test("require the lowest version after request data has been removed", () => {
  const document = parseOpenLoom(sample("dialogue"));
  delete document.trees[0].nodes.answer.generation.request;
  assert.equal(validateOpenLoom(document).error.code, "version");
  document.version = "2.0";
  assert.doesNotMatch(serializeOpenLoom(document), /ferryman/);
});

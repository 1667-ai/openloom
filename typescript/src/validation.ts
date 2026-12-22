import type { ErrorObject } from "ajv";
import { OpenLoomError } from "./errors.js";
import type { ContentBlock, OpenLoomDocument, Tree, TokenRecord } from "./model.js";
import { isTextBlock } from "./model.js";
import { current, future } from "./schema.cjs";

const encoder = new TextEncoder();

function schemaError(document: unknown, error: ErrorObject): OpenLoomError {
  // Paths contain arbitrary node and agent IDs. Use their ordinal instead.
  let item = document;
  let location = "";
  let inMap = false;
  for (const part of error.instancePath.split("/").slice(1)) {
    const key = part.replaceAll("~1", "/").replaceAll("~0", "~");
    const parent = item as Record<string, unknown>;
    if (inMap) {
      location += `[${Object.keys(parent).indexOf(key)}]`;
      inMap = false;
    } else if (Array.isArray(item)) {
      location += `[${key}]`;
    } else {
      location += (location ? "." : "") + key;
      inMap = key === "nodes" || key === "agents";
    }
    item = parent[key];
  }
  return new OpenLoomError("schema", location || "document", error.message ?? "Invalid field");
}

function checkTokens(content: ContentBlock[], tokens: TokenRecord, location: string): void {
  const block = content[tokens.block ?? 0];
  if (!block || !isTextBlock(block)) {
    throw new OpenLoomError("token_block", location + ".block", "Expected a text block");
  }
  const recorded = tokens.items.map(item => item.text).join("");
  if (tokens.startByte === undefined) {
    if (recorded !== block.text) {
      throw new OpenLoomError("token_mismatch", location, "Expected tokens for the entire block");
    }
    return;
  }
  const offset = tokens.startByte;
  const text = encoder.encode(block.text);
  const bytes = encoder.encode(recorded);
  if (offset + bytes.length > text.length || bytes.some((byte, index) => byte !== text[offset + index])) {
    throw new OpenLoomError("token_mismatch", location, "Token text does not match at startByte");
  }
}

function checkNodes(tree: Tree, ids: Set<string>, location: string): boolean {
  let usesDraft = false;
  for (const [index, [key, node]] of Object.entries(tree.nodes).entries()) {
    const path = `${location}.nodes[${index}]`;
    if (key !== node.id) throw new OpenLoomError("identifier", path + ".id", "Node ID differs from map key");
    if (node.editedFrom !== undefined && !ids.has(node.editedFrom)) {
      throw new OpenLoomError("reference", path + ".editedFrom", "Reference to an absent node");
    }
    const generation = node.generation;
    if (!generation || !(generation.tokens || generation.request || generation.finishReason)) continue;
    usesDraft = true;
    if (node.author.role !== "model" && node.author.role !== "mixed") {
      throw new OpenLoomError("authorship", path + ".author.role", "Expected model or mixed authorship");
    }
    if (generation.tokens) checkTokens(node.content, generation.tokens, path + ".generation.tokens");
  }
  return usesDraft;
}

function checkEdges(tree: Tree, ids: Set<string>, location: string): void {
  if (ids.size > 1 && tree.edges.length === 0) {
    throw new OpenLoomError("edges", location + ".edges", "A tree with multiple nodes needs edges");
  }
  const identifiers = new Set(ids);
  const remaining = new Map(Array.from(ids, id => [id, 0]));
  const children = new Map<string, string[]>();
  const parents = new Map<string, Set<string>>();
  for (const [index, edge] of tree.edges.entries()) {
    const path = `${location}.edges[${index}]`;
    if (edge.id !== undefined) {
      if (identifiers.has(edge.id)) throw new OpenLoomError("identifier", path + ".id", "Duplicate ID");
      identifiers.add(edge.id);
    }
    const target = edge.targetNodeId;
    if (!ids.has(target)) {
      throw new OpenLoomError("reference", path + ".targetNodeId", "Reference to an absent node");
    }
    for (const [position, source] of edge.sources.entries()) {
      if (!ids.has(source.nodeId)) {
        throw new OpenLoomError("reference", `${path}.sources[${position}].nodeId`, "Reference to an absent node");
      }
      if (edge.type !== "continuation") continue;
      const next = children.get(source.nodeId) ?? [];
      next.push(target);
      children.set(source.nodeId, next);
      remaining.set(target, remaining.get(target)! + 1);
      if (tree.currentPath && (source.role ?? "primary") === "primary") {
        const primary = parents.get(target) ?? new Set<string>();
        parents.set(target, primary.add(source.nodeId));
      }
    }
  }

  // Traverse iteratively so a long, linear story does not exhaust the call stack.
  const roots = new Set(Array.from(ids).filter(id => remaining.get(id) === 0));
  const queue = [...roots];
  for (const id of queue) {
    for (const child of children.get(id) ?? []) {
      const count = remaining.get(child)! - 1;
      remaining.set(child, count);
      if (count === 0) queue.push(child);
    }
  }
  if (queue.length !== ids.size) throw new OpenLoomError("cycle", location + ".edges", "Continuation cycle");
  if (roots.size !== tree.rootNodeIds.length || tree.rootNodeIds.some(id => !roots.has(id))) {
    throw new OpenLoomError("roots", location + ".rootNodeIds", "Roots disagree with continuation edges");
  }
  if (tree.currentNodeId !== undefined && !ids.has(tree.currentNodeId)) {
    throw new OpenLoomError("reference", location + ".currentNodeId", "Reference to an absent node");
  }
  const path = tree.currentPath;
  if (path) {
    if (!roots.has(path[0]!) || path.at(-1) !== tree.currentNodeId) {
      throw new OpenLoomError("path", location + ".currentPath", "Expected a root to currentNodeId path");
    }
    if (path.some((id, i) => i > 0 && !parents.get(id)?.has(path[i - 1]!))) {
      throw new OpenLoomError("path", location + ".currentPath", "Path must follow primary continuations");
    }
  }
}

export function checkDocument(document: unknown, reading: boolean): OpenLoomDocument {
  const version = (document as { version?: unknown } | null)?.version;
  const validator = reading && typeof version === "string" && /^2\.([2-9]|[1-9]\d+)$/.test(version)
    ? future : current;
  if (!validator(document)) throw schemaError(document, validator.errors![0]!);

  if (new Set(document.trees.map(tree => tree.id)).size !== document.trees.length) {
    throw new OpenLoomError("identifier", "trees", "Duplicate tree ID");
  }
  let usesDraft = false;
  for (const [index, tree] of document.trees.entries()) {
    const ids = new Set(Object.keys(tree.nodes));
    const location = `trees[${index}]`;
    const draftNodes = checkNodes(tree, ids, location);
    checkEdges(tree, ids, location);
    if (draftNodes || tree.currentPath) usesDraft = true;
  }
  const expected = usesDraft ? "2.1" : "2.0";
  if (validator === current && version !== expected) {
    throw new OpenLoomError("version", "version", `These fields require version ${expected}`);
  }
  return document;
}

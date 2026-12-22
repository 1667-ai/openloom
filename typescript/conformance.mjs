#!/usr/bin/env node
import { parseOpenLoom, serializeOpenLoom, OpenLoomError } from "@1667-ai/openloom";

const args = process.argv.slice(2);
if (args.length > 1 || (args.length === 1 && args[0] !== "--read")) {
  console.error("Usage: node conformance.mjs [--read] < document.openloom");
  process.exit(2);
}

const chunks = [];
let bytes = 0;
try {
  for await (const chunk of process.stdin) {
    bytes += chunk.length;
    if (bytes > 64 * 1024 * 1024) process.exit(1);
    chunks.push(chunk);
  }
} catch {
  process.exit(1);
}

try {
  const document = parseOpenLoom(Buffer.concat(chunks));
  console.log(args[0] === "--read" ? JSON.stringify(document) : serializeOpenLoom(document));
} catch (error) {
  if (!(error instanceof OpenLoomError)) throw error;
  console.error(error.code, error.location);
  process.exitCode = 1;
}

#!/usr/bin/env node
const args = process.argv.slice(2);
if (args.length > 1 || (args.length === 1 && args[0] !== "--read")) {
  console.error("Usage: node conformance.mjs [--read] < document.openloom");
  process.exit(2);
}

async function main() {
  const { parseOpenLoom, serializeOpenLoom, OpenLoomError } = await import("@1667-ai/openloom");
  const chunks = [];
  let bytes = 0;
  for await (const chunk of process.stdin) {
    bytes += chunk.length;
    if (bytes > 64 * 1024 * 1024) return 1;
    chunks.push(chunk);
  }
  try {
    const document = parseOpenLoom(Buffer.concat(chunks));
    console.log(args[0] === "--read" ? JSON.stringify(document) : serializeOpenLoom(document));
    return 0;
  } catch (error) {
    if (!(error instanceof OpenLoomError)) throw error;
    console.error(error.code, error.location);
    return 1;
  }
}

// Status 1 means the SDK rejected the document. Any other failure must fail CI.
process.stdout.on("error", () => { process.exitCode = 2; });
try {
  process.exitCode = await main();
} catch {
  console.error("TypeScript conformance bridge failed.");
  process.exitCode = 2;
}

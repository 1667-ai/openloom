import { deepStrictEqual, strictEqual } from "node:assert";
import { readFileSync } from "node:fs";

const [directory, ...files] = process.argv.slice(2);
const { parseLoomImport } = await import(directory + "/import/parse-loom-import.ts");

for (const file of files) {
  const raw = readFileSync(file, "utf8");
  const parsed = parseLoomImport(raw);
  strictEqual(parsed.sourceFormat, "open-loom-v2");
  deepStrictEqual(parsed.document, JSON.parse(raw));
  console.log("Aspen Grove parsed", file);
}

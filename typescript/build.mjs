import { copyFile, readFile, writeFile } from "node:fs/promises";
import Ajv2020 from "ajv/dist/2020.js";
import standalone from "ajv/dist/standalone/index.js";
import addFormats from "ajv-formats";

// Generate from the repository schema so the SDK never fetches a schema or
// evaluates generated functions at runtime.
const current = JSON.parse(await readFile("../openloom.schema.json", "utf8"));
current.$defs.timestamp.pattern =
  "^(?!0000)\\d{4}-\\d{2}-\\d{2}T([01]\\d|2[0-3]):[0-5]\\d:[0-5]\\d(\\.\\d+)?(Z|[+-]\\d{2}:\\d{2})$";
const future = structuredClone(current);
future.properties.version = { type: "string", pattern: "^2\\.([2-9]|[1-9]\\d+)$" };
delete future.$defs.request.additionalProperties;
delete future.$defs.request.properties.messages.items.additionalProperties;

const compiler = new Ajv2020({ code: { source: true }, ownProperties: true, strictTypes: false });
addFormats(compiler, ["date-time"]);
compiler.addSchema(current, "current");
compiler.addSchema(future, "future");
const code = standalone(compiler, { current: "current", future: "future" });
await writeFile("dist/schema.cjs", code);
await copyFile("../LICENSE", "dist/LICENSE");

# Open Loom for TypeScript

Use `@1667-ai/openloom` to read Open Loom 2.x JSON and validate exports locally.
The writer supports version 2.0 and the independent 2.1 draft from 1667.
The package includes the schema checks. It makes no network requests.

## Install from a checkout

Use Node.js 22 or later. Run these commands in the repository's `typescript` directory.

```sh
npm ci
npm pack
```

The second command builds a package archive.
From your application directory, install the archive by its path.

```sh
npm install /path/to/openloom/typescript/1667-ai-openloom-0.1.0-dev.tgz
```

## Read and write a tree

Use an ECMAScript module. This example changes the title without rebuilding the tree.
The writer preserves unknown JSON fields and generation evidence.
A saved file can contain private prompts. Check the contents before sharing it.

```ts
import { readFile, writeFile } from "node:fs/promises";
import {
  OpenLoomError,
  parseOpenLoom,
  serializeOpenLoom,
  type OpenLoomDocument,
} from "@1667-ai/openloom";

try {
  const input = await readFile("story.openloom");
  const document: OpenLoomDocument = parseOpenLoom(input);
  document.trees[0]!.title = "The last ferry";
  const output = serializeOpenLoom(document);
  await writeFile("revised.openloom", output, { flag: "wx" });
} catch (error) {
  if (!(error instanceof OpenLoomError)) throw error;
  console.error(error.code, error.location, error.message);
}
```

## Check an export before saving

```ts
import { validateOpenLoom } from "@1667-ai/openloom";

export function checkExport(candidate: unknown) {
  const result = validateOpenLoom(candidate);
  if (!result.valid) return result.error;
  return null;
}
```

| Function | Result |
| --- | --- |
| `parseOpenLoom(input)` | An `OpenLoomDocument` from a string or UTF-8 `Uint8Array`. The reader detects duplicate JSON keys. It accepts later 2.x versions and preserves unknown data. |
| `serializeOpenLoom(document)` | Compact JSON text. The writer validates the export first. |
| `validateOpenLoom(candidate)` | `{ valid: true }` or `{ valid: false, error: { code, location, message } }`. Pass a decoded value. |
| `isTextBlock(block)` | A type guard for text content. Other blocks can include media or unknown types. |

The reader and writer throw `OpenLoomError` on invalid input.
A diagnostic gives the first failure. It omits node IDs, prompts, and story text.
For maps, count entries in JavaScript enumeration order from zero.

Use plain JSON values. Keep integers within the JavaScript safe integer range.
The SDK rejects unpaired surrogates, nonfinite numbers, and documents above 64 MiB.
The SDK does not open ZIP bundles or verify media and hashes.

If the reader accepts a later minor version, keep the original file.
The writer cannot determine the export rules for that version.
For new exports, include request text only when the user selects it.

## Test the SDK

Run the public interface tests and the shared conformance cases from the `typescript` directory.

```sh
npm test
python3 ../conformance/run.py -- node conformance.mjs
```

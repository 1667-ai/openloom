import { OpenLoomError, type ValidationResult } from "./errors.js";
import { readJSON, writeJSON } from "./json.js";
import type { OpenLoomDocument } from "./model.js";
import { checkDocument } from "./validation.js";

export * from "./model.js";
export * from "./errors.js";

/** Read a tree document, including unknown fields in later minor versions. */
export function parseOpenLoom(input: string | Uint8Array): OpenLoomDocument {
  return checkDocument(readJSON(input), true);
}

/** Check the exact JSON that a 2.0 or 2.1 export would contain. */
function checkedJSON(document: unknown): string {
  const text = writeJSON(document);
  checkDocument(JSON.parse(text), false);
  return text;
}

/** Preserve every JSON field, including private generation evidence. */
export function serializeOpenLoom(document: OpenLoomDocument): string {
  return checkedJSON(document);
}

/** Return a diagnostic without including story text, prompts, or node IDs. */
export function validateOpenLoom(document: unknown): ValidationResult {
  try {
    checkedJSON(document);
    return { valid: true };
  } catch (error) {
    if (!(error instanceof OpenLoomError)) throw error;
    const { code, location, message } = error;
    return { valid: false, error: { code, location, message } };
  }
}

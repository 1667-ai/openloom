import { visit } from "jsonc-parser";
import { OpenLoomError } from "./errors.js";

const encoder = new TextEncoder();
const limit = 64 * 1024 * 1024;

function checkSize(text: string): void {
  if (text.length > limit || encoder.encode(text).length > limit) {
    throw new OpenLoomError("size", "document", "Document exceeds 64 MiB");
  }
}

function checkScalar(value: unknown): void {
  if (typeof value === "number") {
    if (!Number.isFinite(value) || (Number.isInteger(value) && !Number.isSafeInteger(value))) {
      throw new OpenLoomError("syntax", "document", "Expected a finite number within JavaScript precision");
    }
  } else if (typeof value === "string" && /[\uD800-\uDFFF]/u.test(value)) {
    throw new OpenLoomError("syntax", "document", "Unpaired surrogate in JSON string");
  }
}

export function readJSON(input: string | Uint8Array): unknown {
  try {
    if (typeof input === "string") checkSize(input);
    else if (!(input instanceof Uint8Array)) throw new OpenLoomError("syntax", "document", "Expected JSON text or UTF-8 bytes");
    else if (input.byteLength > limit) throw new OpenLoomError("size", "document", "Document exceeds 64 MiB");
    const text = typeof input === "string" ? input
      : new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(input);
    const value: unknown = JSON.parse(text);
    // JSON.parse overwrites duplicate keys. Check decoded property names in each
    // object, including escaped spellings and fields in unknown extensions.
    const objects: Set<string>[] = [];
    visit(text, {
      onObjectBegin() { objects.push(new Set()); },
      onObjectEnd() { objects.pop(); },
      onObjectProperty(key) {
        checkScalar(key);
        const members = objects[objects.length - 1]!;
        if (members.has(key)) throw new OpenLoomError("duplicate_key", "document", "Duplicate JSON member");
        members.add(key);
      },
      onLiteralValue: checkScalar,
    });
    return value;
  } catch (error) {
    if (error instanceof OpenLoomError) throw error;
    throw new OpenLoomError("syntax", "document", "Invalid UTF-8, JSON, or nesting depth");
  }
}

// Check values before JSON.stringify can invoke toJSON or replace nonfinite numbers.
function checkValue(value: unknown): void {
  if (value === null || typeof value === "boolean") return;
  if (typeof value === "string" || typeof value === "number") return checkScalar(value);
  if (typeof value === "object" && !("toJSON" in value && typeof value.toJSON === "function")) {
    if (Array.isArray(value)) {
      for (const item of value) checkValue(item);
      return;
    }
    const prototype = Object.getPrototypeOf(value);
    if (prototype === null || prototype === Object.prototype) {
      for (const [key, item] of Object.entries(value)) {
        checkScalar(key);
        checkValue(item);
      }
      return;
    }
  }
  throw new OpenLoomError("syntax", "document", "Expected a plain JSON value");
}

export function writeJSON(value: unknown): string {
  try {
    checkValue(value);
    const text = JSON.stringify(value);
    checkSize(text);
    return text;
  } catch (error) {
    if (error instanceof OpenLoomError) throw error;
    throw new OpenLoomError("syntax", "document", "Cannot encode value as JSON");
  }
}

export type ErrorCode =
  | "size" | "syntax" | "duplicate_key" | "schema" | "identifier"
  | "reference" | "edges" | "cycle" | "roots" | "path" | "authorship"
  | "token_block" | "token_mismatch" | "version";

export interface Diagnostic {
  code: ErrorCode;
  location: string;
  message: string;
}

export type ValidationResult = { valid: true } | { valid: false; error: Diagnostic };

export class OpenLoomError extends Error implements Diagnostic {
  override readonly name = "OpenLoomError";

  constructor(public readonly code: ErrorCode, public readonly location: string, message: string) {
    super(message);
  }
}

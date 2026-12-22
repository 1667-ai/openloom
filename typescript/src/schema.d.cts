import type { ValidateFunction } from "ajv";
import type { OpenLoomDocument } from "./model.js";

export const current: ValidateFunction<OpenLoomDocument>;
export const future: ValidateFunction<OpenLoomDocument>;

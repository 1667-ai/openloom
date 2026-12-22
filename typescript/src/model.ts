/** Unknown fields stay on the original JSON objects for re-export. */
export type Fields = Record<string, unknown>;

/** A later 2.x revision can be read even when the SDK cannot export it. */
export interface OpenLoomDocument extends Fields {
  format: "open-loom";
  version: `2.${number}`;
  trees: Tree[];
  agents?: Record<string, Agent>;
  generator?: Fields & { name: string; version?: string };
  exportedAt?: string;
  extensions?: Fields;
}

export interface Agent extends Fields {
  type: "human" | "model";
  name: string;
  modelRef?: string;
  configuration?: Fields;
}

export interface Tree extends Fields {
  id: string;
  title: string;
  description?: string;
  mode?: string;
  systemContext?: string;
  createdAt?: string;
  updatedAt?: string;
  agents?: Record<string, Agent>;
  tags?: (Fields & { name: string; color?: string })[];
  rootNodeIds: string[];
  currentNodeId?: string;
  currentPath?: string[];
  nodes: Record<string, LoomNode>;
  edges: Edge[];
  extensions?: Fields;
}

export interface Edge extends Fields {
  id?: string;
  type: string;
  sources: (Fields & { nodeId: string; role?: string })[];
  targetNodeId: string;
  createdAt?: string;
  extensions?: Fields;
}

export interface TextBlock extends Fields {
  type: "text";
  text: string;
}

export interface ImageBlock extends Fields {
  type: "image";
  ref: string;
  mimeType: string;
  width?: number;
  height?: number;
  altText?: string;
}

export interface AudioBlock extends Fields {
  type: "audio";
  ref: string;
  mimeType: string;
  durationMs?: number;
  transcript?: string;
}

export type ContentBlock =
  | TextBlock
  | ImageBlock
  | AudioBlock
  | (Fields & { type: string });

export function isTextBlock(block: ContentBlock): block is TextBlock {
  return block.type === "text" && typeof block.text === "string";
}

export interface LoomNode extends Fields {
  id: string;
  content: ContentBlock[];
  author: Fields & { role: string; agentId?: string; name?: string };
  createdAt?: string;
  editedFrom?: string;
  meta?: Fields & {
    bookmarked?: boolean;
    bookmarkLabel?: string;
    pruned?: boolean;
    excluded?: boolean;
    tags?: string[];
    rating?: number;
    note?: string;
  };
  generation?: Generation;
  extensions?: Fields;
}

export interface Generation extends Fields {
  provider?: string;
  model?: string;
  parameters?: Fields;
  requestId?: string;
  requestedAt?: string;
  receivedAt?: string;
  latencyMs?: number;
  usage?: Fields;
  completionIndex?: number;
  contentHash?: string;
  parentHashes?: string[];
  hashAlgorithm?: string;
  rawResponse?: Fields;
  request?: RequestText;
  tokens?: TokenRecord;
  finishReason?: string;
}

export type RequestText =
  | { prompt: string; messages?: never }
  | { messages: { role: string; content: string }[]; prompt?: never };

export interface Token extends Fields {
  text: string;
  logprob?: number;
}

export interface TokenRecord extends Fields {
  block?: number;
  /** UTF-8 byte offset. Omit only when the record covers the whole block. */
  startByte?: number;
  items: (Token & { alternatives?: Token[] })[];
}

# Proposed changes to Open Loom 2.0

**Independent 2.1 draft by 1667.** Intrinsic Labs maintains the
[original 2.0 draft](upstream/spec.md) in Aspen Grove.
1667 proposes four optional fields. Intrinsic Labs has not approved this draft.

Use the 2.0 draft for all other requirements.
The words MUST, MUST NOT, SHOULD, and MAY have the meanings in
[section 2](upstream/spec.md#2-conformance-language).
The [examples](examples) contain synthetic data.

## Version selection

Keep `format` equal to `"open-loom"`.
For documents that follow this proposal, use the lowest applicable version.

| Fields in the document | Value of `version` |
| --- | --- |
| Only 2.0 fields, with or without extensions | `"2.0"` |
| At least one of the four fields below | `"2.1"` |

These version numbers apply to test files during review.
Two independent drafts can use the same version number.
Check the field definitions before you exchange draft files.

A 2.0 importer can ignore each addition.
An importer MUST accept unknown fields as specified in section 3.1.
An importer MUST preserve the complete `generation` object on re-export under section 5.
Importers SHOULD also preserve an unused `currentPath` if the path remains valid.

## 1. Selected path in a tree

Add `currentPath` to the tree object in section 4.

Two paths can end at the same node.
The [convergence example](examples/convergence.openloom) ends at the pier on both paths.
The selected path goes by road. The first path goes by canal.

```json
{
  "currentNodeId": "pier",
  "currentPath": ["home", "west", "pier"]
}
```

- `currentPath` is a nonempty array of node IDs in reading order.
- If an exporter writes `currentPath`, it MUST also write `currentNodeId`.
- The first ID MUST identify a root. The last ID MUST equal `currentNodeId`.
- Each pair of adjacent IDs MUST follow a continuation edge from a primary source to its target.
- An omitted source role means `primary`. A context source or annotation cannot supply a step.
- An exporter SHOULD omit the path if only one path leads to the selected node.

The path selects nodes. It does not distinguish parallel edges between the same two nodes.
It does not change sibling order or the first-parent rule in section 4.1.
If an importer cannot follow the path, it SHOULD report the loss of the selection.
It SHOULD use `currentNodeId` and the 2.0 traversal rules.

## 2. Token probabilities

Add `tokens` to the `generation` object in section 5.
All three additions to `generation` apply only to nodes with the role `model` or `mixed`.
An exporter MAY supply each field independently.

```json
{
  "tokens": {
    "block": 0,
    "startByte": 5,
    "items": [
      {"text": " over", "logprob": -0.6},
      {"text": " the", "logprob": -0.1}
    ]
  }
}
```

| Member of `tokens` | Rule |
| --- | --- |
| `block` | Optional integer. The index starts at zero in the full `content` array. The default is zero. The block MUST contain text of type `text`. |
| `items` | Required nonempty array of tokens in output order. |
| `startByte` | Optional nonnegative integer. Count UTF-8 bytes from the start of the decoded text block. |

Each token MUST have a nonempty `text` string.
A token MAY have a `logprob` number.
This number is the natural logarithm of the probability at that position.
It MUST be finite and at most zero.
If the probability is unavailable, omit `logprob`. Zero means a probability of one.

A token MAY have an `alternatives` array.
Each alternative has the same rules for `text` and `logprob`.
Keep the provider order. Keep the selected token if the provider included it.
Omit the array if the provider supplied no list.

### Text alignment

1. Join the token strings without a separator.
2. Encode the result and the block text as UTF-8. Keep all spaces and line endings.
3. If `startByte` is absent, the result MUST equal the entire block.
4. If `startByte` is present, the result MUST match a continuous range at that byte offset.

An explicit zero permits a partial record at the start of the block.
The range ends after the last recorded byte.
Do not count JSON escape characters, UTF-16 code units, or preceding nodes.

In the [continuations example](examples/continuations.openloom), the first space takes one byte.
The moon takes four bytes. The recorded text starts at byte five.
The final word lies outside the record.

Only record tokens that the source can identify exactly.
If an edit changes a token, do not assign its probability to the new text.
If the source splits a character across tokens, omit the affected tokens.
If no continuous range remains, omit `tokens`.
Keep separate requests and disjoint ranges in a source extension if necessary.
An importer SHOULD suppress highlighting for a range that fails the alignment check.

## 3. Request text

Add `request` to the `generation` object in section 5.
This object contains the recorded text input for one generation.
Use exactly one of these forms.

| Form | Example |
| --- | --- |
| A prompt string | `{"prompt":"From the pier I saw"}` |
| A nonempty array of messages | `{"messages":[{"role":"user","content":"When does the ferry leave?"}]}` |

Each message contains only a nonempty `role` string and a `content` string.
Keep the original roles, message order, and text.
The role identifies a provider message. It can differ from `author.role`.

An exporter MUST use the text that it sent.
It MUST NOT reconstruct the request from the current tree.
If the request needs other input types or fields, omit `request`.
For example, omit a request that needs an image or a tool call.
An exporter MUST NOT add headers, credentials, or transport settings.

### Privacy

A request can include system messages, private notes, and text outside the selected branch.
For a new export, the exporter MUST omit `request` unless the user chooses to include it.
Show the user which information the export can contain.
The [dialogue example](examples/dialogue.openloom) includes a system message.

A verbatim re-export can contain private material from the original file.
Before sharing, warn the user if the file contains request data.
If the user requests removal, create a separate copy for sharing.
Keep the original file intact. Remove the entire `request` object from the copy.
Review raw responses, system prompts, node content, and extensions for other copies.
Apply the version rule again. Identify the copy as a filtered export.

## 4. Finish reason

Add `finishReason` to the `generation` object in section 5.
The value is a nonempty string from the provider for that completion.
For example, a provider can return `"length"`.
Keep the exact string, including unknown values.
If the source gives no reason, omit the field.
An importer MUST NOT infer success or failure from an unknown value.

## Terms

These Technical Names apply to this proposal and its examples.

| Name | Meaning |
| --- | --- |
| Adapter | Software that converts files between formats. |
| Buffer | Text that a reader assembles along one path. |
| Continuation | An edge that connects an earlier node to a later node on a path. |
| Exporter | Software that writes an Open Loom document. |
| Extension | Data under a product key in `extensions`. |
| Importer | Software that reads an Open Loom document. |
| Node | One entry in a tree that contains content and author information. |
| Path | An ordered sequence of nodes from a root. |
| Provider | The service that receives a model request. |
| Re-export | An export of imported data without a request to change it. |
| Root | A node with no incoming continuation. |
| Round trip | Import of a file and subsequent export to the original format. |
| Token | A unit of text that a model processes. |
| Tree | A collection of nodes and edges. A tree can have more than one root or path to a node. |

The Technical Verbs *export*, *import*, and *re-export* refer to these operations.
The Technical Verb *validate* means to check a document against specified rules.
The Technical Name *validator* identifies the software that does these checks.
The Technical Name *agent* identifies a participant in an Open Loom tree.
The Technical Name *coding agent* identifies software that helps implement an adapter.

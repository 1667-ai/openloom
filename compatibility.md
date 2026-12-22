# Exchange files with other applications

A file can open correctly and lose information on the next export.
Test the saved file in the application that created the original.
The [terms in the proposal](spec.md#terms) apply to this guide.

## What we verified

The [Aspen Grove parser](https://github.com/intrinsic-labs/aspen-grove/blob/274ad996c55341b95cacbd9a6f5adb2b1312ff3e/src/application/services/open-loom/import/adapters.ts#L48-L73)
accepted the [original sample](upstream/buffer-versions.openloom) and all five [examples](examples).
The parser returned every JSON value unchanged.
Run [the parser test](tests/check_aspen_grove.sh) to repeat this check.

The [import operation](https://github.com/intrinsic-labs/aspen-grove/blob/274ad996c55341b95cacbd9a6f5adb2b1312ff3e/src/application/use-cases/ImportLoomTreeUseCase.ts#L283-L344)
saves selected node fields. It omits the original `generation` object.
The [export operation](https://github.com/intrinsic-labs/aspen-grove/blob/274ad996c55341b95cacbd9a6f5adb2b1312ff3e/src/application/services/open-loom/export-open-loom.ts)
builds a new object from local records.
We have no evidence of a complete round trip through the application.

The [reference adapters](adapters.md) support text trees from Loomsidian, Python Loom, and Webloom.
The [native checks](tests/check_native_adapters.sh) use Webloom's original file functions.
Both paths kept their text. The export kept the selected path.
The Python Loom sample retained 764 nodes and 321 chapters during conversion to Open Loom.
The Loomsidian tests use a synthetic note.
These checks do not cover the full editor interfaces.

## Format mappings

These mappings come from a review of the linked source files.
Each link fixes the source revision. The applications use their own file formats.
A mapping does not indicate that an application reads Open Loom.

| Source | Mapping | Risk of data loss |
| --- | --- | --- |
| [Python Loom](https://github.com/socketteer/loom/blob/91ca920551120ad4508540e8da057c0b94067afc/model.py#L1350-L1429) | Traverse nested children in order. Resolve each [completion](https://github.com/socketteer/loom/blob/91ca920551120ad4508540e8da057c0b94067afc/examples/openAI_formatted_response.json) by response ID and index. | A completion can include the prompt. Check the token range. Preserve memory rules and summary ranges in an extension. |
| [Loomsidian](https://github.com/cosmicoptima/loom/blob/afbb3519f10d668d4688c68370d7b9305c9f80dc/common.ts#L68-L84) | Map `parentId` to an edge and `current` to the selection. Keep bookmarks. | The file omits authorship and explicit sibling order. Document the fallback in section 8.3. Keep view settings in an extension. |
| [Helm](https://github.com/Shoalstone/helm/blob/1f5bcdfebc485123c47bd35bc13f952b631c8970/src/utils/fileSystem.ts#L542-L599) | Index the node array by ID. Use [childIds](https://github.com/Shoalstone/helm/blob/1f5bcdfebc485123c47bd35bc13f952b631c8970/src/types.ts#L1-L18) for order. Map the selection and bookmarks. | The tree has no author field. Report inferred roles. Exclude runtime locks and account settings. |
| [Wool](https://github.com/lyramakesmusic/wool/blob/5431b56d27a073f6aa5f85c309d89deb770dd63b/app.py#L152-L174) | Map `parent_id` and `focused_node_id` to the parent and selection. | The application marks the seed as `ai`. That label alone cannot establish how the seed originated. |
| [Weft](https://github.com/scottviteri/Weft/blob/f3ac7009df33e1d6da1b939ddaf88d1d0f4957f5/tree.py) | Read the bare root and nested children. Map aligned probabilities to `tokens`. | Keep `analysis` separate from the branch text. Detect this shape before the generic Python Loom fallback. |
| [MiniLoom](https://github.com/JD-P/miniloom/blob/b559337da9c3d9f8a9bedd7c8795acc94bc6508c/src/model.js#L150-L181) | Apply patches in path order. Keep the [rating and finish reason](https://github.com/JD-P/miniloom/blob/b559337da9c3d9f8a9bedd7c8795acc94bc6508c/src/model.js#L337-L360). Map true to 1 and false to −1. Omit a null rating. | A rewrite can change earlier text. Preserve the patch and original parent separately. Reject a failed patch. |
| [Webloom](https://github.com/lyramakesmusic/webloom/blob/a227fd5ee0d26aedddcd0493963ee91ec1a3d54d/tree.js#L427-L456) | Give each alternative parent a separate continuation edge. Map `selected_path` to `currentPath`. | A single parent can change the selected text. Webloom also requires coordinates on import. Preserve them in an extension. |
| [Open WebUI](https://github.com/open-webui/open-webui/blob/8f8ff29b4c6e869049ccc915b2d73ab5ff3f03d4/backend/open_webui/models/chats.py#L529-L613) | Prefer `history.messages`, `parentId`, `childrenIds`, and `currentId`. Use dialogue mode. | A flat transcript can omit alternate replies. Report any missing branches and unsupported message types. |
| [SillyTavern](https://github.com/SillyTavern/SillyTavern/blob/591f1ebe607ef8939317be695b4c6235b98ae4fc/public/scripts/swipe-picker.js#L126-L145) | Map each swipe to a sibling. Attach later turns only to the selected reply. | Keep `swipe_info` with its corresponding reply. A single chat file cannot establish links to all separate chats. |
| [1667](https://github.com/1667-ai/1667/blob/bf5be93e491f207fc667c4db41ac9eb8d1e0f251/shared/token-probabilities.ts#L54-L107) | [Check the original tokens](#1667-token-boundaries) before you convert the UTF-16 offset to a UTF-8 byte count. | One node can have [several requests](https://github.com/1667-ai/1667/blob/bf5be93e491f207fc667c4db41ac9eb8d1e0f251/shared/types.ts#L42-L49). Do not combine evidence from different requests. |
| [lync](https://github.com/deepfates/lync/blob/828a14017ea71519c510b0808a49d6382a36ed33/FORMAT.md) | [Check for retractions](#lync-retractions) before you map text events to nodes. Interpret ordered parents by event type. | A later event can prohibit the export of earlier text. Keep the original log separate. |

[Exoloom](https://exoloom.io/) advertises import and export.
We need an example export before we can specify a mapping.

## Rules for a text adapter

1. Preserve every root and the order of the children. Keep distinct IDs for identical replies.
2. In buffer mode, join the text on one path without separators. Preserve spaces and line endings.
   For [MiniLoom document versions](#miniloom-document-versions), first make a separate buffer copy.
3. In dialogue mode, preserve message boundaries and speaker order.
4. For simultaneous inputs, use one edge with primary and context sources.
5. For alternative paths, use separate continuation edges. Follow the selected path if available.
6. Keep edits separate from continuation edges. Update references when an ID changes.
7. Preserve unknown blocks, extension data, and generation evidence on re-export.
8. Report every fallback that changes authorship, selection, text, or topology.

### lync retractions

The Technical Name *payload* means the data in the `payload` field of a lync event.
Apply the [lync rules](https://github.com/deepfates/lync/blob/828a14017ea71519c510b0808a49d6382a36ed33/FORMAT.md#L98-L131) to all available events before export.
File order has no effect.

1. Exclude invalid events and damaged events. Report all events with the same ID but different body bytes.
   Exclude all such versions from the export and from retraction checks.
2. For each accepted event of a known kind, apply the rules for that exact kind.
3. For each accepted event of an unknown kind with `critical: true`, check each direct parent separately.
   Compare the two sets of author names. Each set contains the nonempty decoded strings in
   `author.actor`, `author.operator`, and `author.imported_by`.
4. If the sets have a common name, exclude that parent's payload from the entire export.
   This rule includes data in extensions. You can keep the parent ID for references.
   This check does not apply to more distant ancestors.

Repeat these checks each time you add events to the log.

### 1667 token boundaries

The [1667 alignment code](https://github.com/1667-ai/1667/blob/bf5be93e491f207fc667c4db41ac9eb8d1e0f251/shared/token-probabilities.ts#L183-L205)
can remove spaces from the first or last token and keep its original probability.
For example, the probability of `" over"` does not apply to `"over"`.
If you cannot verify an exact match with the original token, omit the token.
Keep one continuous range of complete tokens.
Set `startByte` to the number of UTF-8 bytes before the first retained token in the text block.
If no such range remains, omit `tokens`.

### MiniLoom document versions

For the [MiniLoom mapping in section 8.4](upstream/spec.md#84-miniloom-jd-pminihf), apply the patches from the root to each node.
Store the complete document as the text content of each node.
Keep the original patch in `extensions["miniloom"].patch`.
If the parent contains `A` and the child contains `AB`, read the child alone to get `AB`.
Do not join these two versions.

For an editor that joins text along a path, you can make a separate buffer copy.
Keep the original mapping intact.
If the child starts with the exact parent text, store only the added text in the new child.
In this example, the buffer joins `A` and `B` to give `AB`.
If a rewrite changes the prefix, create separate branches at the end of the common prefix.
Use `editedFrom` for known edit history.
Keep original boundaries and parent IDs in a source extension if the conversion changes them.

In the [rewrite example](examples/rewrite.openloom), the first version says “The boat was red. We boarded.”
The second says “The boat was blue. We boarded.”
Each path contains one copy of the sentence “We boarded.”
A reader that appends a complete document to its parent repeats the text.

### Context on one branch

The [context example](examples/context.openloom) uses a proposed `ai.1667` extension.
A note applies from `startNodeId` through the selected descendants.
The note stops before each node in `stopNodeIds` on that path.
Jo keeps the key on one branch. She loses it on the other.
An importer that ignores the extension still shows the correct story.

This experiment adds no field to the core format.
Before extending the core, test inheritance, stops, and merges in two independent applications.
Keep application rules for prompt placement, search, and token budgets separate.

## Evidence needed for a compatibility claim

Record both application versions and a synthetic input file.
Compare the original with the export after a save and reload.
Check every branch and its exact text. Check the selected path and all optional data.
List each field that the application changed or discarded.
A parser test alone establishes only that the parser accepts the file.

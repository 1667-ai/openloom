# Convert a tree between editors

Use the [Python package](python.md#install-from-a-checkout) to convert local JSON files.
The adapters support one text tree in buffer mode.
Keep the original file. Each editor can store different information.

## Convert a file

Run these commands from the repository root.
Use a new file name for the output. Shell redirection can erase an existing file.

```sh
openloom-convert --from loomsidian --to open-loom tests/native/loomsidian.json > note.openloom
openloom-check --json note.openloom
openloom-convert --from open-loom --to webloom note.openloom > graph.json
```

The command reads standard input if you omit the file name or use `-`.
It writes the converted document to standard output and warnings to standard error.
Exit code 0 indicates success. Exit code 1 indicates a read, write, or conversion error.
Exit code 2 indicates incorrect arguments.

## Choose a format

Use two different names from this table.
For conversion between two native formats, the adapter uses Open Loom as the intermediate format.

| Name | Input and output | What the adapter preserves |
| --- | --- | --- |
| `open-loom` | [Open Loom](spec.md) | The reader accepts 2.x. Native imports use 2.0 unless a field needs the proposed 2.1 draft. |
| `loomsidian` | [One exported note](tests/native/loomsidian.json) | Selection, parent links, bookmarks, collapsed and unread states, last visit times, and hoisted nodes. |
| `socketteer` | [Python Loom](tests/native/socketteer.json) | Ordered children, selection, known authors, tags, bookmarks, chapters, summaries, and the canonical list. |
| `webloom` | [Webloom](tests/native/webloom.json) | Multiple parents, selected route, positions, human and model roles, and model names. |

### Limits

- Loomsidian omits authorship. The adapter assigns `human` to roots and `mixed` to other nodes.
- Python Loom also accepts a bare node or array of nodes. The adapter supplies missing IDs.
- The Python Loom reader matches responses by ID and completion index.
  It keeps the model, finish reason, and token probabilities for an exact match to the node text.
  It omits alternatives, prompts, and raw responses.
- The adapter omits Python Loom timestamps that lack a time zone.
- Webloom supports alternate paths to one node. Other native exports reject trees with multiple parents.
- The adapter can add an empty root for a group of isolated nodes.
- Native exports combine text blocks without separators.
  They omit edit links, generation evidence, and unsupported extensions.
  JavaScript editors can reorder numeric node IDs.
- The adapters reject non-text blocks, annotation edges, and simultaneous inputs on native export.
  They also reject a graph when no single node order can preserve the order of its siblings.

**Privacy.** The adapters omit unknown native fields and application settings.
The resulting file can still contain private text, including chapter titles and summaries.
Review the warnings and the output before you share a file.

### Python Loom files

The Technical Name *compound node* means a Python Loom node that stores a tree in `masked_head`.
The adapter rejects these nodes because the visible text can omit entire branches.
Before import, undo each hoist in Python Loom. Expand all compound nodes.

Python Loom locks the root when it opens a file.
The adapter adds an empty root if the tree has one node or several roots.
It also adds an empty root if the original root contains text.
You can then edit the original text in Python Loom.

The adapter keeps custom tag names and their scope.
The Technical Name *scope* identifies the set of nodes to which a tag applies.
The `socketteer-loom` extension stores custom scopes in `tagScopes`.
If a custom tag has no definition, the adapter applies it only to the node that has the tag.
Python Loom supplies its own definitions for built-in tags.
The adapter omits custom icons, key assignments, and display settings.

Python Loom can [change text when it opens a file](https://github.com/socketteer/loom/blob/91ca920551120ad4508540e8da057c0b94067afc/util/util_tree.py#L334-L362).
The adapter gives a warning if the text contains `<p>` or `</p`.
The second check also applies to `</pre>`.
The exported file keeps the original text. Check the text in the editor before you save it.

## Use the Python interface

```python
from pathlib import Path
import json

from openloom_format import serialize_openloom
from openloom_format.adapters import convert

source = json.loads(Path("tests/native/webloom.json").read_bytes())
document, warnings = convert(source, "webloom", "open-loom")
text = serialize_openloom(document)
```

The function returns a dictionary and a list of warning strings.
Handle `AdapterError` for unsupported conversions and `InvalidExport` for invalid documents.
The [terms in the proposal](spec.md#terms) apply to this guide.

## Repeat the checks

Run the offline checks in a checkout with the Python package.

```sh
python3 -m unittest discover -s tests -p test_adapters.py -v
```

The optional [native format check](tests/check_native_adapters.sh) needs Node.js 20 or later and an authenticated GitHub CLI.
It downloads the [Webloom tree functions](https://github.com/lyramakesmusic/webloom/blob/a227fd5ee0d26aedddcd0493963ee91ec1a3d54d/tree.js)
and the [Python Loom sample](https://github.com/socketteer/loom/blob/91ca920551120ad4508540e8da057c0b94067afc/data/loom_demo.json).
The script checks both files against stored SHA-256 values before execution.

```sh
./tests/check_native_adapters.sh
```

The check compares route text and selection through the Webloom import and export functions.
It also verifies that the Python Loom import retains 764 nodes and 321 chapter records.
The return conversion checks the `choice` tag definition and its use on 21 nodes.
It does not run the editor interfaces or test a complete save and reload in each application.

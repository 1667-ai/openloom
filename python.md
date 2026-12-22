# Open Loom for Python

Use `openloom_format` to read, check, and write Open Loom JSON in a Python application.
The package includes the schema. The reader and the writer work offline.

## Install from a checkout

Use Python 3.11 or later. Run these commands from the repository root.

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install .
openloom-check --json examples/continuations.openloom
```

The distribution name is `openloom-format`. The Python import name is `openloom_format`.
The package named `openloom` on PyPI belongs to a different project.

## Read and write a tree

This example selects the second branch. It leaves the original file intact.

```python
from pathlib import Path
from openloom_format import parse_openloom, serialize_openloom

source = Path("examples/continuations.openloom")
document = parse_openloom(source.read_bytes())
tree = document["trees"][0]
tree["currentNodeId"] = "sky"
result = serialize_openloom(document)
Path("selected.openloom").write_bytes(result.encode("utf-8"))
```

For a tree with several paths to one node, check `currentPath` when you change the selection.
The writer checks the path and preserves the order of the edges.

## Handle an invalid document

```python
from openloom_format import InvalidExport, validate_openloom

try:
    validate_openloom(document)
except InvalidExport as error:
    print(error.code, error.location, str(error))
```

For example, a missing parent gives the code `reference`.
The location identifies the field by position. Positions start at zero.
Use the code for program decisions. The message can change.

## Functions

| Call | Result |
| --- | --- |
| `parse_openloom(text)` | Read a string or UTF-8 bytes. Return a Python dictionary. |
| `validate_openloom(document)` | Check an export. Return `None` on success. |
| `serialize_openloom(document)` | Check an export. Return compact JSON text. |
| `schema_text()` | Return the export schema as a string. |

The reader accepts 2.0, the proposed 2.1, and later 2.x files that satisfy the known structural rules.
It keeps unknown fields. The export checks accept only 2.0 and the proposed 2.1.
Use the lowest version that supports all fields in the file.

The functions accept JSON values only. Use strings for object keys and lists for arrays.
Each input and output file has a 64 MiB limit.
The reader rejects duplicate keys, invalid UTF-8, and nonfinite numbers.
The writer keeps recorded requests. A request can contain private text.
For a new export, include a request only if the user chooses to share it.

The `openloom-check` command and `python3 -m openloom_format` use the same export checks.
Use `--json -` to check a document from standard input without a file name.

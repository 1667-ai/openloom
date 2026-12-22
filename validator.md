# Validate an export

The validator checks local JSON files against the 2.0 draft and the [proposed 2.1 changes](spec.md).
Run it before sharing an export or accepting a change to an adapter.
The validator reads files without changing them. It makes no network requests.

## Set up the validator

Use Python 3.11 or later. Run these commands from the repository root.
The installation step needs access to the Python package index or a local package cache.

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r requirements.txt
```

## Check files

```sh
python3 check.py examples/rewrite.openloom
python3 check.py examples/*.openloom
python3 check.py --json examples/dialogue.openloom
python3 check.py --json - < examples/continuations.openloom
python3 check.py --help
```

| Argument | Effect |
| --- | --- |
| `FILE` | Read a local UTF-8 JSON file. Supply one or more files. |
| `-` | Read one document from standard input. Use this argument once at most. |
| `--json` | Write one JSON report to standard output. |
| `--version` | Show the validator version. |
| `-h`, `--help` | Show command help. |

In text mode, the validator writes successes to standard output and failures to standard error.
In JSON mode, read the report even if the command returns 1.
The validator uses no configuration files or prompts.

| Exit code | Meaning |
| --- | --- |
| 0 | All inputs passed. |
| 1 | At least one input failed a check or a read operation. |
| 2 | The command arguments are invalid. Read standard error. |

## Use a report in an agent or a test

```json
{
  "reportVersion": 1,
  "results": [
    {"input": "-", "valid": true},
    {
      "input": "broken.openloom",
      "valid": false,
      "error": {
        "code": "token_mismatch",
        "location": "trees[0].nodes[1].generation.tokens",
        "message": "expected full block coverage without startByte"
      }
    }
  ]
}
```

Each input has one result in argument order.
A failure gives the first error for that input. Use `code` for program decisions.
The message can change. The location uses zero-based positions.
For node and agent maps, count entries in file order.
For invalid JSON, the line and column start at one.

A report includes input file names. Use standard input to omit private file names.
The validator omits story text, prompts, and node IDs from diagnostics.

| Error codes | Action |
| --- | --- |
| `read`, `size` | Check the path, permissions, and 64 MiB input limit. |
| `syntax`, `duplicate_key` | Check UTF-8, JSON syntax, finite numbers, and duplicate object keys. |
| `schema` | Check required fields, types, timestamps, and allowed request fields. |
| `identifier`, `reference` | Check the ID mapping and references to other nodes. |
| `edges`, `cycle`, `roots`, `path` | Check continuation edges, roots, and selection. |
| `authorship` | Check the role of the node that has generation evidence. |
| `token_block`, `token_mismatch` | Check the text block, UTF-8 byte offset, and exact token text. |
| `version` | Use the lowest version that supports all fields in the file. |

## Coverage

The [JSON Schema](openloom.schema.json) checks the structure and field types.
Use a validator that supports JSON Schema Draft 2020-12.
The Python command adds checks across fields and uses the time zone in each timestamp.
It checks exports against the two draft versions only.
An importer still needs to accept later 2.x files under section 3.1.

The command does not open ZIP bundles, read media, authenticate evidence, or check application extensions.
It cannot verify user consent, remove secrets, or prove that another application preserves data.
An export can pass and still contain private text.

## Repeat the checks

Run the command tests from the repository root.

```sh
python3 -m unittest discover -s tests -v
```

To test the original parser, use Bun and an authenticated GitHub CLI.
The script downloads four TypeScript files at the [fixed Aspen Grove revision](upstream/README.md).
It runs the parser locally on the six sample files.

```sh
./tests/check_aspen_grove.sh
```

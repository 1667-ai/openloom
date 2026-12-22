# Test an Open Loom implementation

Run the same files through your own reader and writer on each change.
The suite checks for lost branches, changed text, missing evidence, and invalid exports.
It includes the original Aspen Grove example and [the draft examples](../examples).
The runner uses only the Python standard library. It makes no network requests.

## Run the suite in continuous integration

Use Python 3.11 or later. Run these commands from the repository root.
Install the [Python SDK](../python.md) for the first command.
Build the [TypeScript SDK](../typescript/README.md) for the second command.

```sh
python3 conformance/run.py
python3 conformance/run.py -- node typescript/conformance.mjs
```

For another application, supply its test command after `--`.
The runner preserves your working directory.
Use a fixed revision of the suite in continuous integration (CI).

```sh
python3 /path/to/openloom/conformance/run.py --json -- ./my-editor-test > results.json
```

The runner returns 0 if all cases pass.
It returns 1 for a failed case and 2 for a usage or launch error.
Use `--suite read` for the reader cases or `--suite export` for export cases.
The default runs both sets.

## Connect your application

Follow the [Python example](python_sdk.py) or the [TypeScript example](../typescript/conformance.mjs).
The runner starts one process per case. Each process has 30 seconds.

1. Read one document from standard input as UTF-8 bytes.
2. Run the application reader. Preserve fields that it does not display.
3. For an export case, run the application writer.
4. If the command receives `--read`, return the document from the reader without an export check.
5. On success, write one JSON document to standard output. Return 0.
6. On rejection, leave standard output empty. Return 1.
7. For an application error, return a different exit code.

The Python and TypeScript examples return 2 for an unexpected exception or an input error.
Handle these failures in your test command.
An unhandled exception can return 1 and cause an invalid input case to pass.

Send diagnostics to standard error. The runner omits process output from reports.
The reader cases include a later 2.x document with unknown fields.
The export cases require 2.0 or the proposed 2.1.
The runner compares JSON values. It ignores object key order and formatting.
It checks array order, IDs, text, and unknown fields.
If your application assigns local IDs, map them back before comparison.

## Read the report

`--json` produces one object with `reportVersion`, `failed`, and `results`.
Each result gives the case name and mode. A failed result includes `failure`.

| Failure | Meaning |
| --- | --- |
| `changed_document` | A value changed during the round trip. |
| `accepted_invalid` | The application accepted a damaged or unsupported file. |
| `rejected_valid` | The application rejected a supported file. |
| `partial_output` | The application wrote output after rejection. |
| `invalid_output` | The output was invalid UTF-8 or JSON, or contained a duplicate key. |
| `command_failed` | The process returned an unexpected status. |
| `timeout` | The process exceeded the time limit. |

Use [the case definitions](cases.py) to reproduce a failure.
A successful result covers the sample cases only.
Check native application behavior separately with the [adapter guide](../adapters.md).

## Check the development packages

Use an isolated checkout with Python 3.12, `uv`, Node.js 22 or later, and npm.
Run the package check from the repository root.

```sh
./scripts/check_packages.sh
```

The script builds the Python source distribution, wheel, and npm archive.
It installs them in temporary directories. It runs both test suites and both sets of conformance checks.
The script also tests conversion and the Model Context Protocol (MCP) server.
It prints the paths of the packages and reports. It does not publish them.

For the optional network checks, install the Python SDK first.
Use Node.js, Bun, and an authenticated GitHub CLI.
These checks fetch source files from fixed revisions.

```sh
./tests/check_aspen_grove.sh
./tests/check_native_adapters.sh
```

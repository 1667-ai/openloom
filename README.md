# Open Loom interchange proposal

Open Loom is a JSON file format for branching conversations and fiction.
It lets a reader open a tree in another editor and explore alternate continuations.

**1667 maintains this independent 2.1 draft.** Intrinsic Labs maintains the
[original Open Loom 2.0 draft](upstream/spec.md) in Aspen Grove.
This proposal has no upstream approval or stable release.
See [Aspen Grove issue 94](https://github.com/intrinsic-labs/aspen-grove/issues/94) for the original request.

## Choose an integration

| I want to | Start here |
| --- | --- |
| Read and write files in a JavaScript or TypeScript project | [TypeScript SDK](typescript/README.md) |
| Read and write files in a Python project | [Python SDK](python.md) |
| Convert a Loomsidian, Python Loom, or Webloom file | [Reference adapters](adapters.md) |
| Check an export without uploading it | [Offline validator](validator.md) |
| Test an implementation in continuous integration | [Conformance suite](conformance/README.md) |
| Let an agent inspect, validate, and convert files | [Local MCP server](mcp.md) |

These are development packages. Install them from this checkout.
Both software development kits (SDKs) read later 2.x documents that satisfy the known structural rules.
The writers check 2.0 and the proposed 2.1.

## Add support to an editor

1. Start with the [2.0 buffer example](upstream/buffer-versions.openloom).
2. Find the nearest [application mapping](compatibility.md).
3. Test an import and export with the [example files](examples).
4. [Validate the export locally](validator.md).
5. Reopen the result in the original editor. Compare every branch with the source.

If you use `uv`, try the validator from the repository root.
The first run can download the Python packages.

```sh
uv run --no-project --with-requirements requirements.txt python check.py --json - < examples/dialogue.openloom
```

For help from a coding agent, give it the [integration guide](skills/openloom-integration/variants/agent-agnostic.md)
and the path to this checkout. Agents that support skills can use [openloom-integration](skills/openloom-integration/SKILL.md).
The [JSON Schema](openloom.schema.json) works separately from the command-line validator.

## Proposed changes

The [2.1 proposal](spec.md) adds four optional fields.
Use 2.0 for files that need none of them.

| Field | Purpose | Example |
| --- | --- | --- |
| `currentPath` | Reopen the selected route to a shared node. | [Two routes](examples/convergence.openloom) |
| `generation.tokens` | Keep token probabilities for a full text block or part of it. | [Two continuations](examples/continuations.openloom) |
| `generation.request` | Keep the exact prompt or text messages when the user chooses to include them. | [Dialogue](examples/dialogue.openloom) |
| `generation.finishReason` | Keep the reason that the provider stopped generation. | [Completion](examples/continuations.openloom) |

The [rewrite example](examples/rewrite.openloom) uses existing edit history.
The [context example](examples/context.openloom) keeps branch-specific notes in an extension.
Both files use 2.0.

## Review a change

Use a synthetic file that shows the problem. Keep private user exports out of issues and tests.
Describe what an older reader will display and which data it can lose.
Include the expected result after a save, reload, and export.
Run the [package and interoperability checks](conformance/README.md#check-the-development-packages).

Before a stable release, we want results from two independent applications.
A result must identify the tested versions, file, direction, and any loss of data.
The [compatibility guide](compatibility.md) separates parser results from proposed mappings.

## License and origin

[Apache License 2.0](LICENSE) applies to this repository.
The [source record](upstream/README.md) identifies the original files and their revision.
The proposal, mappings, validator, and new examples are separate work by 1667.

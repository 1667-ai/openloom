#!/bin/sh
# Build the distributions and check them outside the source checkout.
set -eu
cd "$(dirname "$0")/.."
root=$PWD
work=$(mktemp -d "${TMPDIR:-/tmp}/openloom-check.XXXXXXXX")
destination="$work/packages"
mkdir "$destination" "$work/consumer"
uv build --out-dir "$destination"
uv venv --python 3.12 "$work/venv"
. "$work/venv/bin/activate"
set -- "$destination"/*.whl
uv pip install --python "$work/venv/bin/python" "$1[mcp]"

(
    cd typescript
    npm ci --no-fund --no-audit
    npm test
    npm pack --ignore-scripts --pack-destination "$destination"
)

python -m unittest discover -s tests -v
(
    cd "$work/consumer"
    npm install --ignore-scripts --no-fund --no-audit "$destination"/*.tgz
    cp "$root/typescript/conformance.mjs" .
    python "$root/conformance/run.py" --json > "$work/python.json"
    python "$root/conformance/run.py" --json -- node conformance.mjs > "$work/typescript.json"
    openloom-convert --from webloom --to open-loom "$root/tests/native/webloom.json" > current.openloom
    openloom-check --json current.openloom
    python -c 'from mcp import Client, StdioServerParameters
import asyncio
async def check():
    async with Client(StdioServerParameters(command="openloom-mcp"), read_timeout_seconds=20) as client:
        names = {tool.name for tool in (await client.list_tools()).tools}
        assert {"convert_loom", "inspect_openloom", "validate_openloom"} <= names, names
asyncio.run(check())'
)
echo "Packages: $destination"
echo "Reports: $work/python.json $work/typescript.json"

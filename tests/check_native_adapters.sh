#!/bin/sh
# Optional network check against the two revisions documented in adapters.md.
set -eu
cd "$(dirname "$0")/.."
directory=$(mktemp -d /tmp/openloom-native.XXXXXXXX)
webloom=a227fd5ee0d26aedddcd0493963ee91ec1a3d54d
socketteer=91ca920551120ad4508540e8da057c0b94067afc
gh api -H 'Accept: application/vnd.github.raw+json' \
    "repos/lyramakesmusic/webloom/contents/tree.js?ref=$webloom" > "$directory/tree.js"
gh api -H 'Accept: application/vnd.github.raw+json' \
    "repos/socketteer/loom/contents/data/loom_demo.json?ref=$socketteer" > "$directory/demo.json"

python3 - "$directory" <<'PY'
from hashlib import sha256
from pathlib import Path
import sys

directory = Path(sys.argv[1])
files = {
    "tree.js": "81e1f6160794e5bd728be002d85664e10340662feed01215104bd039c3b9c732",
    "demo.json": "8f7dabe863089fcbd5c075aa176c7b976bafc04034b72a7a3369ba86aba0edae",
}
for name, digest in files.items():
    if sha256((directory / name).read_bytes()).hexdigest() != digest:
        sys.exit(f"Unexpected content in {name}")
PY

python3 -m openloom_format.convert --from open-loom --to webloom \
    examples/convergence.openloom > "$directory/graph.json"
node - "$directory" <<'JS'
const fs = require("node:fs");
const assert = require("node:assert/strict");
const vm = require("node:vm");
const directory = process.argv[2];
const editor = { activeGenerations: new Set() };
vm.runInNewContext(fs.readFileSync(directory + "/tree.js", "utf8"), editor);
const tree = editor.importTree(fs.readFileSync(directory + "/graph.json", "utf8"));
const current = tree.selected_node_id;
assert.equal(editor.getFullText(tree.nodes, current, tree.selected_path), "We followed the road to the pier.");
assert.equal(editor.getFullText(tree.nodes, current), "We followed the canal to the pier.");
fs.writeFileSync(directory + "/saved.json", editor.exportTree(tree));
JS
python3 -m openloom_format.convert --from webloom --to open-loom \
    "$directory/saved.json" > "$directory/routes.openloom"
python3 -m openloom_format.convert --from socketteer --to open-loom \
    "$directory/demo.json" > "$directory/demo.openloom"
python3 -m openloom_format.convert --from open-loom --to socketteer \
    "$directory/demo.openloom" > "$directory/restored.json"
python3 -m openloom_format "$directory/routes.openloom" "$directory/demo.openloom"
python3 - "$directory" <<'PY'
import json
from pathlib import Path
import sys

from openloom_format import parse_openloom

directory = Path(sys.argv[1])
routes = parse_openloom((directory / "routes.openloom").read_bytes())["trees"][0]
if routes["currentPath"] != ["home", "west", "pier"] or len(routes["edges"]) != 4:
    sys.exit("Webloom changed the selected route or lost edges")
demo = parse_openloom((directory / "demo.openloom").read_bytes())["trees"][0]
if len(demo["nodes"]) != 764 or len(demo["extensions"]["socketteer-loom"]["chapters"]) != 321:
    sys.exit("Python Loom lost nodes or chapters")
restored = json.loads((directory / "restored.json").read_bytes())
if restored["root"]["id"] != demo["rootNodeIds"][0]:
    sys.exit("Python Loom added a second empty root")
if restored.get("tags", {}).get("choice", {}).get("scope") != "node":
    sys.exit("Python Loom lost the choice tag definition")
pending = [restored["root"]]
choices = 0
while pending:
    node = pending.pop()
    choices += "choice" in node["tags"]
    pending.extend(node["children"])
if choices != 21:
    sys.exit("Python Loom lost choice tags")
PY

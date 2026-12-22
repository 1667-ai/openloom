#!/bin/sh
# Use the original parser in a temporary directory. Leave the app unchanged.
set -eu
cd "$(dirname "$0")/.."
commit=274ad996c55341b95cacbd9a6f5adb2b1312ff3e
source_path=src/application/services/open-loom
directory=$(mktemp -d /tmp/openloom-aspen.XXXXXXXX)
mkdir "$directory/import"
for file in format.ts import/detect.ts import/adapters.ts import/parse-loom-import.ts
do
    gh api -H 'Accept: application/vnd.github.raw+json' \
        "repos/intrinsic-labs/aspen-grove/contents/$source_path/$file?ref=$commit" \
        > "$directory/$file"
done
bun tests/aspen_grove.ts "$directory" upstream/buffer-versions.openloom examples/*.openloom

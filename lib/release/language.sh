#!/bin/sh

set -e

MUOS_REPO_ROOT=${MUOS_REPO_ROOT:?MUOS_REPO_ROOT is required}

SOURCE_JSON="$MUOS_REPO_ROOT/frontend/common/generated/language.json"
RESULT_JSON="$MUOS_REPO_ROOT/language/mux/en.json"

sh "$MUOS_REPO_ROOT/frontend/tooling/generate.sh"
cmp -s "$SOURCE_JSON" "$RESULT_JSON" || cp "$SOURCE_JSON" "$RESULT_JSON"

printf "Generated translations JSON: %s\n" "$RESULT_JSON"

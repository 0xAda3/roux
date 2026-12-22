#!/bin/sh
set -eu

SCRIPT_DIR=$(CDPATH='' cd "$(dirname "$0")" && pwd)
DEVICE_ROOT=${ROUX_ROOT:-$SCRIPT_DIR/../../..}/device

for PACKAGE in "$DEVICE_ROOT"/*/files/package; do
	[ -d "$PACKAGE" ] || continue
	DEVICE=$(basename "$(dirname "$PACKAGE")")
	TEMPORARY=$PACKAGE/SHA256SUMS.tmp

	(
		cd "$PACKAGE"
		find . -type f ! -name 'SHA256SUMS*' -print |
			sed 's#^\./##' |
			LC_ALL=C sort |
			while IFS= read -r FILE; do
				sha256sum "$FILE"
			done
	) >"$TEMPORARY"

	mv "$TEMPORARY" "$PACKAGE/SHA256SUMS"
	chmod 0755 "$PACKAGE/SHA256SUMS"

	(
		cd "$PACKAGE"
		sha256sum -c SHA256SUMS >/dev/null
	)

	printf 'Updated %s\n' "$DEVICE"
done

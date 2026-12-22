#!/bin/sh

ROUX_CHECK_SOURCE() {
	[ -f "$1" ] && [ -s "$1" ] || return 1
	[ -n "$SHA256" ] || ROUX_DIE "$NAME has no SHA256 for $FILE"
	ROUX_ACTUAL_SHA=$(sha256sum <"$1") || return 1
	ROUX_ACTUAL_SHA=${ROUX_ACTUAL_SHA%% *}
	[ "$ROUX_ACTUAL_SHA" = "$SHA256" ] && return 0
	if python3 -I "$ROUX_ROOT/lib/build/sources.py" verify "$1" "$SHA256" 2>/dev/null; then
		ROUX_LOG "$FILE from $2 was packed again upstream, and its files match the recipe's, so Roux uses it"
		return 0
	fi
	printf 'Checksum mismatch for %s from %s\n  Expected: %s\n  Received: %s\n' "$FILE" "$2" "$SHA256" "$ROUX_ACTUAL_SHA" >&2
	return 1
}

ROUX_DOWNLOAD() (
	ROUX_DL_URL=$1
	ROUX_DL_TMP=$(mktemp -d "$ROUX_SOURCES/.download.XXXXXXXX") || return 1
	ROUX_DL_PART=$ROUX_DL_TMP/archive
	trap 'rm -f "$ROUX_DL_PART"; rmdir "$ROUX_DL_TMP"' EXIT
	ROUX_DL_CURL=$ROUX_HOST/bin/curl
	if [ ! -x "$ROUX_DL_CURL" ] || ! "$ROUX_DL_CURL" --version >/dev/null 2>&1; then
		[ ! -e "$ROUX_DL_CURL" ] || ROUX_WARN "Roux's curl no longer runs, so the workstation curl downloads $FILE; ./roux rebuild host-curl"
		ROUX_DL_CURL=curl
	fi
	if ! "$ROUX_DL_CURL" --silent --show-error --fail --location --max-redirs 10 --proto =https --proto-redir =https --retry 5 \
		--connect-timeout 20 --speed-limit 1024 --speed-time 60 -o "$ROUX_DL_PART" "$ROUX_DL_URL"; then
		ROUX_GIT_ARCHIVE "$ROUX_DL_URL" "$ROUX_DL_PART" || return 1
		ROUX_DL_URL="git at $ROUX_DL_URL"
	fi
	ROUX_CHECK_SOURCE "$ROUX_DL_PART" "$ROUX_DL_URL" || return 1
	mv -f "$ROUX_DL_PART" "$ROUX_SOURCES/$FILE"
)

ROUX_GIT_ARCHIVE() (
	case $1 in
		https://codeload.github.com/*/*/tar.gz/*)
			ROUX_GA_PATH=${1#https://codeload.github.com/}
			ROUX_GA_REF=${ROUX_GA_PATH#*/*/tar.gz/}
			;;
		https://github.com/*/*/archive/*.tar.gz)
			ROUX_GA_PATH=${1#https://github.com/}
			ROUX_GA_REF=${ROUX_GA_PATH#*/*/archive/}
			ROUX_GA_REF=${ROUX_GA_REF%.tar.gz}
			;;
		*) return 1 ;;
	esac
	ROUX_GA_OWNER=${ROUX_GA_PATH%%/*}
	ROUX_GA_REPO=${ROUX_GA_PATH#*/}
	ROUX_GA_REPO=${ROUX_GA_REPO%%/*}
	[ -n "$(python3 -I "$ROUX_ROOT/lib/build/sources.py" tree "$SHA256" 2>/dev/null)" ] || return 1
	ROUX_LOG "GitHub's archive download failed, so Roux fetches $ROUX_GA_OWNER/$ROUX_GA_REPO at $ROUX_GA_REF with git"
	ROUX_GA_DIR=$(mktemp -d "$ROUX_SOURCES/.git.XXXXXXXX") || return 1
	trap 'rm -rf "${ROUX_GA_DIR:?}"' EXIT
	git -C "$ROUX_GA_DIR" init -q &&
		git -C "$ROUX_GA_DIR" fetch -q --depth 1 --no-tags "https://github.com/$ROUX_GA_OWNER/$ROUX_GA_REPO" "$ROUX_GA_REF" &&
		git -C "$ROUX_GA_DIR" archive --format=tar --prefix="$ROUX_GA_REPO/" FETCH_HEAD | gzip -n >"$2"
)

ROUX_FETCH() {
	[ -n "$FILE" ] || return 0
	ROUX_SOURCE_PATH=$ROUX_SOURCES/$FILE

	if [ -e "$ROUX_SOURCE_PATH" ]; then
		[ -f "$ROUX_SOURCE_PATH" ] || ROUX_DIE "$ROUX_SOURCE_PATH is not a regular file"
		ROUX_CHECK_SOURCE "$ROUX_SOURCE_PATH" "the local cache" && return 0
	fi

	if [ -n "${ROUX_MIRROR:-}" ]; then
		ROUX_LOG "Fetching $FILE from the mirror"
		ROUX_DOWNLOAD "${ROUX_MIRROR%/}/$FILE" && return 0
	fi

	if [ "${ROUX_UPSTREAM:-0}" = 1 ] && [ -n "$SOURCE" ]; then
		ROUX_LOG "Fetching $FILE from upstream"
		ROUX_DOWNLOAD "$SOURCE" && return 0
	fi

	ROUX_DIE "Could not fetch $FILE for $NAME"
}

ROUX_FETCH_ALL() {
	for ROUX_FA_NAME in $(ROUX_ALL_RECIPES); do
		ROUX_LOAD_RECIPE "$ROUX_FA_NAME"
		ROUX_FETCH
	done
}

ROUX_MIRROR_LIST() {
	for ROUX_ML_NAME in $(ROUX_ALL_RECIPES); do
		(
			ROUX_LOAD_RECIPE "$ROUX_ML_NAME"
			[ -z "$FILE" ] || printf '%s  %s\n' "$SHA256" "$FILE"
		)
	done | LC_ALL=C sort -u -k 2
}

ROUX_EXTRACT() {
	ROUX_EX_ARCHIVE=$1
	ROUX_EX_DEST=$2
	ROUX_EX_TMP=$ROUX_EX_DEST.extract

	for ROUX_EX_OLD in "$ROUX_EX_TMP" "$ROUX_EX_DEST"; do
		[ ! -d "$ROUX_EX_OLD" ] || chmod -R u+w "$ROUX_EX_OLD"
	done
	rm -rf "$ROUX_EX_TMP" "$ROUX_EX_DEST"
	mkdir -p "$ROUX_EX_TMP"
	case "$ROUX_EX_ARCHIVE" in
		*.tar | *.tar.* | *.tgz | *.tbz2 | *.txz) tar --no-same-owner -xf "$ROUX_EX_ARCHIVE" -C "$ROUX_EX_TMP" ;;
		*)
			mv "$ROUX_EX_TMP" "$ROUX_EX_DEST"
			cp "$ROUX_EX_ARCHIVE" "$ROUX_EX_DEST/"
			return 0
			;;
	esac

	set -- "$ROUX_EX_TMP"/*
	if [ $# -eq 1 ] && [ -d "$1" ]; then
		mv "$1" "$ROUX_EX_DEST"
		rmdir "$ROUX_EX_TMP"
	else
		mv "$ROUX_EX_TMP" "$ROUX_EX_DEST"
	fi
}

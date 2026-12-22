#!/bin/sh

ROUX_USE_TEMP() {
	TMPDIR=$(realpath -m -- "${ROUX_TEMP:-${ROUX_WORKSPACE:-$1/workspace}/tmp}")
	mkdir -p "$TMPDIR/ccache" || {
		printf 'Error: could not make %s for temporary files\n' "$TMPDIR" >&2
		return 1
	}
	case "$(stat -f -c %T "$TMPDIR")" in
		tmpfs | ramfs)
			printf 'Error: %s is held in memory, so choose a folder on a disk\n' "$TMPDIR" >&2
			return 1
			;;
	esac
	TMP=$TMPDIR
	TEMP=$TMPDIR
	TEMPDIR=$TMPDIR
	SQLITE_TMPDIR=$TMPDIR
	CCACHE_TEMPDIR=$TMPDIR/ccache
	JAVA_TOOL_OPTIONS="-Djava.io.tmpdir=$TMPDIR -XX:-UsePerfData"
	export TMPDIR TMP TEMP TEMPDIR SQLITE_TMPDIR CCACHE_TEMPDIR JAVA_TOOL_OPTIONS
}

ROUX_STORAGE_USABLE() {
	[ -n "$1" ] || return 0
	case "$1" in
		/*[!A-Za-z0-9._/@+-]*) printf '%s has a space or symbol that build systems break on.' "$1"; return 1 ;;
		/*) ;;
		*) printf '%s is not a full path starting with /.' "$1"; return 1 ;;
	esac
	mkdir -p "$1" 2>/dev/null && [ -w "$1" ] || { printf 'Roux cannot write to %s.' "$1"; return 1; }
	case "$(stat -f -c %T "$1")" in
		tmpfs | ramfs) printf '%s is held in memory, so choose a folder on a disk.' "$1"; return 1 ;;
	esac
}

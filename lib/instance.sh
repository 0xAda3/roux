#!/bin/sh

ROUX_ONE_INSTANCE() {
	ROUX_OI_CODE=0
	ROUX_OI_TEXT=$(python3 -I "$ROUX_ROOT/lib/instance.py" "$ROUX_ROOT" "$$" "$@" 2>&1) || ROUX_OI_CODE=$?
	case "$ROUX_OI_CODE" in
		0) return 0 ;;
		2)
			ROUX_INSTANCE=$$
			export ROUX_INSTANCE
			return 0
			;;
		1) ;;
		*) return 0 ;;
	esac
	if [ $# -eq 0 ] && [ -t 0 ] && [ -t 1 ]; then
		UI_MESSAGE "Roux is already running" "$ROUX_OI_TEXT" || :
	else
		printf 'Roux is already running\n\n%s\n' "$ROUX_OI_TEXT" >&2
	fi
	exit 1
}

ROUX_INSTANCE_PLACES() {
	[ "${ROUX_INSTANCE:-}" = "$$" ] || return 0
	printf 'workspace=%s\noutput=%s\ntemp=%s\nmemory=%s\ndisk=%s\npause=%s\n' "$ROUX_WORKSPACE" "$ROUX_OUT_ROOT" "$TMPDIR" \
		"$ROUX_MEMORY_RESERVE_MIB" "$ROUX_DISK_RESERVE_GIB" "$ROUX_PAUSE_MINUTES" >>"$ROUX_ROOT/.state/running"
	rm -f "$ROUX_ROOT/.state/stopped"
	setsid python3 "$ROUX_ROOT/lib/guard.py" "$ROUX_ROOT" "$$" </dev/null >/dev/null 2>&1 &
}

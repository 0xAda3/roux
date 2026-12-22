#!/bin/sh

LOAD_SETTINGS() {
	SETTINGS_ROOT=$(dirname "${MUOS_PROJECT_CONF:?MUOS_PROJECT_CONF is required}")
	. "$SETTINGS_ROOT/lib/core/config.sh"
	ROUX_READ_SETTINGS "$SETTINGS_ROOT"
}

PLATFORM_SETTING() {
	PLATFORM_SETTING_NAME=$1_$(printf '%s' "$2" | tr '[:lower:]-' '[:upper:]_')
	eval "PLATFORM_SETTING_VALUE=\${$PLATFORM_SETTING_NAME:-\${$1:-}}"
	case "$PLATFORM_SETTING_VALUE" in
		'' | *[!0-9]*) printf 'Error: %s for %s must be a whole number, not "%s"\n' "$1" "$2" "$PLATFORM_SETTING_VALUE" >&2; return 1 ;;
	esac
	printf '%s' "$PLATFORM_SETTING_VALUE"
}

#!/bin/sh

DEVICE_CONF_ROOT=${ROUX_ROOT:-$(CDPATH='' cd "${SCRIPT_ROOT:-$SCRIPT_DIR}/../.." && pwd)}
. "$DEVICE_CONF_ROOT/lib/device/devices.sh"

DEVICE_LOAD() {
	. "$DEVICE_CONF_ROOT/device/common/defaults.conf"
	[ ! -r "$DEVICE_CONF_ROOT/device/$1/device.conf" ] || . "$DEVICE_CONF_ROOT/device/$1/device.conf"
}

PLATFORM_OF() {
	DEVICE_ROWS "$DEVICE_CONF_ROOT" | awk -F '|' -v device="$1" 'toupper($2) == toupper(device) { print tolower($1); exit }'
}

EMULATOR_VARIANT() {
	[ -n "$1" ] || return 0
	PLATFORM_VALUE "$DEVICE_CONF_ROOT" "$1" ROUX_EMU_VARIANT
}

EMULATOR_VARIANTS() {
	for VARIANT_CONF in "$DEVICE_CONF_ROOT"/device/platform/*/platform.conf; do
		sed -n 's/^ROUX_EMU_VARIANT=//p' "$VARIANT_CONF"
	done | sort -u
}

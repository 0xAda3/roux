#!/bin/sh

# PLATFORM|DEVICE|ROOTFS PARTITION for each device/<device>/device.conf; the partition comes from the device's base kit.
DEVICE_ROWS() {
	DEVICE_ROWS_ROOT=$1
	for DEVICE_ROW_CONF in "$DEVICE_ROWS_ROOT"/device/*/device.conf; do
		DEVICE_ROW_NAME=$(basename "$(dirname "$DEVICE_ROW_CONF")")
		DEVICE_ROW_PLATFORM=$(sed -n 's/^DEVICE_PLATFORM=//p' "$DEVICE_ROW_CONF")
		[ -n "$DEVICE_ROW_PLATFORM" ] || continue
		DEVICE_ROW_KIT=$DEVICE_ROWS_ROOT/device/$DEVICE_ROW_NAME/base/layout.json
		DEVICE_ROW_PARTITION=
		[ ! -r "$DEVICE_ROW_KIT" ] || DEVICE_ROW_PARTITION=$(sed -n 's/^  "rootfs": *\([0-9]*\).*/\1/p' "$DEVICE_ROW_KIT")
		printf '%s|%s|%s\n' "$DEVICE_ROW_PLATFORM" "$DEVICE_ROW_NAME" "$DEVICE_ROW_PARTITION" | tr '[:lower:]' '[:upper:]'
	done | LC_ALL=C sort -t '|' -k 1,1 -k 2,2
}

CONF_VALUE() {
	[ ! -r "$1" ] || sed -n "s/^$2=//p" "$1" | tr -d "'\""
}

# One value from a platform's file, such as PLATFORM_VALUE ROOT a133 PLATFORM_CHIP
PLATFORM_VALUE() {
	CONF_VALUE "$1/device/platform/$(printf '%s' "$2" | tr '[:upper:]' '[:lower:]')/platform.conf" "$3"
}

# mksquashfs options for a platform's packs, which its kernels must be able to read
PLATFORM_PACK_OPTIONS() {
	case "$(PLATFORM_VALUE "$1" "$2" PLATFORM_PACK)" in
		zstd) printf '%s' '-comp zstd -Xcompression-level 19' ;;
		gzip) printf '%s' '-comp gzip -Xcompression-level 9' ;;
		*) printf '%s' '-comp lz4 -Xhc' ;;
	esac
}

ARCH_VALUE() {
	CONF_VALUE "$1/config/arch/$2.conf" "$3"
}

# TOOLCHAIN|PLATFORM|TUNE|CHIP for each platform that names an emulator toolchain
PLATFORM_XTOOLS() {
	for PLATFORM_XTOOL_CONF in "$1"/device/platform/*/platform.conf; do
		PLATFORM_XTOOL_ID=${PLATFORM_XTOOL_CONF%/platform.conf}
		PLATFORM_XTOOL_ID=${PLATFORM_XTOOL_ID##*/}
		PLATFORM_XTOOL_NAME=$(PLATFORM_VALUE "$1" "$PLATFORM_XTOOL_ID" PLATFORM_XTOOL)
		[ -z "$PLATFORM_XTOOL_NAME" ] || printf '%s|%s|%s|%s\n' "$PLATFORM_XTOOL_NAME" "$PLATFORM_XTOOL_ID" \
			"$(PLATFORM_VALUE "$1" "$PLATFORM_XTOOL_ID" PLATFORM_XTOOL_TUNE)" "$(PLATFORM_VALUE "$1" "$PLATFORM_XTOOL_ID" PLATFORM_CHIP)"
	done
}

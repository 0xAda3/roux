#!/bin/sh

ROUX_UPDATE_DIR() {
	printf '%s' "$ROUX_WORKSPACE/update"
}

ROUX_UPDATE_TARGET() {
	printf '%s' "${ROUX_PLATFORM:-$ROUX_ARCH}"
}

ROUX_UPDATE_LAST() {
	ROUX_UL_FILE=$(ROUX_UPDATE_DIR)/.last-$(ROUX_UPDATE_TARGET)
	[ ! -r "$ROUX_UL_FILE" ] || cat "$ROUX_UL_FILE"
}

ROUX_UPDATE_RELEASE() {
	printf '%s-%s\n' "$ROUX_RELEASE_VERSION" "$ROUX_RELEASE_CODENAME" |
		awk -F - -v OFS=- '{ for (i = 2; i <= NF; i++) $i = substr($i, 1, 1) tolower(substr($i, 2)); print }'
}

ROUX_UPDATE_SINCE() {
	awk -F '\t' -v since="$1" -v arch="$ROUX_ARCH" -v platform="${ROUX_PLATFORM:-}" '
		$1 >= since && $2 == "built" && $5 == "target" && $6 == arch && ($7 == "" || $7 == platform) && !seen[$3]++ { print $3 }
	' "$ROUX_OUT_ROOT/history.tsv" 2>/dev/null
}

ROUX_UPDATE_KEEP() {
	(
		ROUX_LOAD_RECIPE "$1"
		[ "$KIND" = target ] && [ "${BUILD_ONLY:-0}" = 0 ]
	)
}

ROUX_UPDATE_LINKS() {
	find "$1" -type l | while IFS= read -r ROUX_UK_LINK; do
		ROUX_UK_TARGET=$(readlink "$ROUX_UK_LINK")
		case "$ROUX_UK_TARGET" in
			/*) ROUX_UK_RESOLVED=$1$ROUX_UK_TARGET ;;
			*) ROUX_UK_RESOLVED=$(dirname "$ROUX_UK_LINK")/$ROUX_UK_TARGET ;;
		esac
		rm -f "$ROUX_UK_LINK"
		if [ -f "$ROUX_UK_RESOLVED" ]; then
			cp -p "$ROUX_UK_RESOLVED" "$ROUX_UK_LINK"
		else
			printf 'Left out %s, a link to %s that the device already has\n' "${ROUX_UK_LINK#"$1"}" "$ROUX_UK_TARGET"
		fi
	done
}

ROUX_UPDATE_ONLY() {
	find "$1" -type f | while IFS= read -r ROUX_UO_FILE; do
		ROUX_UO_KEEP=0
		while IFS= read -r ROUX_UO_PATTERN; do
			# shellcheck disable=SC2254
			case "${ROUX_UO_FILE#"$1/"}" in $ROUX_UO_PATTERN) ROUX_UO_KEEP=1 ;; esac
		done <"$2"
		[ "$ROUX_UO_KEEP" = 1 ] || rm -f "$ROUX_UO_FILE"
	done
}

ROUX_UPDATE_ADD() {
	unzip -q -o "$1" 'opt/muos/update/hold/*' -d "$2" || ROUX_DIE "$1 is not an update made by this version of Roux"
	for ROUX_UA_BUILD in "$2"/opt/muos/update/hold/*/root/opt/muos/config/system/build; do
		[ "$(cat "$ROUX_UA_BUILD")" = "$3" ] || ROUX_DIE "$1 has build $(cat "$ROUX_UA_BUILD") and this update has $3, so make both again"
	done
}

ROUX_UPDATE() {
	ROUX_UP_SINCE=
	ROUX_UP_NAME=
	ROUX_UP_SCRIPT=
	ROUX_UP_ADD=
	ROUX_UP_ALL=0
	ROUX_UP_ONLY=
	set -- "$@" --end
	while [ "$1" != --end ]; do
		case "$1" in
			--since) ROUX_UP_SINCE=$2; shift 2 ;;
			--name) ROUX_UP_NAME=$2; shift 2 ;;
			--script) ROUX_UP_SCRIPT=$2; shift 2 ;;
			--add) ROUX_UP_ADD=$2; shift 2 ;;
			--all) ROUX_UP_ALL=1; shift ;;
			--only) ROUX_UP_ONLY="$ROUX_UP_ONLY$2
"; shift 2 ;;
			-*) ROUX_DIE "Unknown update option $1" ;;
			*) set -- "$@" "$1"; shift ;;
		esac
	done
	shift

	if [ "$ROUX_UP_SINCE" = last ]; then
		ROUX_UP_SINCE=$(ROUX_UPDATE_LAST)
		[ -n "$ROUX_UP_SINCE" ] || ROUX_DIE "No update has been made for $(ROUX_UPDATE_TARGET) yet, so give --since a date"
	fi
	[ -z "$ROUX_UP_SINCE" ] || set -- "$@" $(ROUX_UPDATE_SINCE "$ROUX_UP_SINCE")
	[ "$#" -gt 0 ] || ROUX_DIE "Nothing to put in the update: name packages, or use --since DATE (or --since last)"
	[ -z "$ROUX_UP_SCRIPT" ] || [ -r "$ROUX_UP_SCRIPT" ] || ROUX_DIE "No update script at $ROUX_UP_SCRIPT"
	[ -z "$ROUX_UP_ADD" ] || [ -r "$ROUX_UP_ADD" ] || ROUX_DIE "No update at $ROUX_UP_ADD"

	ROUX_UP_BUILD=$(git -c safe.directory="$ROUX_REPO_ROOT/internal" -C "$ROUX_REPO_ROOT/internal" rev-parse --short HEAD) ||
		ROUX_DIE "Could not read the build ID from $ROUX_REPO_ROOT/internal"

	ROUX_UP_PACKAGES=
	for ROUX_UP_P in "$@"; do
		case " $ROUX_UP_PACKAGES " in *" $ROUX_UP_P "*) continue ;; esac
		ROUX_LOAD_RECIPE "$ROUX_UP_P"
		if ROUX_UPDATE_KEEP "$ROUX_UP_P"; then
			ROUX_UP_PACKAGES="$ROUX_UP_PACKAGES $ROUX_UP_P"
		else
			ROUX_LOG "Leaving out $ROUX_UP_P, which installs nothing on the device"
		fi
	done
	[ -n "$ROUX_UP_PACKAGES" ] || ROUX_DIE "None of those packages install anything on the device"
	ROUX_LOG "Update for $(ROUX_UPDATE_TARGET):$ROUX_UP_PACKAGES"

	ROUX_BUILD_MANY $ROUX_UP_PACKAGES

	ROUX_UP_DIR=$(ROUX_UPDATE_DIR)
	ROUX_UP_STAGE=$ROUX_UP_DIR/.stage-$(ROUX_UPDATE_TARGET)
	ROUX_UP_PART=$ROUX_UP_STAGE/opt/muos/update/hold/$ROUX_MESON_CPU_FAMILY
	ROUX_UP_ROOT=$ROUX_UP_PART/root
	rm -rf "$ROUX_UP_STAGE"
	mkdir -p "$ROUX_UP_ROOT"
	ROUX_COPY_PACKAGES "$ROUX_UP_ROOT" $ROUX_UP_PACKAGES

	case "$ROUX_UP_PACKAGES " in
		*" libretro-"*)
			[ -n "$ROUX_PLATFORM" ] || ROUX_DIE "Updates with libretro cores carry the core catalogue, which needs -p PLATFORM"
			ROUX_LOG "Assembling the $ROUX_PLATFORM rootfs for its complete core catalogue"
			ROUX_ROOTFS mustardos
			ROUX_UP_CATALOGUE=$(ROUX_ROOTFS_DIR mustardos)/opt/muos/share/info/manifest/core
			[ -d "$ROUX_UP_CATALOGUE" ] || ROUX_DIE "The assembled rootfs has no core catalogue"
			mkdir -p "$ROUX_UP_ROOT/opt/muos/share/info/manifest"
			cp -a "$ROUX_UP_CATALOGUE" "$ROUX_UP_ROOT/opt/muos/share/info/manifest/"
			;;
	esac

	ROUX_UPDATE_LINKS "$ROUX_UP_ROOT"
	if [ -n "$ROUX_UP_ONLY" ]; then
		printf '%s' "$ROUX_UP_ONLY" >"$ROUX_UP_PART/partial"
		ROUX_UPDATE_ONLY "$ROUX_UP_ROOT" "$ROUX_UP_PART/partial"
	fi
	find "$ROUX_UP_ROOT" -depth -type d -empty -delete
	[ -d "$ROUX_UP_ROOT" ] || ROUX_DIE "The packages left nothing to install"
	mkdir -p "$ROUX_UP_ROOT/opt/muos/config/system"
	printf '%s' "$ROUX_UP_BUILD" >"$ROUX_UP_ROOT/opt/muos/config/system/build"
	if [ -n "$ROUX_PLATFORM" ] && [ "$ROUX_UP_ALL" = 0 ]; then
		(cd "$ROUX_ROOT/device" && grep -lix "DEVICE_PLATFORM=$ROUX_PLATFORM" ./*/device.conf | cut -d / -f 2) >"$ROUX_UP_PART/devices"
	fi
	[ -z "$ROUX_UP_SCRIPT" ] || install -m 0755 "$ROUX_UP_SCRIPT" "$ROUX_UP_PART/script.sh"
	[ -z "$ROUX_UP_ADD" ] || ROUX_UPDATE_ADD "$ROUX_UP_ADD" "$ROUX_UP_STAGE" "$ROUX_UP_BUILD"
	sed "s/@VERSION@/${ROUX_RELEASE_VERSION}_$ROUX_RELEASE_CODENAME/" "$ROUX_ROOT/packages/files/update/install.sh" >"$ROUX_UP_STAGE/opt/update.sh"
	chmod 0755 "$ROUX_UP_STAGE/opt/update.sh"

	(cd "$ROUX_UP_STAGE" && find . -type f | sed 's|^\./||' | LC_ALL=C sort | while IFS= read -r ROUX_UP_FILE; do
		printf '%s  %s\n' "$(sha256sum <"$ROUX_UP_FILE" | cut -d ' ' -f 1)" "$ROUX_UP_FILE"
	done) >"$ROUX_UP_DIR/manifest.sha256.new"
	mv -f "$ROUX_UP_DIR/manifest.sha256.new" "$ROUX_UP_STAGE/manifest.sha256"

	ROUX_UP_STAMP=$(date '+%Y-%m-%d %H:%M:%S')
	ROUX_UP_FOR=$(ROUX_UPDATE_TARGET)-
	[ "$ROUX_UP_ALL" = 0 ] || ROUX_UP_FOR=$ROUX_ARCH-
	[ -z "$ROUX_UP_ADD" ] || ROUX_UP_FOR=
	ROUX_UP_FILE=$ROUX_UP_DIR/MustardOS-Patch-$ROUX_UP_FOR${ROUX_UP_NAME:-$(ROUX_UPDATE_RELEASE)}-$ROUX_UP_BUILD.muxupd
	rm -f "$ROUX_UP_FILE"
	(cd "$ROUX_UP_STAGE" && find . -type f | sed 's|^\./||' | LC_ALL=C sort | zip -q -X -9 "$ROUX_UP_FILE" -@) ||
		ROUX_DIE "Could not write $ROUX_UP_FILE"
	printf '%s\n' "$ROUX_UP_STAMP" >"$ROUX_UP_DIR/.last-$(ROUX_UPDATE_TARGET)"
	ROUX_UP_COUNT=$(($(wc -l <"$ROUX_UP_STAGE/manifest.sha256")))
	rm -rf "$ROUX_UP_STAGE"
	ROUX_LOG "Wrote $ROUX_UP_FILE ($ROUX_UP_COUNT files, $(du -h "$ROUX_UP_FILE" | cut -f 1))"
	ROUX_LOG "It installs on $ROUX_RELEASE_VERSION $ROUX_RELEASE_CODENAME only and changes the build ID to $ROUX_UP_BUILD"
	ROUX_LOG "Users copy it to the ARCHIVE folder on a storage card and install it from Applications > Archive Manager"
}

#!/bin/sh

. /opt/muos/script/var/ui.sh

WANT="@VERSION@"
HAVE="$(cat /opt/muos/config/system/version)"
DEVICE="$(cat /opt/muos/device/config/board/name)"
HOLD="/opt/muos/update/hold"
PART="$HOLD/$(uname -m)"

trap 'rm -rf "$HOLD"' EXIT

VERSION_NAME() {
	printf '%s' "$1" | tr '_' ' ' | awk '{ for (i = 2; i <= NF; i++) $i = substr($i, 1, 1) tolower(substr($i, 2)); print }'
}

REFUSE() {
	TASK_DETAIL "$1"
	TASK_PROMPT update_refused choice "Nope" "$1" "OK" "OK" >/dev/null
	TASK_ERROR "update_refused" "$1"
	exit 3
}

PLACE() {
	mkdir -p "${2%/*}" && mv -f "$1" "$2.update" || return 1
	case "$2" in
		/mnt/*) /opt/muos/script/system/replace.sh "$2.update" "$2" ;;
		*) mv -f "$2.update" "$2" ;;
	esac
}

[ "$HAVE" = "$WANT" ] ||
	REFUSE "This update is for $(VERSION_NAME "$WANT"). This device has $(VERSION_NAME "$HAVE"), so nothing was changed."

[ -d "$PART/root" ] && { [ ! -f "$PART/devices" ] || grep -qxF "$DEVICE" "$PART/devices"; } ||
	REFUSE "This update is for a different device, so nothing was changed."

cd "$PART/root" || exit 1
find . -type f >"$HOLD/files" || exit 1

while IFS= read -r FILE; do
	DEST="/${FILE#./}"
	[ -e "$DEST" ] || [ ! -f "$PART/partial" ] || continue
	PLACE "$FILE" "$DEST" || {
		rm -f "$DEST.update"
		exit 1
	}
done <"$HOLD/files"

if [ -f "$PART/script.sh" ]; then
	sh "$PART/script.sh" || exit 1
fi

TASK_DETAIL "The device will reboot in a few seconds"
cd / || exit 1
setsid sh -c 'while kill -0 "$1" 2>/dev/null; do sleep 1; done; exec /opt/muos/script/mux/quit.sh reboot frontend 3' \
	sh "$PPID" </dev/null >/dev/null 2>&1 3>&- 4>&- 5>&- 6>&- 7>&- 8>&- 9>&- &

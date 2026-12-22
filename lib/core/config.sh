#!/bin/sh

ROUX_READ_SETTINGS() {
	for ROUX_CF_FILE in "$1/config/local.conf" "$1/config/settings.conf"; do
		[ -r "$ROUX_CF_FILE" ] || continue
		while IFS= read -r ROUX_CF_LINE || [ -n "$ROUX_CF_LINE" ]; do
			case "$ROUX_CF_LINE" in [A-Z]*=*) ;; *) continue ;; esac
			ROUX_CF_KEY=${ROUX_CF_LINE%%=*}
			case "$ROUX_CF_KEY" in *[!A-Z0-9_]*) continue ;; esac
			eval "ROUX_CF_NOW=\${$ROUX_CF_KEY:-}"
			[ -z "$ROUX_CF_NOW" ] || continue
			ROUX_CF_VALUE=${ROUX_CF_LINE#*=}
			case "$ROUX_CF_VALUE" in
				*[\'\"\$]*) eval "$ROUX_CF_KEY=$ROUX_CF_VALUE" ;;
				*)
					ROUX_CF_VALUE=${ROUX_CF_VALUE%% #*}
					ROUX_CF_VALUE=${ROUX_CF_VALUE%"${ROUX_CF_VALUE##*[! 	]}"}
					eval "$ROUX_CF_KEY=\$ROUX_CF_VALUE"
					;;
			esac
		done <"$ROUX_CF_FILE"
	done
}

ROUX_SAVE_SETTING() {
	ROUX_SV_FILE=$1/config/local.conf
	case "$3" in
		*[\'\"\$\#]* | *' ' | ' '*) ROUX_SV_VALUE="'$(printf '%s' "$3" | sed "s/'/'\\\\''/g")'" ;;
		*) ROUX_SV_VALUE=$3 ;;
	esac
	touch "$ROUX_SV_FILE"
	{
		grep -v "^$2=" "$ROUX_SV_FILE" || :
		[ -z "$3" ] || printf '%s=%s\n' "$2" "$ROUX_SV_VALUE"
	} >"$ROUX_SV_FILE.new"
	mv -f "$ROUX_SV_FILE.new" "$ROUX_SV_FILE"
}

ROUX_JOIN_OLD_SETTINGS() {
	ROUX_JO_LOCAL=$1/config/local.conf
	if [ -f "$ROUX_JO_LOCAL" ] && grep -q '^[A-Z0-9_]*=\${[A-Z0-9_]*:-' "$ROUX_JO_LOCAL"; then
		sed "s/^\([A-Z0-9_]*\)=\\\${\1:-'\([^'\"\$#]*\)'}\$/\1=\2/" "$ROUX_JO_LOCAL" >"$ROUX_JO_LOCAL.new" && mv -f "$ROUX_JO_LOCAL.new" "$ROUX_JO_LOCAL"
	fi
	[ -d "$1/config/local" ] || return 0
	mkdir -p "$1/.state"
	[ ! -f "$1/config/local/.roux-root" ] || mv -f "$1/config/local/.roux-root" "$1/.state/root"
	for ROUX_JO_FILE in "$1/config/local/settings.conf" "$1/config/local/builder.conf"; do
		[ -f "$ROUX_JO_FILE" ] || continue
		touch "$ROUX_JO_LOCAL"
		grep '^[A-Z][A-Z0-9_]*=' "$ROUX_JO_FILE" | while IFS= read -r ROUX_JO_LINE; do
			grep -q "^${ROUX_JO_LINE%%=*}=" "$ROUX_JO_LOCAL" || printf '%s\n' "$ROUX_JO_LINE" >>"$ROUX_JO_LOCAL"
		done
		rm -f "$ROUX_JO_FILE"
	done
	rm -f "$1/config/local/.python-checked" "$1/config/local/.gitkeep"
	rmdir "$1/config/local" 2>/dev/null || :
}

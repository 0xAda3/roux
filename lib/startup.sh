#!/bin/sh

ROUX_SOURCES_TOOL() {
	ROUX_ST_CURL=$ROUX_HOST/bin/curl
	"$ROUX_ST_CURL" --version >/dev/null 2>&1 || ROUX_ST_CURL=curl
	ROUX_CURL=$ROUX_ST_CURL python3 -I "$ROUX_ROOT/lib/sources.py" "$@"
}

ROUX_CHECK_SOURCES() {
	if [ "${1:-}" = --upstream ]; then
		shift
		ROUX_SOURCES_TOOL upstream "$ROUX_SOURCES" "$@"
		return $?
	fi
	[ "$#" -eq 0 ] || USAGE
	ROUX_CS_SUMMARY=$(mktemp)
	ROUX_CS_CODE=0
	ROUX_SOURCES_TOOL hosts "$ROUX_OUT_ROOT" "$ROUX_CS_SUMMARY" >/dev/null || ROUX_CS_CODE=$?
	cat "$ROUX_CS_SUMMARY"
	ROUX_SOURCES_TOOL status "$ROUX_SOURCES" "$ROUX_OUT_ROOT" "$ROUX_CS_SUMMARY" >/dev/null || ROUX_CS_CODE=$?
	cat "$ROUX_CS_SUMMARY"
	rm -f "$ROUX_CS_SUMMARY"
	return "$ROUX_CS_CODE"
}

ROUX_STARTUP_RUN() {
	ROUX_SR_DIR=$1
	rm -f "$ROUX_SR_DIR/host.failed"
	{ ROUX_HOST_CHECK check >"$ROUX_SR_DIR/host.txt" 2>&1 || : >"$ROUX_SR_DIR/host.failed"; } &
	ROUX_SR_HOST=$!
	printf '>>> Checking source hosts\n'
	ROUX_SOURCES_TOOL hosts "$ROUX_OUT_ROOT" "$ROUX_SR_DIR/hosts.txt" || :
	printf '\n>>> Checking this machine\n'
	wait "$ROUX_SR_HOST" || :
	cat "$ROUX_SR_DIR/host.txt"
	printf '\n>>> Checking recipe sources\n'
	ROUX_SOURCES_TOOL status "$ROUX_SOURCES" "$ROUX_OUT_ROOT" "$ROUX_SR_DIR/sources.txt" || :
	printf '\n>>> Checking for package updates\n'
	python3 -I "$ROUX_ROOT/lib/recipes.py" toast "$ROUX_RECIPE_CACHE" "$ROUX_OUT_ROOT/updates.json" >"$ROUX_SR_DIR/updates.txt" 2>/dev/null || :
	cat "$ROUX_SR_DIR/updates.txt"
	return 0
}

ROUX_STARTUP_CHECK() {
	if [ "$ROUX_STARTUP_CHECK" != yes ]; then
		[ -z "${ROUX_UPDATED:-}" ] || UI_MESSAGE "Roux updated" "$ROUX_UPDATED"
		return 0
	fi
	ROUX_MENU_LOGS
	ROUX_SC_DIR=$ROUX_SESSION/startup
	mkdir -p "$ROUX_SC_DIR"
	UI_ACTION_COMMAND="./roux setup --check; ./roux check-sources"
	UI_RUN_ACTION "Startup check" ROUX_STARTUP_RUN "$ROUX_SC_DIR" || :
	unset UI_ACTION_COMMAND

	if [ -n "${ROUX_UPDATED:-}" ]; then
		ROUX_SC_TEXT="$ROUX_UPDATED"
		unset ROUX_UPDATED
	else
		ROUX_SC_TEXT="Roux: no new changes since it last started."
	fi
	if [ -f "$ROUX_SC_DIR/host.failed" ]; then
		ROUX_SC_HOST=$(grep -v '^✓' "$ROUX_SC_DIR/host.txt" | grep -v '^Roux builds the rest' | grep -v '^Host: ')
		ROUX_SC_TEXT="$ROUX_SC_TEXT

Host: this machine is missing what Roux needs to build:
$ROUX_SC_HOST"
	else
		ROUX_SC_TEXT="$ROUX_SC_TEXT

Host: $(sed -n 's/^Host: //p' "$ROUX_SC_DIR/host.txt") has everything Roux needs."
	fi
	[ ! -s "$ROUX_SC_DIR/hosts.txt" ] || ROUX_SC_TEXT="$ROUX_SC_TEXT

$(cat "$ROUX_SC_DIR/hosts.txt")"
	[ ! -s "$ROUX_SC_DIR/sources.txt" ] || ROUX_SC_TEXT="$ROUX_SC_TEXT

$(cat "$ROUX_SC_DIR/sources.txt")"
	[ ! -s "$ROUX_SC_DIR/updates.txt" ] || ROUX_SC_TEXT="$ROUX_SC_TEXT

Package updates: $(sed -n 2p "$ROUX_SC_DIR/updates.txt") ($(sed -n '3s/^Checked/checked/p' "$ROUX_SC_DIR/updates.txt"))"
	ROUX_SC_TEXT="$ROUX_SC_TEXT

Full log: ${UI_ACTION_LOG:-$UI_LOG_ROOT/latest.log}"
	UI_MESSAGE "Startup check" "$ROUX_SC_TEXT"
}

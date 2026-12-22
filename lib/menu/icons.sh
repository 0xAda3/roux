#!/bin/sh

ROUX_ICON_TOOL() {
	ROUX_IT_COMMAND=$1
	shift
	python3 -I "$ROUX_ROOT/lib/menu/icons.py" "$ROUX_IT_COMMAND" "$ROUX_ROOT" "$@"
}

# The shapes come from the MustardOS theme, and are kept so the menu can draw them without reading it again.
ROUX_ICON_SHAPES() {
	ROUX_IS_THEME=$ROUX_REPO_ROOT/internal/share/theme/MustardOS/glyph
	ROUX_IS_SAVED=$ROUX_ROOT/.state/icons.json
	[ -d "$ROUX_IS_THEME" ] || { [ -f "$ROUX_IS_SAVED" ]; return; }
	[ -f "$ROUX_IS_SAVED" ] && [ "$ROUX_IS_SAVED" -nt "$ROUX_IS_THEME" ] && [ "$ROUX_IS_SAVED" -nt "$ROUX_ROOT/lib/menu/icons.py" ] ||
		ROUX_ICON_TOOL read "$ROUX_IS_THEME" 2>/dev/null || [ -f "$ROUX_IS_SAVED" ]
}

ROUX_ICONS_COMMAND() {
	case "$#:${1:-}" in
		0:)
			if ROUX_ICON_TOOL installed; then
				printf 'The icon font is added. ./roux icons remove takes it away.\n'
			else
				printf 'The icon font is not added. ./roux icons add adds it for you alone.\n'
			fi
			;;
		1:add)
			ROUX_ICON_SHAPES || ROUX_DIE "The icons come from the MustardOS theme, so run ./roux setup first"
			ROUX_IC_FILE=$(ROUX_ICON_TOOL add) || ROUX_DIE "Could not add the icon font"
			printf 'Added %s\n\n%s\n\nIf those are boxes, open a new terminal window and run ./roux there.\n' "$ROUX_IC_FILE" "$(ROUX_ICON_TOOL sample)"
			;;
		1:remove)
			ROUX_ICON_TOOL remove || ROUX_DIE "Could not remove the icon font"
			printf 'The icon font is removed.\n'
			;;
		*) USAGE ;;
	esac
}

ROUX_MENU_ICONS() {
	if ROUX_ICON_TOOL installed; then
		UI_CONFIRM "Menu icons" "The icon font is added. Remove it?" || return 0
		ROUX_ICON_TOOL remove && return 0
		UI_MESSAGE "Menu icons" "Could not remove the icon font."
		return 0
	fi
	ROUX_ICON_SHAPES || {
		UI_MESSAGE "Menu icons" "The icons come from the MustardOS theme. Choose Set up this workstation first, which fetches it."
		return 0
	}
	UI_CONFIRM "Menu icons" "Terminals that can draw pictures show icons already. For the others, Roux can add a small font holding only its icons.\n\nIt is added for you alone, and your terminal keeps its own font.\n\nAdd it?" || return 0
	if ROUX_ICON_TOOL add >/dev/null; then
		UI_MESSAGE "Menu icons" "Added. These are the icons:\n\n$(ROUX_ICON_TOOL sample)\n\nIf they are boxes, close Roux and open it in a new terminal window. If they still are, choose this again to remove the font."
	else
		UI_MESSAGE "Menu icons" "Could not add the icon font."
	fi
}

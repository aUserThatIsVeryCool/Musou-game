#!/bin/bash
# Writes down every shader that the game makes in code (assets/shaders/list.tscn), so that Godot's Shader Baker can translate them while
# the game is exported; see shader_list.gd. Run it after a shader has changed. It plays all stages without pictures and takes about ten minutes.
#
#   tools/shader_list.sh [work folder]        GODOT: the Godot program (default: godot); JOBS: how many stages at once (default: 3)
set -e
cd "$(dirname "$0")/.."
work=$(mkdir -p "${1:-build/shaders}" && cd "${1:-build/shaders}" && pwd)
touch "$work/.gdignore"
godot=${GODOT:-godot}
play() {
	name=$1; shift
	XDG_DATA_HOME="$work/$name" "$godot" --headless --path . res://tools/shader_list.tscn -- "$work/$name" "$@" > "$work/$name.log" 2>&1
	echo "$name: $(grep -c 'type="Shader"' "$work/$name/shaders.tscn") shaders"
}
export -f play
export work godot
printf '%s\n' "menu menu" "foundry tomas clear stage=foundry quick second=august" "prison nobody clear stage=prison quick second=vesna" \
	"radio ivo rain stage=radio quick second=runa" "harbour halina clear stage=harbour quick second=radek" \
	"dam mara clear stage=dam quick second=ivo" "kaldor vesna rain second=tomas" | xargs -P "${JOBS:-3}" -I{} bash -c 'play {}'
"$godot" --headless --path . res://tools/shader_list.tscn -- merge res://assets/shaders/list.tscn "$work"/*/ 2> /dev/null | grep "shaders in"

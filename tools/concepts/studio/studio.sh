#!/usr/bin/env bash
# Photographs the concept figures on the game's real maps (build them first, see ../README.md).
#   studio.sh start <stage>                               kaldor, prison, foundry or radio
#   studio.sh shoot <n> <scale> <folder> <scene> ...      n = 1, 2, 3 ... for each call; scale 1 = 1620 pixels wide
#   studio.sh quit
# GODOT names the Godot binary (default: godot). One session at a time: a full stage needs 6-8 GB of memory.
set -e
here=$(cd "$(dirname "$0")" && pwd); root=$(cd "$here/../../.." && pwd)
export CONCEPTS_OUT=${CONCEPTS_OUT:-$root/build/concepts}
live=$CONCEPTS_OUT/live
case $1 in
start)
	rm -rf "$live"; mkdir -p "$live"
	cp "$here"/_*.gd "$here"/_live.tscn "$root/tools/"
	x=(); [ -n "$DISPLAY" ] || x=(xvfb-run -a -s '-screen 0 1920x1080x24')
	(setsid nohup "${x[@]}" "${GODOT:-godot}" --path "$root" --fixed-fps 20 --resolution 1280x720 res://tools/_live.tscn -- "$live" "$2" > "$live/log.txt" 2>&1 &)
	for _ in $(seq 1 200); do grep -q "LIVE ready\|SCRIPT ERROR" "$live/log.txt" && break; sleep 1; done
	grep -E "LIVE|SCRIPT ERROR" "$live/log.txt" | head -5;;
shoot)
	n=$2; k=$3; mkdir -p "$4"; out=$(cd "$4" && pwd); shift 4
	cp "$here"/_cast.gd "$here"/_scn.gd "$root/tools/"
	cat > "$live/$n.tmp" <<EOT
extends RefCounted
func run(t, b):
	await ResourceLoader.load("res://tools/_scn.gd", "", ResourceLoader.CACHE_MODE_IGNORE).new().run(t, b, [$(printf '"%s",' "$@")], $k, "$out/")
EOT
	mv "$live/$n.tmp" "$live/$n.gd"
	for _ in $(seq 1 300); do [ -f "$live/$n.done" ] && break; sleep 1; done
	grep -E "LIVE pic|SCRIPT ERROR" "$live/log.txt" | tail -$#;;
quit)
	touch "$live/quit"
	rm -f "$root"/tools/_{live,cast,scn}.gd "$root"/tools/_{live,cast,scn}.gd.uid "$root/tools/_live.tscn";;
esac

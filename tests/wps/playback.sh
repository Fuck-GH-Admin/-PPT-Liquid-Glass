#!/usr/bin/env bash
# A real WPS GUI playback probe; NOT a plugin/API test.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
mkdir -p wps-evidence
capture(){ import -window root "wps-evidence/$1.png" || true; }
trap 'wmctrl -lG > wps-evidence/windows-final.txt || true; capture final; jobs -pr | xargs -r kill 2>/dev/null || true' EXIT
openbox >wps-evidence/window-manager.log 2>&1 &
wpp "$PWD/demo/LiquidGlass-one-slide.pptx" >wps-evidence/wpp.log 2>&1 &
id=""
for i in $(seq 1 35); do
  wmctrl -lG > wps-evidence/windows.txt || true
  id="$(wmctrl -l | awk 'tolower($0) ~ /liquidglass-one-slide/ {print $1; exit}')"
  if [ -n "$id" ]; then break; fi
  sleep 1
done
capture editor
test -n "$id" || { echo "WPS document window not found. Inspect evidence; do not claim success."; exit 1; }
wmctrl -ia "$id"
sleep 2
xdotool key F5
sleep 3
xdotool mousemove 1599 899
for i in $(seq 1 7); do
  capture "frame-$i"
  sleep 0.37
done
wmctrl -lG > wps-evidence/windows-playback.txt
xdotool key Escape || true

#!/usr/bin/env bash
set -euo pipefail
mkdir -p wps-evidence/optics
d=wps-evidence/optics
capture(){ import -window root "$d/$1.png" || true; }
trap 'wmctrl -lG > "$d/windows-final.txt" || true; jobs -pr | xargs -r kill 2>/dev/null || true' EXIT
openbox >"$d/openbox.log" 2>&1 &
wpp "$PWD/tests/optics/native-optics-probe.pptx" >"$d/wpp.log" 2>&1 &
id=""
for i in $(seq 1 35); do
  wmctrl -lG > "$d/windows.txt" || true
  id="$(wmctrl -l | awk 'tolower($0) ~ /native-optics-probe/ {print $1; exit}')"
  if [ -n "$id" ]; then break; fi
  sleep 1
done
capture editor
test -n "$id" || { echo 'WPS probe window not found'; exit 1; }
wmctrl -ia "$id"; sleep 2; xdotool key F5; sleep 3; xdotool mousemove 1599 899
capture slide1; xdotool key Right; sleep 2; capture slide2
xdotool key Right
for i in $(seq 1 8); do capture "morph-$i"; sleep .15; done
sleep 2; capture slide3
xdotool key Escape || true
# Screenshots are evidence to inspect, not automated proof of native Morph.

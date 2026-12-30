#!/bin/bash
here="$(cd "$(dirname "$0")" && pwd)"; w="$(mktemp -d)"
ffmpeg -v error -y -f lavfi -i "testsrc2=s=1280x720:r=25,format=yuv420p" -f lavfi -i sine=440 -t 300 -c:v libx264 -preset ultrafast -g 50 -c:a aac -f mpegts "$w/a.ts"; cp "$w/a.ts" "$w/b.ts"
cp "$here/fake_provider.py" "$w/"; export PROBE=1 BLOOD_IPTV_AUTOPLAY=1
port=19001
for v in "$@"; do
  python3 "$w/fake_provider.py" $port & fake=$!; sleep 1
  export BLOOD_IPTV_HOME="$w/h$port"; mkdir -p "$BLOOD_IPTV_HOME"
  echo '{"port":8080,"username":"x","password":"y","buffer_dir":".","providers":[{"name":"T","kind":"xtream","url":"http://127.0.0.1:'$port'","username":"bob","password":"pw"}]}' > "$BLOOD_IPTV_HOME/settings.json"
  echo "=== $v"; "$v" 2>&1 & pid=$!; sleep 14
  osascript -e 'tell application "System Events" to key code 125'; sleep 14
  kill $pid $fake; port=$((port+1))
done

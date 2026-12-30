#!/bin/bash
# Photographs the real Mac app with the pretend provider. Usage: mac.sh "Blood IPTV.app" <drawn folder> <output folder>
set -u
app="$1"; d="$2"; shots="$3"; here="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$shots"; export BLOOD_IPTV_HOME="$(mktemp -d)"
for s in match sea hills road; do
  ffmpeg -v error -y -stream_loop -1 -i "$d/$s.mp4" -f lavfi -i "sine=220,volume=0.05" -t 600 -map 0:v -map 1:a -c:v copy -c:a aac -f mpegts "$d/$s.ts"
done
ffmpeg -v error -y -stream_loop -1 -i "$d/hills.mp4" -f lavfi -i "sine=220,volume=0.05" -t 5400 -map 0:v -map 1:a -c:v copy -c:a aac -movflags +faststart "$d/film.mp4"
python3 "$here/provider.py" 19001 "$d" & fake=$!
sleep 2
bin="$app/Contents/MacOS/Blood IPTV"
key() { osascript -e "tell application \"System Events\" to $1"; }
place() { osascript -e "tell application \"System Events\" to tell (first process whose unix id is $pid)
set position of window 1 to {0, 25}
set size of window 1 to {$W, $H}
end tell"; }
cat > /tmp/click.swift <<'S'
import CoreGraphics
import Foundation
let a = CommandLine.arguments
let p = CGPoint(x: Double(a[1])!, y: Double(a[2])!)
for t in (a.count > 3 ? [CGEventType.mouseMoved] : [.mouseMoved, .leftMouseDown, .leftMouseUp]) {
    CGEvent(mouseEventSource: nil, mouseType: t, mouseCursorPosition: p, mouseButton: .left)!.post(tap: .cghidEventTap)
    usleep(120000)
}
S
swiftc /tmp/click.swift -o /tmp/click
click() { /tmp/click "$1" "$2"; }
# The machine starts with a small screen. Use a bigger one, and a sharp one if it has it.
cat > /tmp/screen.swift <<'S'
import CoreGraphics
let d = CGMainDisplayID()
let all = (CGDisplayCopyAllDisplayModes(d, [kCGDisplayShowDuplicateLowResolutionModes: true] as CFDictionary) as! [CGDisplayMode]).filter { $0.isUsableForDesktopGUI() && $0.width >= 1200 && $0.width <= 1920 && $0.height >= 800 }
let best = all.max { ($0.pixelWidth / $0.width, -$0.width) < ($1.pixelWidth / $1.width, -$1.width) }
if let m = best { 
    var c: CGDisplayConfigRef?
    CGBeginDisplayConfiguration(&c); CGConfigureDisplayWithDisplayMode(c, d, m, nil); CGCompleteDisplayConfiguration(c, .permanently)
}
let now = CGDisplayCopyDisplayMode(d)!
print(now.width, now.height, now.pixelWidth)
S
swiftc /tmp/screen.swift -o /tmp/screen
read -r wide high pixels <<< "$(/tmp/screen)"; echo "screen: $wide x $high, $pixels pixels across"; sleep 3
W=1180; H=740; if [ "$wide" -lt 1200 ]; then W=1000; H=680; fi
gear=$((W - 85)); row=$((H - 14)); bar=$((H - 46)); foot=$((H - 10))   # in the picture and at the foot of the rail
tv=130; movies=184; tapes=292                                          # the rail, 38 from the left
# The controls hide unless the pointer moved over the picture just now. It then leaves the window, so nothing looks hovered. The window only, without the desktop.
stir() { /tmp/click 640 400 move; }
shot() { stir; /tmp/click $((W + 15)) 400 move; sleep 1; screencapture -x -R0,25,$W,$H "$shots/$1.png"; echo "$1"; }

"$bin" 2>"$shots/setup.log" & pid=$!
sleep 8; place; sleep 2; shot setup; kill $pid; wait $pid 2>/dev/null
echo '{"port":8080,"username":"x","password":"y","country":"UK","buffer_dir":".","providers":[{"name":"My provider","kind":"xtream","url":"http://127.0.0.1:19001","username":"me","password":"pw","max_connections":2}]}' > "$BLOOD_IPTV_HOME/settings.json"
BLOOD_IPTV_AUTOPLAY=1 "$bin" 2>"$shots/play.log" & pid=$!
sleep 5; place; sleep 12; shot watching
for id in 1000 1001; do curl -s "http://127.0.0.1:19001/kill/$id" >/dev/null; done
for i in 1 2 3 4 5 6 7 8; do sleep 1; stir; screencapture -x -R0,25,$W,$H "$shots/heal-$i.png"; done
curl -s http://127.0.0.1:19001/revive >/dev/null
sleep 25
key 'keystroke " "'; sleep 9; key 'keystroke " "'; key 'key code 123'; key 'key code 123'; sleep 4; shot behind
key 'keystroke "l"'; sleep 2; key 'keystroke "g"'; sleep 2; shot guide; key 'keystroke "g"'; sleep 1
click 200 263; sleep 12; shot sea
key 'keystroke "r"'; sleep 10; shot recording; key 'keystroke "r"'; sleep 2
click 200 215; sleep 10; key 'keystroke "r"'; sleep 8; key 'keystroke "r"'; sleep 2
click 38 $tapes; sleep 2; shot recordings
click 38 $movies; sleep 3; click 200 163; sleep 8; click 640 $bar; sleep 6; shot film
click 38 $tv; sleep 1; click 200 167; sleep 10; key 'keystroke "b"'; sleep 2; shot folded; key 'keystroke "b"'; sleep 1
click $gear $row; sleep 2; shot quality; key 'key code 53'; sleep 1
key 'keystroke "f"'; sleep 7; /tmp/click 600 400 move; /tmp/click 640 420 move; sleep 1; screencapture -x "$shots/full.png"; echo full
key 'key code 53'; sleep 4; place; sleep 1
click 38 $foot; sleep 2; shot settings
cat "$shots/play.log"
kill $pid $fake

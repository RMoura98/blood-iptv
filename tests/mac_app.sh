#!/bin/bash
# Opens the real app against a pretend provider and photographs it. Mac only; needs ffmpeg.
set -u
app="$1"; shots="$2"; here="$(cd "$(dirname "$0")" && pwd)"; w="$(mktemp -d)"
mkdir -p "$shots"
ffmpeg -v error -y -f lavfi -i "testsrc2=s=1280x720:r=25,format=yuv420p" -f lavfi -i sine=440 -t 300 -c:v libx264 -preset ultrafast -g 50 -c:a aac -f mpegts "$w/a.ts"
ffmpeg -v error -y -f lavfi -i "smptebars=s=1280x720:r=25,format=yuv420p" -f lavfi -i sine=880 -t 300 -c:v libx264 -preset ultrafast -g 50 -c:a aac -output_ts_offset 5000 -f mpegts "$w/b.ts"
cp "$here/fake_provider.py" "$w/"
film() { ffmpeg -v error -y -f lavfi -i "testsrc2=s=1280x720:r=24,format=yuv420p" -f lavfi -i sine=440:r=48000 -t 600 -c:v libx264 -preset ultrafast -g 48 -bf 3 "$@"; }
film -c:a aac "$w/f1.mkv"; film -c:a ac3 "$w/f3.mkv"; ffmpeg -v error -y -i "$w/f1.mkv" -c copy "$w/f2.mp4"
film -c:a libmp3lame "$w/f4.avi"; ffmpeg -v error -y -i "$w/f4.avi" -t 60 -c:v mpeg4 -vtag XVID -bf 2 -c:a copy "$w/f5.avi"
film -g 250 -c:a aac -f matroska - | cat > "$w/f6.mkv"
python3 "$w/fake_provider.py" 19001 & fake=$!
sleep 2
export BLOOD_IPTV_HOME="$w/home"; mkdir -p "$BLOOD_IPTV_HOME"
bin="$app/Contents/MacOS/Blood IPTV"
shot() { screencapture -x "$shots/$1.png" || echo "no screenshot"; }

"$bin" 2>"$shots/setup.log" & pid=$!
sleep 8; shot 1-setup; kill $pid; wait $pid 2>/dev/null

echo '{"port":8080,"username":"x","password":"y","country":"PT","buffer_dir":".","providers":[{"name":"T","kind":"xtream","url":"http://127.0.0.1:19001","username":"bob","password":"pw","max_connections":1}]}' > "$BLOOD_IPTV_HOME/settings.json"
BLOOD_IPTV_AUTOPLAY=1 "$bin" 2>"$shots/play.log" & pid=$!
sleep 3; shot 1-drop; sleep 0.4; shot 1-drop-b; sleep 10; shot 2-playing
curl -s http://127.0.0.1:19001/ctl/kill/101 >/dev/null
sleep 5; shot 3-switching
sleep 15; shot 4-switched
key() { osascript -e "tell application \"System Events\" to $1" || echo "no keyboard access"; }
key 'keystroke " "'; sleep 7; shot 5-paused
key 'keystroke " "'; key 'key code 123'; key 'key code 123'; sleep 4; shot 6-behind
key 'key code 125'; sleep 12; shot 7-next-channel
key 'keystroke "f"'; sleep 7; shot 8-full-screen
key 'key code 53'; sleep 3
curl -s http://127.0.0.1:19001/ctl/revive/101 >/dev/null
key 'key code 126'; sleep 12
frame() { osascript -e "tell application \"System Events\" to tell (first process whose unix id is $pid) to get {position, size} of window 1"; }
echo "window after full screen: $(frame)"
osascript -e "tell application \"System Events\" to tell (first process whose unix id is $pid)
set position of window 1 to {0, 25}
set size of window 1 to {1000, 680}
end tell"
sleep 2; echo "window resized: $(frame)"; shot 9-back
# The gear is next to the full-screen button, and its menu opens above it.
click() { swift - "$1" "$2" <<'S'
import CoreGraphics
import Foundation
let p = CGPoint(x: Double(CommandLine.arguments[1])!, y: Double(CommandLine.arguments[2])!)
CGEvent(mouseEventSource: nil, mouseType: .mouseMoved, mouseCursorPosition: CGPoint(x: p.x - 4, y: p.y), mouseButton: .left)!.post(tap: .cghidEventTap)
usleep(500000)
for t in [CGEventType.mouseMoved, .leftMouseDown, .leftMouseUp] {
    CGEvent(mouseEventSource: nil, mouseType: t, mouseCursorPosition: p, mouseButton: .left)!.post(tap: .cghidEventTap)
    usleep(120000)
}
S
}
click 915 666; sleep 2; shot 10-choosing
click 850 534; sleep 5; shot 11-chosen; sleep 4; shot 12-chosen; sleep 6; shot 13-chosen
key 'keystroke "g"'; sleep 2; shot 20-guide
click 230 184; sleep 9; shot 21-from-start
key 'keystroke "g"'; sleep 1
click 32 169; sleep 3; shot 22-movies
click 200 163; sleep 7; shot 23-film
click 650 634; sleep 5; shot 24-film-skipped
click 32 213; sleep 3; click 200 163; sleep 3; shot 25-episodes
click 200 203; sleep 6; shot 26-episode-mp4
click 32 169; sleep 1; click 200 243; sleep 7; shot 27-dolby
click 200 283; sleep 7; shot 29-avi; click 650 634; sleep 5; shot 30-avi-skipped
click 200 323; sleep 7; shot 31-xvid
# A film without an index: from the start, skipped ahead, and a little later.
click 200 378; sleep 8; shot 32-no-index; click 650 634; sleep 8; shot 32-no-index-skipped; sleep 3; shot 32-no-index-later
click 32 125; sleep 1; click 200 215; sleep 6; shot 28-tv-again
# Record what is on, stop, and watch it.
key 'keystroke "r"'; sleep 9; shot 40-recording; key 'keystroke "r"'; sleep 2
click 32 257; sleep 2; shot 41-recordings; click 200 123; sleep 6; shot 42-watching-it
# The small window: its size and level, above an app in full screen, moved by its picture, and back.
cat > "$w/windows.swift" <<'S'
import CoreGraphics
import Foundation
let pid = Int(CommandLine.arguments[1])!
let all = CGWindowListCopyWindowInfo([.optionOnScreenOnly], kCGNullWindowID) as! [[String: Any]]
for w in all where w["kCGWindowOwnerPID"] as? Int == pid {
    let b = w["kCGWindowBounds"] as! [String: Double]
    if b["Height"]! > 100 { print(Int(b["X"]!), Int(b["Y"]!), Int(b["Width"]!), Int(b["Height"]!), "level", w["kCGWindowLayer"]!) }
}
S
cat > "$w/pull.swift" <<'S'
import CoreGraphics
import Foundation
let a = CommandLine.arguments.dropFirst().map { Double($0)! }
func send(_ t: CGEventType, _ x: Double, _ y: Double) { CGEvent(mouseEventSource: nil, mouseType: t, mouseCursorPosition: CGPoint(x: x, y: y), mouseButton: .left)!.post(tap: .cghidEventTap); usleep(40000) }
send(.mouseMoved, a[0] - 3, a[1]); send(.mouseMoved, a[0], a[1]); usleep(400000); send(.leftMouseDown, a[0], a[1])
for i in 1...20 { send(.leftMouseDragged, a[0] + a[2] * Double(i) / 20, a[1] + a[3] * Double(i) / 20) }
usleep(200000); send(.leftMouseUp, a[0] + a[2], a[1] + a[3])
S
swiftc -o "$w/windows" "$w/windows.swift"; swiftc -o "$w/pull" "$w/pull.swift"
seen() { "$w/windows" $pid | head -1; }
click 32 125; sleep 1; click 200 215; sleep 6
usual="$(seen)"; key 'keystroke "p"'; sleep 3; first="$(seen)"; shot 70-small
echo "hello" > "$w/note.txt"; open -a TextEdit "$w/note.txt"; sleep 4; key 'keystroke "f" using {control down, command down}'; sleep 5
over="$(seen)"; shot 71-over-full-screen
read -r sx sy sw sh _ <<< "$first"; "$w/pull" $((sx + sw / 2)) $((sy + sh / 2 - 10)) -200 -120; sleep 1; pulled="$(seen)"; shot 72-moved
key 'keystroke "f" using {control down, command down}'; sleep 4; pkill TextEdit; sleep 1
"$w/pull" $((sx + sw / 2 - 200)) $((sy + sh / 2 - 130)) 0 0; sleep 1
key 'keystroke " "'; sleep 1; key 'keystroke "p"'; sleep 3; back="$(seen)"; shot 73-back
key 'keystroke "f"'; sleep 5; key 'keystroke "p"'; sleep 5; from_full="$(seen)"; shot 74-from-full-screen; key 'key code 53'; sleep 3; again="$(seen)"
echo "small window: usual [$usual] first [$first] over full screen [$over] moved [$pulled] back [$back] from full screen [$from_full] again [$again]"
small=1
[[ "$first" == *" 426 "2[34]?" level 3" && "$over" == "$first" && "$back" == "$usual" && "$again" == "$usual" && "$from_full" == *"level 3" ]] || small=0
[ "$pulled" = "$((sx - 200)) $((sy - 120)) $sw $sh level 3" ] || small=0
echo "small window works: $small"
ls -la "$HOME/Movies/Blood IPTV"
cat "$BLOOD_IPTV_HOME/memory.json"; echo
grep -o '"quality": *"[^"]*"' "$BLOOD_IPTV_HOME/settings.json"
ps -o rss=,pcpu= -p $pid
ls "$BLOOD_IPTV_HOME" "$BLOOD_IPTV_HOME/blood-iptv-buffer"
cat "$shots/play.log"
alive=0; kill -0 $pid && alive=1
kill $pid $fake
# A channel sent as fragmented MP4.
ffmpeg -v error -y -i "$w/a.ts" -t 240 -c copy -bsf:a aac_adtstoasc -f hls -hls_time 4 -hls_list_size 0 -hls_segment_type fmp4 -hls_fmp4_init_filename live_init.mp4 -hls_segment_filename "$w/live_%03d.m4s" "$w/live.m3u8"
python3 "$w/fake_provider.py" 19003 boxed & fake=$!
sleep 2
echo '{"port":8080,"username":"x","password":"y","buffer_dir":".","providers":[{"name":"T","kind":"m3u","url":"http://127.0.0.1:19003/list.m3u"}]}' > "$BLOOD_IPTV_HOME/settings.json"
BLOOD_IPTV_AUTOPLAY=1 "$bin" 2>"$shots/boxed.log" & pid=$!
sleep 16; shot 60-fragmented-mp4; kill $pid $fake; cat "$shots/boxed.log"
# Every channel opened has to show a picture: at the start, after a zap, back again, after a quality change,
# from the archive, and for films.
pictures="$(grep -c "picture after" "$shots/play.log")"; echo "pictures: $pictures"
grep -q "playing PT: RTP1 HD" "$shots/play.log" && [ $alive = 1 ] && [ $small = 1 ] && grep -q "No Index: picture after" "$shots/play.log" && [ "$pictures" -ge 10 ] && grep -q "picture after" "$shots/boxed.log"

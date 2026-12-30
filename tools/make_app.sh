#!/bin/sh
# Builds "Blood IPTV.app" on a Mac. Usage: tools/make_app.sh [output folder]
set -eu
cd "$(dirname "$0")/.."
out="${1:-dist}"
app="$out/Blood IPTV.app"
version="$(sed -n 's/^ *version: "\(.*\)"$/\1/p' app/package.blood)"
rm -rf "$app"
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
blood build blood_iptv.app.main -o "$app/Contents/MacOS/Blood IPTV"
set="$(mktemp -d)/icon.iconset"
mkdir "$set"
for s in 16 32 128 256 512; do
  sips -z $s $s docs/assets/icon.png --out "$set/icon_${s}x${s}.png" >/dev/null
  d=$((s * 2))
  sips -z $d $d docs/assets/icon.png --out "$set/icon_${s}x${s}@2x.png" >/dev/null
done
iconutil -c icns "$set" -o "$app/Contents/Resources/icon.icns"
cat > "$app/Contents/Info.plist" <<P
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleName</key><string>Blood IPTV</string>
<key>CFBundleDisplayName</key><string>Blood IPTV</string>
<key>CFBundleExecutable</key><string>Blood IPTV</string>
<key>CFBundleIdentifier</key><string>io.github.rmoura98.blood-iptv</string>
<key>CFBundleIconFile</key><string>icon</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleShortVersionString</key><string>$version</string>
<key>CFBundleVersion</key><string>$version</string>
<key>LSMinimumSystemVersion</key><string>15.0</string>
<key>LSApplicationCategoryType</key><string>public.app-category.video</string>
<key>NSHighResolutionCapable</key><true/>
<key>NSAppTransportSecurity</key><dict><key>NSAllowsLocalNetworking</key><true/></dict>
</dict></plist>
P
# Signed for this Mac only; there is no paid Apple developer account behind it.
codesign --force --sign - "$app"
echo "$app"

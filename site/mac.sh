#!/bin/bash
# Installs or updates the Blood IPTV app on a Mac:
#   curl -fsSL https://rmoura98.github.io/blood-iptv/mac.sh | bash
# It downloads the latest release from GitHub, checks it, and puts it in Applications. No password needed.
set -euo pipefail
base="https://github.com/RMoura98/blood-iptv/releases/latest/download"
file="Blood-IPTV-mac.zip"
stop() { echo "$1" >&2; exit 1; }

main() {
  [ "$(uname -s)" = Darwin ] || stop "This is the Mac installer. For other systems, see https://rmoura98.github.io/blood-iptv/#install"
  [ "$(uname -m)" = arm64 ] || stop "Blood IPTV needs a Mac with Apple silicon (M1 or newer)."
  [ "$(sw_vers -productVersion | cut -d. -f1)" -ge 15 ] || stop "Blood IPTV needs macOS 15 or newer."
  tmp="$(mktemp -d)"
  trap 'rm -rf "$tmp"' EXIT
  echo "Downloading Blood IPTV..."
  curl -fsSL "$base/$file" -o "$tmp/$file"
  curl -fsSL "$base/SHA256SUMS" -o "$tmp/SHA256SUMS"
  (cd "$tmp" && grep "  $file\$" SHA256SUMS | shasum -a 256 -c - >/dev/null) || stop "The download doesn't match its checksum, so nothing was installed. Please try again."
  ditto -x -k "$tmp/$file" "$tmp/new"
  [ -d "$tmp/new/Blood IPTV.app" ] || stop "The download doesn't contain the app, so nothing was installed."
  if pgrep -xq "Blood IPTV"; then stop "Blood IPTV is open. Quit it, then run this again."; fi
  folder="/Applications"
  [ -w "$folder" ] || { folder="$HOME/Applications"; mkdir -p "$folder"; }
  app="$folder/Blood IPTV.app"
  if [ -e "$app" ]; then mv "$app" "$tmp/old.app"; fi
  if ! mv "$tmp/new/Blood IPTV.app" "$app"; then
    if [ -e "$tmp/old.app" ]; then mv "$tmp/old.app" "$app"; fi
    stop "Couldn't write to $folder."
  fi
  echo "Installed $app"
  [ -n "${BLOOD_IPTV_NO_OPEN:-}" ] || open "$app"
}
main

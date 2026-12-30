#!/bin/sh
# Installs the latest Blood IPTV app on Ubuntu, Debian and systems based on them. Run it again to update.
set -eu
repo="RMoura98/blood-iptv"
stop() { echo "$*" >&2; exit 1; }
[ "$(uname -s)" = Linux ] || stop "This is for Linux. For Mac and Windows, see https://github.com/$repo/releases/latest"
command -v apt-get >/dev/null || stop "The app comes as a package for Ubuntu and Debian for now. For other systems, build it from source: https://github.com/$repo#build-from-source"
case "$(dpkg --print-architecture)" in
  amd64) file="Blood-IPTV-linux-x64.deb" ;;
  arm64) file="Blood-IPTV-linux-arm64.deb" ;;
  *) stop "There is no download for $(dpkg --print-architecture)." ;;
esac
libc="$(getconf GNU_LIBC_VERSION | cut -d' ' -f2)"
dpkg --compare-versions "$libc" ge 2.38 || stop "The app needs Ubuntu 24.04, Debian 13 or newer."
command -v curl >/dev/null || stop "Install curl first: sudo apt install curl"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
# apt reads the file as a user of its own.
chmod 755 "$tmp"
base="${BLOOD_IPTV_FROM:-https://github.com/$repo/releases/latest/download}"
echo "Downloading Blood IPTV"
curl -fsSL "$base/$file" -o "$tmp/$file" && curl -fsSL "$base/SHA256SUMS" -o "$tmp/SHA256SUMS" || stop "Couldn't download $file."
cd "$tmp"
grep "  $file\$" SHA256SUMS | sha256sum -c - >/dev/null || stop "The download is damaged. Try again."
chmod 644 "$file"
sudo="$([ "$(id -u)" = 0 ] || echo sudo)"
$sudo apt-get update -qq || true
$sudo apt-get install -y "./$file"
echo "Done. Open Blood IPTV from your apps, or run: blood-iptv-app"

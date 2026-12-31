#!/bin/sh
# Gets what building the Linux app needs, on Ubuntu 24.04 or Debian 13 and newer: libraries from the
# system, and wgpu-native, which draws the window and becomes part of the app.
set -eu
version="v29.0.1.1"
case "$(uname -m)" in
  x86_64) arch="x86_64"; sum="95a4d90c071005a98d03eab348beaa6b07e16eb00d1dcdb9f8348f75eb97ec5a" ;;
  aarch64) arch="aarch64"; sum="015fcdf1dbae82e614a783cc38017e5399ae0927a889fe9b69c9b664bc61b47a" ;;
  *) echo "Not supported: $(uname -m)" >&2; exit 1 ;;
esac
sudo="$([ "$(id -u)" = 0 ] || echo sudo)"
$sudo apt-get update -qq
$sudo apt-get install -y -qq curl unzip clang-19 dpkg-dev imagemagick libmpv-dev libdbus-1-dev libwayland-dev libxkbcommon-dev \
  libxcb1-dev libxcb-randr0-dev libharfbuzz-dev libfreetype-dev libfontconfig-dev
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
curl -fsSL "https://github.com/gfx-rs/wgpu-native/releases/download/$version/wgpu-linux-$arch-release.zip" -o "$tmp/wgpu.zip"
echo "$sum  $tmp/wgpu.zip" | sha256sum -c - >/dev/null
unzip -q "$tmp/wgpu.zip" -d "$tmp"
$sudo mkdir -p /usr/local/include /usr/local/lib
$sudo cp -r "$tmp/include/webgpu" /usr/local/include/
$sudo cp "$tmp/lib/libwgpu_native.a" /usr/local/lib/

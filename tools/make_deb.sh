#!/bin/sh
# Builds the Linux app as a package for Ubuntu and Debian. Run tools/linux_deps.sh once before.
# Usage: tools/make_deb.sh [output folder]
set -eu
cd "$(dirname "$0")/.."
out="${1:-dist}"
version="$(sed -n 's/^ *version: "\(.*\)"$/\1/p' app/package.blood)"
arch="$(dpkg --print-architecture)"
name="$([ "$arch" = amd64 ] && echo x64 || echo "$arch")"
mkdir -p "$out"
BLOOD_CC="${BLOOD_CC:-$(command -v clang-19)}" BLOOD_CPU=generic blood build blood_iptv.app.main -o "$out/blood-iptv-app"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
root="$tmp/root"
install -Dm755 "$out/blood-iptv-app" "$root/usr/bin/blood-iptv-app"
strip "$root/usr/bin/blood-iptv-app"
install -Dm644 LICENSE "$root/usr/share/doc/blood-iptv-app/copyright"
install -Dm644 docs/assets/icon.svg "$root/usr/share/icons/hicolor/scalable/apps/blood-iptv.svg"
for s in 48 128 256 512; do
  mkdir -p "$root/usr/share/icons/hicolor/${s}x$s/apps"
  convert docs/assets/icon.png -resize "${s}x$s" "$root/usr/share/icons/hicolor/${s}x$s/apps/blood-iptv.png"
done
# Named after the window, so that desktops show the right icon for it.
mkdir -p "$root/usr/share/applications" "$root/DEBIAN" "$tmp/debian"
cat > "$root/usr/share/applications/blood-iptv.desktop" <<D
[Desktop Entry]
Type=Application
Name=Blood IPTV
Comment=Live TV, films and series from your IPTV provider
Exec=blood-iptv-app
Icon=blood-iptv
Terminal=false
Categories=AudioVideo;Video;TV;Player;
Keywords=iptv;tv;xtream;m3u;
D
# What software centres show about it, with the link to support it.
mkdir -p "$root/usr/share/metainfo"
cat > "$root/usr/share/metainfo/io.github.rmoura98.blood_iptv.metainfo.xml" <<D
<?xml version="1.0" encoding="UTF-8"?>
<component type="desktop-application">
  <id>io.github.rmoura98.blood_iptv</id>
  <name>Blood IPTV</name>
  <summary>Live TV, films and series from your IPTV provider</summary>
  <metadata_license>CC0-1.0</metadata_license>
  <project_license>MIT</project_license>
  <description><p>It switches to another copy when a stream dies, and pauses and rewinds every channel.</p></description>
  <launchable type="desktop-id">blood-iptv.desktop</launchable>
  <url type="homepage">https://github.com/RMoura98/blood-iptv</url>
  <url type="donation">https://github.com/sponsors/RMoura98</url>
  <content_rating type="oars-1.1"/>
  <releases><release version="$version" date="$(date -u +%F)"/></releases>
</component>
D
# The libraries it uses, with the versions it was built against.
printf 'Source: x\n\nPackage: blood-iptv-app\nArchitecture: any\n' > "$tmp/debian/control"
libs="$(cd "$tmp" && dpkg-shlibdeps -O root/usr/bin/blood-iptv-app 2>/dev/null | sed -n 's/^shlibs:Depends=//p')"
test -n "$libs"
cat > "$root/DEBIAN/control" <<D
Package: blood-iptv-app
Version: $version
Architecture: $arch
Maintainer: RMoura98 <27810563+RMoura98@users.noreply.github.com>
Section: video
Priority: optional
Homepage: https://github.com/RMoura98/blood-iptv
Installed-Size: $(du -sk "$root/usr" | cut -f1)
Depends: $libs, libvulkan1, mesa-vulkan-drivers | vulkan-icd, curl, xdg-utils, fonts-dejavu-core | fonts-freefont-ttf | fonts-noto-core
Description: IPTV that heals itself
 Live TV, films and series from an IPTV provider, in one window. It switches
 to another copy when a stream dies, and pauses and rewinds every channel.
 .
 It is free. You can support it at https://github.com/sponsors/RMoura98
D
dpkg-deb --root-owner-group --build "$root" "$out/Blood-IPTV-linux-$name.deb" >/dev/null
echo "$out/Blood-IPTV-linux-$name.deb"

#!/bin/sh
# Installs the latest Blood IPTV release into ~/.local/bin.
set -eu
repo="RMoura98/blood-iptv"
case "$(uname -s) $(uname -m)" in
  "Darwin arm64") name="macos-arm64" ;;
  "Linux x86_64") name="linux-x64" ;;
  "Linux aarch64" | "Linux arm64") name="linux-arm64" ;;
  *) echo "There is no download for $(uname -s) $(uname -m) yet." >&2; exit 1 ;;
esac
file="blood-iptv-$name.tar.gz"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
base="https://github.com/$repo/releases/latest/download"
if ! { curl -fsSL "$base/$file" -o "$tmp/$file" && curl -fsSL "$base/SHA256SUMS" -o "$tmp/SHA256SUMS"; } 2>/dev/null; then
  # While the repository is private, only the GitHub CLI can reach the files.
  command -v gh >/dev/null || { echo "Couldn't download $file from $repo." >&2; exit 1; }
  gh release download --repo "$repo" --pattern "$file" --pattern SHA256SUMS --dir "$tmp" --clobber
fi
cd "$tmp"
grep "  $file\$" SHA256SUMS > one
if command -v sha256sum >/dev/null; then sha256sum -c one >/dev/null; else shasum -a 256 -c one >/dev/null; fi
tar -xzf "$file"
mkdir -p "$HOME/.local/bin"
install -m 755 blood-iptv "$HOME/.local/bin/blood-iptv"
echo "Installed $HOME/.local/bin/blood-iptv"
case ":$PATH:" in *":$HOME/.local/bin:"*) ;; *) echo "Add it to your PATH:  export PATH=\"\$HOME/.local/bin:\$PATH\"" ;; esac

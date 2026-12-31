![Blood IPTV: the stream dies, the picture doesn't](docs/assets/banner.png)

<p align="center">
  <b>IPTV that heals itself.</b><br>
  Switches to another copy when a stream dies. Pauses live TV on every channel. Written in <a href="https://blood-lang.org">Blood</a>, window and all.
</p>

<p align="center">
  <a href="https://github.com/RMoura98/blood-iptv/stargazers"><img alt="Stars" src="https://img.shields.io/github/stars/RMoura98/blood-iptv?style=flat&color=e0263c"></a>
  <a href="LICENSE"><img alt="MIT License" src="https://img.shields.io/badge/license-MIT-2b2b2b"></a>
  <a href="#quickstart"><img alt="macOS, Linux and Windows" src="https://img.shields.io/badge/platform-macOS_·_Linux_·_Windows-2b2b2b"></a>
  <a href="https://blood-lang.org"><img alt="Written in Blood" src="https://img.shields.io/badge/written_in-Blood-e0263c"></a>
  <a href="https://github.com/sponsors/RMoura98"><img alt="Sponsor" src="https://img.shields.io/badge/sponsor-%E2%99%A5-ea4aaa"></a>
</p>

<p align="center">
  <a href="#quickstart">Quickstart</a> ·
  <a href="#what-its-for">What it's for</a> ·
  <a href="#numbers">Numbers</a> ·
  <a href="#use-the-server-with-your-player">Players</a> ·
  <a href="#server-settings">Settings</a> ·
  <a href="#good-to-know">Good to know</a>
</p>

![Watching a match: channels with logos and what's on now on the left, the picture on the right with its controls](docs/assets/app.png)

| | |
| --- | --- |
| ![The guide of one channel, next to the picture](docs/assets/guide.png) **The guide**, with programmes you can record or watch from the start | ![The gear menu with Auto, 4K, Full HD and HD](docs/assets/quality.png) **One row per channel.** The quality is in the gear menu |
| ![A film playing, with the list of films](docs/assets/film.png) **Movies and series**, which pick up where you left off | ![Settings: providers, quality, rewind length and updates](docs/assets/settings.png) **Settings**, with several providers and how far back you can go |

## Quickstart

**Mac app** (Apple silicon, macOS 15 or newer)

1. Download `Blood-IPTV-mac.zip` from the [latest release](https://github.com/RMoura98/blood-iptv/releases/latest) and unzip it.
2. The app isn't signed by Apple, so macOS blocks it the first time. Run this once: `xattr -dr com.apple.quarantine "Blood IPTV.app"`
3. Open it, and type in the login your provider gave you.

**Windows app** (Windows 10 or newer, 64-bit)

1. Download `Blood-IPTV-windows.zip` from the [latest release](https://github.com/RMoura98/blood-iptv/releases/latest) and unzip it.
2. Open `Blood IPTV.exe`. The app isn't signed, so Windows warns the first time: choose **More info**, then **Run anyway**.
3. Fill in your provider's login, or a playlist link.

**Linux app** (Ubuntu 24.04, Debian 13 or newer, and systems based on them)

```sh
curl -fsSL https://raw.githubusercontent.com/RMoura98/blood-iptv/main/install-app.sh | sh
```

Then open **Blood IPTV** from your apps. Run the same line again to update. To do it by hand, download `Blood-IPTV-linux-x64.deb` (or `-arm64`) from the [latest release](https://github.com/RMoura98/blood-iptv/releases/latest) and open it with your software installer, or run `sudo apt install ./Blood-IPTV-linux-x64.deb`.

**Server**, for a home server, TV or another player (Linux, macOS, Windows)

```sh
curl -fsSL https://raw.githubusercontent.com/RMoura98/blood-iptv/main/install.sh | sh
blood-iptv init        # writes blood-iptv.json with a made-up password; add your provider
blood-iptv
```

Then add an **Xtream** source to your player: `http://<this computer>:8080`, with the username and password from `blood-iptv.json`. On Windows (experimental), unzip `blood-iptv-windows-x64.zip` from the release instead.

Btw, since you're here already, mind dropping a star? [![Star on GitHub](https://img.shields.io/github/stars/RMoura98/blood-iptv?style=social)](https://github.com/RMoura98/blood-iptv)

## What it's for

- **Streams that die mid-match.** `PT: RTP 1 FHD`, `RTP1 HD` and `RTP 1 (Backup)` become one channel with three copies. If one is cut, or freezes for 5 seconds, the next takes over and your player stays connected.
- **One entry per channel.** Not five. Pick the quality in the player, or leave it on Auto: it measures each copy while you watch, and next time starts with the one that carries the most picture.
- **The guide.** What's on now on every channel, what's next, and what was on before. Search finds programmes too.
- **Going back.** Watch a programme from its start, or one from yesterday, on channels where your provider keeps an archive.
- **Movies and series.** They pick up where you left off, and the next episode follows by itself. MKV and most AVI files work.
- **Pausing live TV.** On any channel, in any player. Rewind up to an hour, or as long as you choose.
- **Catch-up.** Channels with a provider archive keep it, including plain playlists with `catchup` tags.
- **One-connection accounts.** Zapping closes the old channel first, so the provider doesn't lock you out.
- **Several providers at once.** They merge into one clean list, with one guide.

## Numbers

| | Blood IPTV |
| --- | ---: |
| Server, size on disk | 1.3 MB |
| Load a list of 30,000 streams | 0.05 s |
| Server processor use, 4 channels at 9 Mbit/s | 1.2% of one core |
| Server memory, those 4 channels with 15,000 in the list | 103 MB |
| Frozen stream replaced | about 8 s |

<sub>Measured on a 2-core 2.3 GHz cloud Xeon with pretend providers on the same machine. It hasn't been compared with other tools yet. Video is passed along as it is, never decoded, so no graphics card is needed.</sub>

## Keys

| Key | Does |
| --- | --- |
| Space | Pause and resume |
| ← → | Back and forward 10 seconds, or a minute with Shift |
| G | The guide |
| ↑ ↓ | Previous and next channel |
| L | Back to live |
| F, Esc, double click | Full screen on and off |
| P | A small window that stays on top, and back |
| M | Mute |
| R | Record, and stop recording |
| B | Show or hide the list |
| I | The picture's details |

## Use the server with your player

| Works with | Give it |
| --- | --- |
| **Xtream** apps | `http://<this computer>:8080`, and your username and password |
| **M3U** players, Kodi | `http://<this computer>:8080/get.php?username=U&password=P` |
| **mpv, VLC** | `http://<this computer>:8080/live/U/P/ID.m3u8` |
| **mpv, 5 minutes back** | `http://<this computer>:8080/live/U/P/ID.ts?ago=300` |

`.m3u8` links let the player pause and rewind through the buffer. `.ts` links can be paused; add `&output=ts` to the playlist address to get them. `/status?username=U&password=P` shows what is playing and the last problem.

### How pausing works

| | Provider has catch-up | Provider doesn't |
| --- | --- | --- |
| **How** | The provider replays its archive | Blood IPTV records while you watch |
| **How far back** | Days | From when you opened the channel, up to `buffer_minutes` |

## Server settings

| Setting | Default | Meaning |
| --- | --- | --- |
| `port` | 8080 | Where players connect |
| `username`, `password` | | The login for your players, not your provider's |
| `country` | none | Assumed for channels that don't name one, such as `PT`. Usually not needed |
| `quality` | auto | Prefer `4K`, `Full HD`, `HD` or `SD` |
| `buffer_dir` | `.` | Recordings go in a `blood-iptv-buffer` folder here, emptied at each start |
| `buffer_minutes` | 60 | How far back you can go. An 8 Mbit/s channel needs about 3.6 GB an hour |
| `max_buffer_gb` | 20 | Most disk space for all buffers |
| `keep_minutes` | 10 | How long a channel keeps recording after you stop watching |
| `refresh_hours` | 12 | How often the channel lists reload |

A provider's `kind` is `xtream` or `m3u` (a web address or a file). `backup_urls` lists other addresses for the same Xtream account; they stand in when the main one is down.

## Good to know

It's early. Not there yet:

- **The Linux app is new.** It comes as a package for Ubuntu and Debian only, and has been tested less than the others.
- **Some old films on a Mac.** AVI films with H.264 video play, but ones with Xvid or DivX video, and WMV, only play on Windows and Linux.
- **HEVC channels** need the HEVC Video Extensions from the Microsoft Store on Windows. Auto still tries 4K last.
- **MPEG-2 channels** don't play in the app, because the Mac and Windows players don't take them. It uses another copy when there is one, and says so when there isn't.
- **HLS channels with DRM** don't play.
- **Switching needs a second copy.** With only one, there's nothing to switch to.
- **`https://` addresses use `curl`**, because Blood's own TLS hasn't been audited.
- **Keep the server at home.** Don't open its port to the internet: see [Is it safe?](#is-it-safe)

Blood IPTV includes no channels. Use it with services you're entitled to watch.

## Is it safe?

- **The app** only answers the computer it runs on, with a password made up at each start.
- **The server** is made for your home network. It turns a device away for a minute after 20 wrong logins, and `blood-iptv init` makes up a password that can't be guessed. The code was reviewed by Claude, not by an outside security firm.
- **Nothing is encrypted.** Players send the username and password inside plain `http://` addresses, so anyone who can watch your network's traffic can read them. Don't reuse a password you use elsewhere.
- **Away from home,** connect through a VPN such as [WireGuard](https://www.wireguard.com) or [Tailscale](https://tailscale.com), and use the same address as at home. Don't forward the port on your router. HTTPS proxies aren't supported yet: the playlists would still point to `http://`.
- **Provider logins** are kept as plain text in the settings file. `init` makes that file readable by your user only (not on Windows).
- **Disk use:** `max_buffer_gb` limits live channels. A film also takes up to its own size while you watch it, and is deleted afterwards.

## Build from source

Needs [Blood](https://blood-lang.org) 0.0.28 and Clang 16 or newer.

```sh
blood test
tools/make_app.sh dist                                  # the Mac app, on a Mac
tools/linux_deps.sh && tools/make_deb.sh dist           # the Linux app, on Ubuntu or Debian
blood build blood_iptv.server.main -o blood-iptv         # the server
python3 tests/e2e.py ./blood-iptv   # needs ffmpeg; cuts, freezes and pauses pretend streams
```

## Support

If this saved your match, you can [sponsor the project](https://github.com/sponsors/RMoura98). Stars and bug reports help too.

## Thanks

The Linux app plays with [mpv](https://mpv.io)'s library and draws with [wgpu-native](https://github.com/gfx-rs/wgpu-native).

Ideas came from studying [pvr.iptvsimple](https://github.com/kodi-pvr/pvr.iptvsimple), [inputstream.ffmpegdirect](https://github.com/xbmc/inputstream.ffmpegdirect) and [IPTVnator](https://github.com/4gray/iptvnator). No code was copied. The tone of this page owes a lot to [Blood Browser](https://github.com/context-dot-dev/blood-browser).

## License

[MIT](LICENSE)

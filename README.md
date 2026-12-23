# YT Proxy

A lightweight YouTube web player for older iPads on a trusted home network. The Windows PC runs Docker Desktop and the iPad plays H.264 video and AAC audio through Safari. The project was developed and tested with AI assistance.

## Quick start for r14.1

1. Install Docker Desktop on Windows and start it in Linux container mode.
2. Download the [source ZIP](https://github.com/amorathecat1/Yt-Proxy/archive/refs/heads/main.zip) and extract the entire folder.
3. Run `start.bat`. The first build downloads the dependencies.
4. On the PC, open [localhost:8001](http://localhost:8001). On an iPad connected to the same network, open `http://YOUR-PC-LAN-IP:8001` in Safari. Optionally use Share → Add to Home Screen.

Search and playback work without linking Google. See [the setup guide](README.txt) for optional read-only Google authorization, subscription refresh, troubleshooting and removal. Run `stop.bat` to stop both containers and retain your data.

## Playback

- Native HLS is preferred. Compatibility mode uses FFmpeg to repackage streams without re-encoding video. Compatibility playback has one shared session.
- Choose a quality limit under the player. Resolution comes from the player. Source frame rate and estimated bitrate come from stream metadata.
- The original iPad Mini on iOS 9.3.5 played 1080p30 and 720p60 in testing. For smoother startup on the Mini choose 720p60. The ninth-generation iPad played 1080p60. Availability varies by video.
- The iPad (3rd generation) running iOS 8.4.1 played videos without issues using the same setup.
- Refresh updates the imported library on demand. Watch Later and history stay in the browser.

## Privacy and network access

The player uses HTTP and has no access password. Anyone who can reach port 8001 can see imported data and request refreshes. Keep it on a trusted private network and do not forward the port to the internet.

The player and sync worker use separate containers. Only the worker and local account helpers mount the credential volume. Keep client.json, login codes, Docker volumes and tokens private. Existing volume names retain the old ytproxy-test prefix for upgrade compatibility.

YouTube changes can affect playback.

## Earlier versions

[Browse or download individual revisions](REVISIONS.md), including the original port 8000 build, r1 through r14.1, the intermediate r13 updates and the HLS diagnostic.

## Project layout

| File | Purpose |
| --- | --- |
| `ytproxy.py` | HTTP server, format selection, playback and media relay |
| `visual.py` | Pages, styles, watch history and playback controls |
| `feed.mjs` | Related video lookup |
| `login.py` | Local Google authorization helper |
| `sync.py` | Isolated subscription and library updates |
| `test_proxy.py` | Offline tests. Run with `python -m unittest` from this directory. |

## Dependencies and permissions

The Docker build obtains Python, Node.js, FFmpeg, yt-dlp, Deno, Google Auth libraries and YouTube.js separately. Their own licenses apply. The repository includes dependency declarations and checksums. It does not ship those programs, container images, YouTube videos or account exports. Some downloads use upstream latest releases, so a historical checkout may build with newer dependencies.

Use only with content and services you are authorized to access. This project is independent of YouTube and Google.

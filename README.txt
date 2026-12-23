YT Proxy r14.1  /  Windows Docker Desktop  /  port 8001

Update
The player and worker are now ytproxy-player and ytproxy-sync.
The image is ytproxy:local. Existing volume names stay unchanged.
Extract into the existing proxy folder, keeping client.json private.
Run start.bat and wait for both containers. Close and reopen the iPad app.
Your existing Docker volumes and shortcut are reused. No login is needed
unless the account is unlinked or authorization has expired.

Playback
Choose 1080p60 (default), 720p60, 480p or 360p. Tapping a choice reloads
the player and remembers that limit in a browser cookie. Playback may
need another tap. Live and compatibility playback can lose position.
The first two allow up to 60 fps, the last two up to 30. Lower frame
rates and sizes are possible, depending on available H.264/AAC streams.
The resolution next to Playing comes from the video element. Source
fps and optional approximate bitrate come from stream metadata. They
are not a measurement of frames displayed or network throughput.
Native HLS relays segments. Compatibility playback repackages streams
with FFmpeg. Both keep the original video encoding. Compatibility
playback uses one shared session. 1080p60 may exceed the original
Mini's capabilities. If playback stutters or stalls, choose 720p60.
A reported playback error above 720p triggers a lower-quality retry.
Refresh on Home, Library or Subscriptions requests a manual update.
Use only on your trusted home network.

Google sign-in (optional)

No API key needed. This uses your own Google Desktop OAuth client.
Keep the client JSON private. Never send it, codes or cookies to anyone.

A. Visit https://console.cloud.google.com/ and sign in. Open the project
   selector, choose New Project, name it YT Proxy and select it.
B. Go to https://console.cloud.google.com/apis/library/youtube.googleapis.com
   Confirm the same project. Enable YouTube Data API v3.
C. Open Google Auth Platform at https://console.cloud.google.com/auth/overview
   Click Get started if shown. Use YT Proxy as app name, your own
   email for support and contact, and External for audience. Leave it in
   Testing for this personal trial. Under Audience > Test users, add
   the Google account you will use to sign in. Save.
D. Data Access > Add or remove scopes. Search for youtube.readonly.
   Select only https://www.googleapis.com/auth/youtube.readonly
   (View your YouTube account). Update and save.
E. Clients > Create client > Desktop app. Name it YT Proxy PC.
   Click Create and download the JSON at creation time. Save it beside
   login.bat with the exact filename client.json. In Windows Explorer
   use View > Show > File name extensions to avoid client.json.json.
   The Docker build excludes your JSON. Keep it out of shared ZIP files.
F. Run start.bat first. Then double-click login.bat. Confirm if comfortable
   sharing the sample on your home network. Keep that window open until
   finished. A temporary helper listens on this PC's loopback port 8765.
   Wait for the console message. Manually open the following link
   http://127.0.0.1:8765/start on that same PC. You have five minutes.
G. Sign in only on Google's site. Choose the account/channel you use for
   YouTube. Confirm the project name and read-only permission. If unexpected
   permissions appear, cancel. Google may label your own test app unverified.
   Once connected, open Library to check progress.
H. Under From your subscriptions, tap Related for suggestions or a title
   to play it. If empty, check the selected account has subscriptions.

MANUAL UPDATES
For an existing project go to https://console.cloud.google.com/auth/audience
Select your project. External projects in Testing generally issue YouTube
refresh tokens for seven days. To avoid this limit, choose Publish app,
confirm In production, then run login.bat again. This broadens the Google
OAuth audience beyond test users. Only approve your own project and the
read-only YouTube permission. Google can still revoke access.

The sign-in helper requests offline access. The new ytproxy-sync
container runs alongside ytproxy-player. The local ytproxy-test-auth volume
holds a refresh token, client settings and subscription cache. Treat this
volume as private. Files there are not encrypted by this app. The player
does not mount it. Do not expose port 8001 outside your trusted network.
Anyone who can reach the player can see the imported library and ask for
a refresh. The player never needs the token.

The first pass checks all subscribed channels with accessible upload lists.
Allow several minutes. Each pass uses up to 50 recent entries per channel,
ranks candidates by publication time and shows up to 200 public videos.
This can differ from YouTube's own feed. After an initial import at sign-in,
only the Refresh button requests a sync. Launching the app, restarting
Docker or browsing your feed does not trigger a scheduled API check.
Full mode includes up to 100
public-video likes and up to 20 public playlists from the first 50 owned
playlists, up to 100 videos each. Watch Later and History remain local.

Tap Refresh in Subscriptions or Library for a full scan. Leave the page
open for progress or return later. A five-minute cooldown applies after
a full scan. A local budget limits this worker to at most 8500 list calls
per rolling 24 hours. Other uses of your Google project can reduce the
quota available. Failed refreshes keep your last successful feed.
Run login.bat if access expires. When changing accounts sign out first
to remove the previous feed.

CLEANUP AND TROUBLESHOOTING
signout.bat or clear-sample.bat disconnects and deletes imported data. Reload Home. To revoke app access
visit https://myaccount.google.com/connections and remove YT Proxy.
Delete client.json when done if you no longer want local sign-in.
stop.bat stops both containers and keeps the authorization and data.
To remove all saved data, clear the sample first, stop the proxy, then run
docker volume rm ytproxy-test-sample ytproxy-test-auth ytproxy-test-jobs
docker image rm ytproxy:local
A missing ytproxy-login container when stopping is normal.
If the PC works and iPad fails, confirm both are on the same home network
and TCP 8001 is allowed only on the Windows private network.
Port busy? Check Docker Desktop for a different app using 8001 or 8765.
Access denied? Confirm the test user, Desktop client and API project match.
If a feed fails, inspect Docker Desktop > ytproxy-player > Logs.
If reporting a problem, share the step and error only. Remove URLs,
identifiers, credentials and personal information first.

r13: adds /audio?v=VIDEOID, which streams that video as MP3 for bots and players. Nothing is saved to disk.

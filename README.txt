YT PROXY   /   R12   /   PORT 8001 TEST
Windows 11, x64 Docker Desktop running Linux containers

Your usual app stays on 8000. This copy uses a different image, container,
storage and port. Home Screen link handling is retained.
No change to your existing shortcut is needed.

1. START OR UPDATE
Already on R11? Extract all files over the existing test folder or use a
new folder. Keep client.json private. Your imported sample lives in the
same Docker volume. An existing R11 login carries over. No new login needed.

Extract the entire ZIP into its own folder, e.g. G:\ytproxy-test.
Start Docker Desktop. Double-click start.bat and wait for the build.
No browser opens automatically. Tap the menu at top left to see 8001 r12.
The command window can be closed once the test starts.
On the Mini use Safari and the same PC address as usual but end it in
:8001 instead of :8000. Example http://192.0.2.50:8001
Use your PC's actual IP. If desired, add a separate YT Test shortcut
to test standalone playback. Do not delete your original shortcut.
Use only on a trusted private home network. Do not forward ports.
The test page is plain HTTP. Anyone who can reach 8001 can see the
sample and control test playback. No accounts or pairing on that page.

2. YOUR NEW HOME SCREEN
The existing subscription sample displays immediately. For a new connection,
run login.bat after starting R12. Choose S for subscriptions or F to include
likes and public playlists. Open http://127.0.0.1:8765/start manually on
that PC when prompted. Use the same Google project and client.json.
After connecting, open Library to follow the first import.
Refresh Home on the iPad after it finishes.

Library shows the last import time and lists. For You mixes related results
based on your subscription uploads. Up next appears beside the player in
landscape, below it in portrait. Use the menu for playback tests.
History and Watch Later are local to this browser and address. Safari and a
Home Screen shortcut may have separate storage. Tap + Watch Later on the
player to save a video. Tap Saved to undo. Each local list holds 100 items.
A Direct video watched for 5 seconds with over 8 seconds left can resume
when reopened. Classic uses a sliding window and cannot reliably resume.
To delete local lists open History or Watch Later and choose Clear list.

TEST PLAYBACK
Search, pasted links, subscriptions, For You and Up Next all try Direct HLS.
The default prefers 720p60, then 720p30 and lower compatible HLS streams
down through 360p. Quality buttons set ceilings. The status line shows the
actual selected source. Direct uses H.264 video and separate AAC audio.
The proxy relays those segments without FFmpeg. It remembers successful
lookups in RAM for five minutes (up to 12 videos). Fresh lookup skips it.

If Direct cannot start, Classic uses FFmpeg to repackage compatible streams.
A reported player error switches to Classic once. Tap Play again if needed.
If Safari stalls silently, tap Classic manually. Switching to Classic can
restart the video. Its seek range may be shorter. Live streams use Classic.
The service cannot guarantee playback of every video.

Try the Sample benchmark and then reopen it to check Cached lookup.
Try https://youtu.be/jNQXAC9IVRw for a 30 fps test. Look below the player
for Direct plus format numbers or Classic plus the fallback reason.

3. GOOGLE SIGN-IN TEST (optional, only on the Windows PC)
No API key needed. This uses your own Google Desktop OAuth client.
Keep the client JSON private. Never send it, codes or cookies to anyone.

A. Visit https://console.cloud.google.com/ and sign in. Open the project
   selector, choose New Project, name it YT Proxy Test and select it.
B. Go to https://console.cloud.google.com/apis/library/youtube.googleapis.com
   Confirm the same project. Enable YouTube Data API v3.
C. Open Google Auth Platform at https://console.cloud.google.com/auth/overview
   Click Get started if shown. Use YT Proxy Test as app name, your own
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

The sign-in helper requests offline access. The new ytproxy-test-sync
container runs alongside ytproxy-test. The local ytproxy-test-auth volume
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
visit https://myaccount.google.com/connections and remove YT Proxy Test.
Delete client.json when done if you no longer want local sign-in.
stop.bat stops both containers and keeps the authorization and data.
To remove all test data, clear the sample first, stop the test, then run
docker volume rm ytproxy-test-sample ytproxy-test-auth ytproxy-test-jobs
docker image rm ytproxy-test:local
A missing test-login container when stopping is normal.
If the PC works and iPad fails, confirm both are on the same home network
and TCP 8001 is allowed only on the Windows private network.
Port busy? Check Docker Desktop for a different app using 8001 or 8765.
Access denied? Confirm the test user, Desktop client and API project match.
If a feed fails, inspect Docker Desktop > ytproxy-test > Logs.
If reporting a problem, share the step and error only. Remove URLs,
identifiers, credentials and personal information first.

r13: adds /audio?v=VIDEOID, which streams that video as MP3 for bots and players. Nothing is saved to disk.

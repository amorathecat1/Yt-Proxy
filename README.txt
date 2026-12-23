YT PROXY   /   R9   /   PORT 8001 TEST
Windows 11, x64 Docker Desktop running Linux containers

Your usual app stays on 8000. This copy uses a different image, container,
storage and port. It keeps the old layout and Home Screen link handling.
No change to your existing shortcut is needed.

1. START OR UPDATE
Already on R8? Extract all files over the existing test folder or use a
new folder. Keep client.json private. Your imported sample lives in the
same Docker volume. You can skip sign-in if you already imported it.

Extract the entire ZIP into its own folder, e.g. G:\ytproxy-test.
Start Docker Desktop. Double-click start.bat and wait for the build.
No browser opens automatically. Look for 8001 r9 after reloading Home.
The command window can be closed once the test starts.
On the Mini use Safari and the same PC address as usual but end it in
:8001 instead of :8000. Example http://192.0.2.50:8001
Use your PC's actual IP. If desired, add a separate YT Test shortcut
to test standalone playback. Do not delete your original shortcut.
Use only on a trusted private home network. Do not forward ports.
The test page is plain HTTP. Anyone who can reach 8001 can see the
sample and control test playback. No accounts or pairing on that page.

2. TEST PLAYBACK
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

CHECK RECOMMENDATIONS
Tap Up next for Big Buck Bunny. Then Home and Me at the zoo.
Look for a count and different videos. Neither check starts playback.
Check signed-out Home separately. Zero results here is possible.
Search or paste a video URL to play. Scroll below Quality for Up next.
Tap a suggestion to play it. One test video plays at a time.
These are anonymous YouTube suggestions, even after the sign-in test.
For You mixes suggestions from three random imported uploads when available.
The service can change or block requests. No made-up fallback results.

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
   Once the browser reports the import count, tap Home in YT Test.
H. Under From your subscriptions, tap Related for suggestions or a title
   to play it. If empty, check the selected account has subscriptions.

HOW THE TEST USES YOUR ACCOUNT
The helper reads up to 50 subscriptions, samples up to eight channels,
and looks at up to four recent uploads per channel for one public video.
It saves just public video IDs, dates, titles and channel names in a
Docker volume. These choices can reveal your interests. It does not save
subscription lists, passwords or account tokens. The player only mounts
the sample read-only. Your browser may stay signed into Google.
This is a snapshot. Run login.bat again to refresh it. It does not sync
watch history or fetch your personalized YouTube Home. No Google credentials
are shared with YouTube.js, yt-dlp or the iPad.

CLEANUP AND TROUBLESHOOTING
clear-sample.bat clears the snapshot. Reload Home. To revoke app access
visit https://myaccount.google.com/connections and remove YT Proxy Test.
Delete client.json when done if you no longer want local sign-in.
stop.bat removes only the test containers and keeps the sample.
To remove all test data, clear the sample first, stop the test, then run
docker volume rm ytproxy-test-sample
docker image rm ytproxy-test:local
A missing test-login container when stopping is normal.
If the PC works and iPad fails, confirm both are on the same home network
and TCP 8001 is allowed only on the Windows private network.
Port busy? Check Docker Desktop for a different app using 8001 or 8765.
Access denied? Confirm the test user, Desktop client and API project match.
If a feed fails, inspect Docker Desktop > ytproxy-test > Logs.
If reporting a problem, share the step and error only. Remove URLs,
identifiers, credentials and personal information first.

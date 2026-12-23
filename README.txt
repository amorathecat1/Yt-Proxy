==============================================================
  YT PROXY  -  Watch YouTube on an OLD iPad / iPhone / any device
==============================================================

WHAT IS THIS?
Old iPads (like the iPad Mini 1 on iOS 9) can't run the YouTube app
or the modern YouTube website any more. This little program runs on
YOUR computer, grabs the video from YouTube, and hands it to the old
device in a format it understands. The old device just opens a simple
web page on your home network: search, tap, watch. Up to 720p
(including 60fps videos if the video has them).

It does NOT download videos to your hard drive. It only keeps a small
temporary buffer that is deleted when you stop it.

WHAT YOU NEED
  1. A Windows PC (Mac/Linux also work, see the bottom of this file).
  2. Docker Desktop (free, we install it in Step 1).
  3. The PC must be ON and on the SAME Wi-Fi/network as the iPad.
  4. About 1 GB of free disk space for Docker.

LIMITS (so you know what to expect)
  - No YouTube sign-in, subscriptions, comments or history.
  - Search, play, and 3 quality links (720p60 / 720p30 / 480p). That's it.
  - Takes about 10 seconds to start a video. Tap the play button
    yourself, old iPads won't autoplay.
  - No scrubbing/seeking (the video is built live as you watch).
  - Only one video can play at a time.
  - Max quality is 720p (that is all old iPads can handle).
  - Videos with no H.264 version may not play.


--------------------------------------------------------------
STEP 1 - INSTALL DOCKER DESKTOP  (one time)
--------------------------------------------------------------
  a) Go to: https://www.docker.com/products/docker-desktop/
  b) Click Download for Windows and run the installer.
  c) Leave the default options ticked (it may mention "WSL 2",
     that is fine, keep it ticked).
  d) Restart your PC if it asks.
  e) Open "Docker Desktop" from the Start menu. Accept the terms.
     You can skip signing in / surveys if it lets you.
  f) Wait until it says "Engine running" (green, bottom left).
     Docker Desktop MUST stay open/running for this to work.

--------------------------------------------------------------
STEP 2 - UNZIP THIS FILE
--------------------------------------------------------------
  Right-click the zip > Extract All. Put it somewhere simple like
      C:\yt-proxy
  Avoid putting it in a deeply nested folder. Open the folder named
  "ytproxy" - you should see these files:
      Dockerfile   ytproxy.py   start.bat   update.bat   stop.bat

--------------------------------------------------------------
STEP 3 - START IT  (easy way)
--------------------------------------------------------------
  Double-click   start.bat

  A black window opens and does everything. The FIRST time it takes
  a few minutes (it downloads tools). When it says "DONE" it is
  running. It also lists your computer's IPv4 address(es).

  Prefer typing commands yourself? See "MANUAL COMMANDS" below.

--------------------------------------------------------------
STEP 4 - FIND YOUR COMPUTER'S ADDRESS
--------------------------------------------------------------
  start.bat prints it. Or do it yourself:
    1. Press the Windows key, type   cmd   and press Enter.
    2. Type   ipconfig   and press Enter.
    3. Look for "IPv4 Address" under your Wi-Fi or Ethernet adapter.
       It looks like   192.0.2.50   or   192.0.2.51
    IGNORE addresses under "vEthernet", "WSL" or "Docker"
    (usually start with 172.). Those are NOT the right ones.

  TIP: In your router settings, give this PC a fixed ("reserved")
  IP address so it never changes.

--------------------------------------------------------------
STEP 5 - OPEN IT ON YOUR IPAD / PHONE
--------------------------------------------------------------
  1. Make sure the iPad is on the SAME Wi-Fi as the PC.
  2. Open Safari and type (using YOUR address):
         http://192.0.2.50:8000
     It must start with http:// (NOT https://) and end with :8000
  3. You should see a search box. Search for a video, tap one,
     wait ~10 seconds, tap play.

  MAKE IT LOOK LIKE AN APP (optional):
  In Safari tap the Share icon > "Add to Home Screen". Open it from
  the new red play-button icon and it runs full screen with no
  browser bars. There are Back and Home links at the top of pages.
  (If you change the address later, delete the icon and re-add it.)

--------------------------------------------------------------
IF THE IPAD CAN'T CONNECT (Windows Firewall)
--------------------------------------------------------------
  Windows may block the iPad. To allow it:
    1. Press the Windows key, type   cmd
    2. RIGHT-CLICK "Command Prompt" > "Run as administrator"
    3. Paste this and press Enter:

  netsh advfirewall firewall add rule name="ytproxy" dir=in action=allow protocol=TCP localport=8000

  Then try the iPad again.


--------------------------------------------------------------
EVERYDAY USE
--------------------------------------------------------------
  Once started, it keeps running in the background and comes back
  by itself when Docker Desktop starts (e.g. after a reboot).
  You do NOT need to run anything again. Just make sure the PC is on
  and Docker Desktop is running, then open the iPad bookmark.

  Stop it:      double-click stop.bat
  Start again:  double-click start.bat

--------------------------------------------------------------
IT STOPPED WORKING / VIDEOS WON'T PLAY?
--------------------------------------------------------------
  YouTube changes things every few weeks and the downloader tool
  (yt-dlp) needs updating. Fix it by double-clicking:

      update.bat

  This rebuilds everything with the newest yt-dlp. Takes a few minutes.


--------------------------------------------------------------
TROUBLESHOOTING
--------------------------------------------------------------
  "Cannot connect to the Docker daemon" / start.bat errors
      Docker Desktop isn't running. Open it, wait for "Engine
      running", try again.

  iPad says it can't connect to the server
      - Is the iPad on the same Wi-Fi as the PC?
      - Did you type http:// (not https://) and :8000 at the end?
      - Is it the right IPv4 address (not a 172.x WSL one)?
      - Run the firewall command above.
      - Is the container running? In cmd type:  docker ps
        You should see "ytproxy" listed.

  "port is already allocated" / address already in use
      Something else is using port 8000. Run stop.bat and try
      start.bat again. If it persists, restart Docker Desktop.

  Search works but video won't start / error on page
      Run update.bat (yt-dlp is probably out of date). If the error
      persists, view the logs:   docker logs ytproxy

  Video freezes or stutters
      Tap the "720p30" or "480p" link under the video.
      Weak Wi-Fi on old iPads is the usual cause.

  Black screen but sound works (or reverse)
      Tap a different quality link, or try another video. Some
      videos don't have a format old iPads can play.

  Port 8000 is already used for something you want to keep
      Edit start.bat: change  -p 8000:8000  to  -p 8080:8000
      then use http://YOUR-ADDRESS:8080 on the iPad.


--------------------------------------------------------------
MANUAL COMMANDS  (what the .bat files do, for the curious)
--------------------------------------------------------------
  Open cmd IN the ytproxy folder (click the folder's address bar in
  File Explorer, type  cmd  and press Enter). Then run these ONE AT
  A TIME:

  Build it (first time or after changing files):
      docker build -t ytproxy .

  Run it:
      docker run -d --name ytproxy --restart unless-stopped -p 8000:8000 ytproxy

  Check it's running:
      docker ps

  See logs / errors:
      docker logs ytproxy

  Stop and remove it:
      docker stop ytproxy
      docker rm ytproxy

  Update (newest yt-dlp), then run it again:
      docker stop ytproxy
      docker rm ytproxy
      docker build --no-cache -t ytproxy .
      docker run -d --name ytproxy --restart unless-stopped -p 8000:8000 ytproxy

  NOTE: if you are not in the ytproxy folder you will get
  "failed to read dockerfile: no such file". Use
      cd /d C:\yt-proxy\ytproxy
  (change the path to wherever you put it) to get there first.


--------------------------------------------------------------
MAC / LINUX
--------------------------------------------------------------
  Install Docker Desktop (Mac) or Docker Engine (Linux), open a
  terminal in the ytproxy folder and run the same docker build /
  docker run commands from above. Find your address with:
      Mac:    ipconfig getifaddr en0
      Linux:  hostname -I


--------------------------------------------------------------
IMPORTANT: SAFETY
--------------------------------------------------------------
  - Keep this on your HOME network only. It has no password.
    DO NOT port-forward port 8000 on your router or put it on the
    open internet.
  - It is meant for personal use on your own devices. YouTube's
    terms restrict downloading/redistributing videos, so don't use
    this to save, share or republish content.
  - No data is sent anywhere except to YouTube, from your own PC.


--------------------------------------------------------------
WHAT'S INSIDE THE BOX  (links to the tools it uses)
--------------------------------------------------------------
  yt-dlp  - finds and fetches the YouTube video streams
            https://github.com/yt-dlp/yt-dlp
  ffmpeg  - repackages the video into HLS for old iPads
            https://ffmpeg.org
  deno    - small JavaScript runtime yt-dlp uses for YouTube
            https://deno.com
  Docker  - runs all of the above in a tidy box so you don't have
            to install any of it yourself
            https://www.docker.com/products/docker-desktop/

  You do NOT need to install yt-dlp, ffmpeg or deno yourself.
  The Dockerfile downloads them into the container automatically.
  (Only grab them from the links above if you want to run things
  without Docker, which is much harder and not covered here.)

  ytproxy.py is the small Python web server that ties it together:
  it shows the search page, calls yt-dlp, and runs ffmpeg.

Enjoy your revived old iPad!

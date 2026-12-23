Extract both files together and run Check-HLS.bat on the Windows Docker PC.
The ytproxy-test container must be running. No installation, login or rebuild.
Only the fixed benchmark aqz-KE-bpKQ is checked. yt-dlp reads metadata.
The script reads up to 2 MiB per media playlist, 512 KiB per initialization
section and 4 MiB of the first segment of each selected track into memory.
No video is saved. The script does not use Google credentials. It prints
selected diagnostic fields. A missing format or failed request is inconclusive.
This checks the packaging, not actual playback on the iPad.

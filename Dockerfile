FROM node:24-trixie-slim AS feeds
WORKDIR /app
COPY package*.json ./
RUN npm ci --ignore-scripts --no-fund --no-audit
COPY feed.mjs ./
RUN node -e "import('youtubei.js').then(m=>{if(!m.Innertube)process.exit(1)})"

FROM python:3.12-slim-trixie
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg curl unzip ca-certificates libstdc++6 && rm -rf /var/lib/apt/lists/*
RUN curl -fSL --retry 3 -o /usr/local/bin/yt-dlp https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp_linux && chmod +x /usr/local/bin/yt-dlp
RUN curl -fSL --retry 3 -o /tmp/deno.zip https://github.com/denoland/deno/releases/latest/download/deno-x86_64-unknown-linux-gnu.zip && unzip /tmp/deno.zip -d /usr/local/bin && rm /tmp/deno.zip
COPY --from=feeds /usr/local/bin/node /usr/local/bin/node
COPY --from=feeds /app /app
WORKDIR /app
COPY ytproxy.py visual.py ./
RUN node --version && yt-dlp --version && deno --version && python -m py_compile ytproxy.py visual.py
EXPOSE 8001
CMD ["python3","-u","ytproxy.py"]
RUN pip install --no-cache-dir google-auth-oauthlib==1.6.0
COPY login.py sync.py ./
RUN python -c "import login, sync"

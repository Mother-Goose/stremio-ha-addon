# ======================================================================
# Multi-stage build: extract server.js from the upstream Stremio Docker
# image, then run it on Node 20 Alpine with ffmpeg + HA-specific
# certificate handling. This removes the build-time dl.strem.io download
# and tracks the official stremio/server Docker Hub releases.
# ======================================================================

# ----------------------------------------------------------------------
# Stage 1: upstream Stremio server image (contains server.js)
# ----------------------------------------------------------------------
FROM stremio/server:v4.25.3 AS upstream

# ----------------------------------------------------------------------
# Stage 2: HA-optimized runtime
# Node 20 Alpine — has AbortController/fetch globals required by certificate.js
# (upstream image runs Node 14, which lacks the globals certificate.js needs)
# ----------------------------------------------------------------------
FROM node:20-alpine

LABEL org.opencontainers.image.source=https://github.com/Mother-Goose/stremio-ha-addon
LABEL org.opencontainers.image.description="Stremio Web Player and Server (HA wrapper)"
LABEL org.opencontainers.image.licenses=MIT

WORKDIR /stremio

# Install bash, ffmpeg, wget, curl, ca-certificates (upstream image ships no ffmpeg)
RUN apk add --no-cache bash wget curl ca-certificates ffmpeg

# Copy server.js from the upstream image (no dl.strem.io fetch at build time)
COPY --from=upstream /stremio/server.js ./server.js

# HA-specific helper scripts: cert fetch + start wrapper + https check
COPY certificate.js ./certificate.js
COPY start.sh ./start.sh
COPY check-https.sh ./check-https.sh
RUN chmod +x certificate.js start.sh check-https.sh

# --- HA-specific environment defaults ---
# Also exposed in stremio-server/config.yaml so users can override via the HA UI.
ENV FFMPEG_BIN=/usr/bin/ffmpeg
ENV FFPROBE_BIN=/usr/bin/ffprobe
ENV APP_PATH=/config/stremio
ENV NO_CORS=1
ENV CASTING_DISABLED=1
ENV WEBUI_LOCATION=https://app.strem.io/shell-v4.4/
ENV WEBUI_INTERNAL_PORT=8080

# Expose service ports (mapped via config.yaml)
# 11470 = HTTP API, 12470 = HTTPS
EXPOSE 11470 8080 12470

# start.sh: certificate fetch (if IPADDRESS set) then exec node server.js
ENTRYPOINT ["/stremio/start.sh"]

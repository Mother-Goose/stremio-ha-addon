# Stremio Server Home Assistant Add-on — Design Spec

**Date:** 2026-10-24
**Status:** Approved for implementation
**Author:** Claude Code
**Project Root:** `/Users/Rob/streamioserver/stremio-ha-addon/`

---

## Purpose & Scope

Package [Stremio/server-docker](https://github.com/Stremio/server-docker) as a
Home Assistant add-on that:

1. **Builds a container by extracting `server.js` from the official upstream
   Docker Hub image (`stremio/server:<tag>`)** — no build-time download from
   `dl.strem.io`; this lets the add-on track Docker Hub releases even when
   `dl.strem.io` lags behind.
2. Exposes HTTP (`11470`) and HTTPS (`12470`) ports on localhost
3. Installs `ffmpeg`/`ffprobe` via Alpine `apk` (the upstream image ships
   no ffmpeg; we bake them in)
4. Persists `~/.stremio-server` to a local HA volume for upgrade survival
5. Sets HA-specific defaults (`NO_CORS`, `APP_PATH`, `CASTING_DISABLED`)
6. Supports bumping to new Stremio releases by changing the `FROM` tag in the
   multi-stage Dockerfile

### Non-goals

- No automatic CI/CD pipeline (manual update step is acceptable)
- No custom transcoding logic (the upstream ffmpeg install handles this)
- No web UI proxy (HA users typically run their own reverse proxy)

---

## Background — Upstream Structure

The upstream `Dockerfile` ([source](https://github.com/Stremio/server-docker/blob/master/Dockerfile))
does these things:

1. `FROM node:14` (pinned; Node 14 is EOL but matches upstream)
2. Downloads jellyfin-ffmpeg `.deb` from `repo.jellyfin.org` → installs
3. `COPY download_server.sh download_server.sh`
4. Runs `download_server.sh` — which, when `$VERSION` is set, curls
   `https://dl.strem.io/server/$VERSION/$BUILD/server.js`
5. `COPY . .` (overlays repo files for custom builds)
6. Exposes `11470` (HTTP), `12470` (HTTPS)
7. ENV vars: `FFMPEG_BIN`, `FFPROBE_BIN`, `APP_PATH`, `NO_CORS`,
   `CASTING_DISABLED=1`
8. `ENTRYPOINT ["node", "server.js"]`
9. `VOLUME ["/root/.stremio-server"]`

The upstream `docker-compose.yml` mounts:
- `/bin/ffmpeg:/bin/ffmpeg:ro`
- `/bin/ffprobe:/bin/ffprobe:ro`
- Sets `FFMPEG_BIN=/bin/ffmpeg`, `FFPROBE_BIN=/bin/ffprobe`

**Key insight:** the upstream image ships no ffmpeg. Since we no longer install
the jellyfin-ffmpeg `.deb`, ffmpeg/ffprobe are installed via Alpine `apk`
(`/usr/bin/ffmpeg`, `/usr/bin/ffprobe`) and `FFMPEG_BIN`/`FFPROBE_BIN` are
set to those paths.

[1]: https://github.com/jellyfin/jellyfin-ffmpeg "jellyfin-ffmpeg packaging repo"

---

## Selected Approach: Multi-stage build from upstream Docker Hub image

We build a **two-stage Dockerfile**: stage 1 is `stremio/server:<tag>` (the
official Docker Hub image, used only to supply `server.js`), and stage 2 is a
`node:20-alpine` runtime that installs `ffmpeg`, copies `server.js` from stage
1, and runs our HA-specific `start.sh` (certificate fetch + `node server.js`).

Why not a single stage (just `FROM stremio/server:<tag>`)?
The upstream image runs **Node 14**, which lacks the global `fetch` /
`AbortController` that our `certificate.js` requires, and it **ships no
ffmpeg**. The multi-stage runtime gives us Node 20 + ffmpeg while still
tracking the upstream image's `server.js`.

**Why not Option B (remote Dockerfile URL)?**
The upstream Dockerfile fetches `server.js` from `dl.strem.io` at build time,
which lags behind Docker Hub (Docker Hub had v4.25.3 while `dl.strem.io`
stopped at v4.22.0).

**Why not Option C (prebuilt image directly)?**
Adds CI + registry complexity and inherits the Node 14 / no-ffmpeg issues above.

### Update Flow

When Stremio publishes a new Docker Hub tag (e.g., `v4.25.3`):

1. **Bump the `FROM` tag** in `stremio-server/Dockerfile` from
   `stremio/server:v4.22.0 AS upstream` to the new tag.
2. **Bump the add-on `version`** in `stremio-server/config.yaml` (e.g.,
   `4.22.0-1` → `4.25.3-1`).
3. **HA users** — if registered as a repository, they get a notification to
   update. No data loss (volume mounted).

This is **minimal ongoing maintenance** because the upstream image is small
and the version is pinned in one `FROM` line.

---

## File Structure

```
stremio-ha-addon/
├── stremio-server/
│   ├── Dockerfile          (multi-stage: stremio/server → node:20-alpine)
│   ├── config.yaml         (HA add-on manifest)
│   ├── certificate.js      (cert fetch for HTTPS)
│   ├── start.sh            (entrypoint: cert fetch → node server.js)
│   └── download_server.sh  (kept for reference; no longer used at build time)
├── README.md
├── CHANGELOG.md
└── docs/
    └── config.md
```

---

## File-by-File Design

### `Dockerfile` — multi-stage build (upstream image + Node 20 runtime)

```dockerfile
# Stage 1: upstream Stremio server image (contains server.js)
FROM stremio/server:v4.22.0 AS upstream

# Stage 2: HA-optimized runtime (Node 20 for certificate.js globals; apk ffmpeg)
FROM node:20-alpine

RUN apk add --no-cache bash wget ca-certificates ffmpeg

WORKDIR /stremio

# Copy server.js from upstream image (no dl.strem.io fetch at build time)
COPY --from=upstream /stremio/server.js ./server.js

# HA-specific helper scripts: cert fetch + start wrapper
COPY certificate.js ./certificate.js
COPY start.sh ./start.sh
RUN chmod +x certificate.js start.sh

# --- HA-specific environment defaults ---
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
```

**Design decisions:**
- Stage 2 uses **Node 20 Alpine** (not upstream's Node 14) because
  `certificate.js` requires global `fetch`/`AbortController`.
- ffmpeg is installed via `apk` (upstream image ships no ffmpeg).
- `server.js` is taken from the upstream image (same binary you downloaded
  from `dl.strem.io`, but tracked via Docker Hub).
- The volume mapping is handled by HA via the `map:` section in
  `stremio-server/config.yaml`, not via a Dockerfile `VOLUME`.
- `FFMPEG_BIN`/`FFPROBE_BIN` point at `/usr/bin/` (from `apk`).
- `WEBUI_LOCATION`/`WEBUI_INTERNAL_PORT` mirror the upstream image env.

### `download_server.sh`

No longer used at build time — `server.js` is extracted from the upstream
Docker Hub image via `COPY --from=upstream`. Kept in the repo for reference
only (historical copy of the original download script).

### `config.yaml`

Points at the real `stremio-server/config.yaml`:
- `build:` contains only `dockerfile: ./Dockerfile` (no build args; the
  upstream version is pinned via the `FROM` tag in the Dockerfile)
- `ports:` maps `11470/tcp`, `8085/tcp` (→ 8080), `12470/tcp`
- `map:` maps the add-on data dir to `/config/stremio`
- `environment:` sets `APP_PATH=/config/stremio`
- `options:` lists user-configurable Stremio env vars (with `legacy: true`
  they are passed as Docker env vars)
- `legacy: true`, `host_network: false`, `arch: [amd64, aarch64, armv7]`

**Versioning scheme:** `<stremio-version>-<addon-build>` (e.g., `4.22.0-1`).
- `4.22.0` = upstream server.js version (pinned via `FROM stremio/server:v4.22.0`)
- `-1` = revision of this add-on packaging

**Architecture support:** `amd64` (x86_64), `aarch64` (ARM 64-bit), `armv7` (32-bit ARM)
match HA-supported boards. Upstream Docker Hub image is multi-arch; HA builds
each arch from the same Dockerfile.

> **Open Questions**:
1. Should we add a health check that the container responds on 11470?
2. SO_REUSEADDR workaround — some HA installs report port-binding lag during
   HA restart; revisit if users hit it.

### `README.md`

Sections:
- **Overview** — what this is
- **Installation** — steps to add repo + install
- **Configuration** — configurable env vars (table)
- **Updating** — how to bump to new Stremio version
- **Usage** — port URLs, connecting Stremio app
- **Troubleshooting** — common issues

### `CHANGELOG.md`

Keep-a-changelog format, keyed by add-on version. The `4.22.0-1` entry
documents the Docker Hub migration; future entries follow the same pattern:

```
## [4.25.3-1] - YYYY-MM-DD
- Update to Stremio server v4.25.3 (from Docker Hub image `stremio/server:v4.25.3`)
- Bump `FROM` tag in `stremio-server/Dockerfile` to `stremio/server:v4.25.3`
- Bump add-on version from 4.22.0-1 to 4.25.3-1

## [4.22.0-1] - 2026-12-31
- Update to Stremio server.js v4.22.0
- Bump add-on version from 4.20.3-1 to 4.22.0-1
- **Migrate to upstream Docker Hub images**: multi-stage Dockerfile now pulls
  `stremio/server:v4.22.0` from Docker Hub and extracts `server.js` (no more
  build-time `dl.strem.io` download via `download_server.sh`).
- Runtime now uses Node 20 Alpine (needed by `certificate.js` for global
  `fetch`/`AbortController`; upstream image ships Node 14) and installs
  ffmpeg/ffprobe via `apk` (upstream image ships no ffmpeg).
- Removed `build.args.VERSION` / `build.args.JELLYFIN_VERSION` from
  config.yaml — upstream version pinned via the `FROM` tag in Dockerfile.

## [4.20.3-1] - 2026-10-24
- Initial HA add-on package for Stremio server v4.20.3.
- Package wraps `Stremio/server-docker` upstream Dockerfile with HA-specific
  defaults (`APP_PATH=/config/stremio`, `NO_CORS=1`, `CASTING_DISABLED=1`).
- Exposes ports 11470 (HTTP) and 12470 (HTTPS).
- Persists `~/.stremio-server` under `/config/stremio` via HA volume mount.
```

### `docs/config.md`

Detailed configuration reference — full env var list with upstream docs links.

---

## Volume Mapping — Critical Detail

HA exposes `/config` in the add-on container as the persistent storage root.
The Stremio server writes to `$APP_PATH` (default `~/.stremio-server`).

Mapping:
| HA Side | Container Side | Purpose |
|---|---|---|
| `/config/stremio` | `/config/stremio` | Persistent Stremio data/config |

In `stremio-server/config.yaml`:
```yaml
map:
  - type: app_config
    path: /config/stremio
    read_only: false
```

And set `APP_PATH=/config/stremio` so the app writes directly there instead of
`~/.stremio-server`.

---

## Security Considerations

| Threat | Mitigation |
|---|---|
| `server.js` extracted from upstream Docker Hub image | Pin `FROM stremio/server:<tag>` to a tagged release, not `master` |
| ffmpeg installed from Alpine package repo | `apk add --no-cache` in Dockerfile; review on each bump |
| No TLS by default | Document that users must put a reverse proxy (NGINX/etc) in front |
| Binding to ports | Limited to localhost exposure via HA's supervisor (default) |

---

## Testing Plan

Before marking the spec complete:

1. **Build succeeds** — `docker build` of the multi-stage Dockerfile
2. **server.js sourced from upstream** — image contains `server.js` copied
   from the `stremio/server:v4.22.0` stage (not fetched from `dl.strem.io`)
3. **Container starts** — `docker run` → `start.sh` runs `node server.js`
   without crash (Node 20 provides `fetch`/`AbortController`)
4. **Port reachable** — `curl http://localhost:11470` returns JSON API spec
5. **ffmpeg available** — `ffmpeg -version` and `ffprobe -version` inside
   container work (`/usr/bin/ffmpeg`, `/usr/bin/ffprobe`)
6. **Config persists** — write settings.json, restart container → file survives
7. **Test suite passes** — `tests/test_artifacts.py` (18 tests) all green

---

## Open Questions (for post-spec review)

The Node 14 / QEMU question is moot (runtime is Node 20 Alpine). Remaining
notes (see also next to `config.yaml`): health check on 11470; SO_REUSEADDR
workaround if users hit port-binding lag.

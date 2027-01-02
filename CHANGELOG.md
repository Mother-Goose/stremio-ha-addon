# Changelog

All notable changes to this Home Assistant add-on will be documented here.

## [Unreleased]

## [4.25.3-1] - 2027-01-02
- Update to Stremio server v4.25.3 from Docker Hub image `stremio/server:v4.25.3`
- Bump `FROM` tag in `stremio-server/Dockerfile` to `stremio/server:v4.25.3`
- Bump add-on version from 4.22.0-6 to 4.25.3-1 (version format: `<stremio-version>-<addon-build>`)

## [4.22.0-6] - 2027-01-02
- Set addon version to match server version 4.22.0 with `-6` build identifier per versioning convention
- Version format: `<stremio-version>-<addon-build>` (e.g., `4.22.0-6`)

## [4.22.0-5] - 2027-01-02
- Make cert load in start.sh non-fatal (fall back to HTTP if load fails), preventing restart-loop crash when `/root/.stremio-server` directory is missing or load encounters unexpected errors
- Update Dockerfile to include `curl` dependency for `check-https.sh` (`apk add curl`)
- Bump add-on version to 4.22.0-5 to roll all migration + robustness fixes into a single release

## [4.22.0-2] - 2026-12-31
- Version bump to roll Docker Hub migration changes
- Add `check-https.sh` to validate HTTPS endpoint using `IPADDRESS` add-on parameter
- Wire `check-https.sh` into `start.sh` for automatic HTTPS check on startup

## [4.22.0-1] - 2026-12-31
- Update to Stremio server.js v4.22.0
- Bump add-on version from 4.20.3-1 to 4.22.0-1
- **Migrate to upstream Docker Hub images**: multi-stage Dockerfile
  now pulls `stremio/server:v4.22.0` from Docker Hub and extracts
  `server.js` (no more build-time `dl.strem.io` download via
  `download_server.sh`). This lets the add-on track Docker Hub releases
  (currently up to v4.25.3) even when `dl.strem.io` lags behind.
- Runtime now uses Node 20 Alpine (needed by `certificate.js` for
  global `fetch`/`AbortController`; upstream image ships Node 14) and
  installs ffmpeg/ffprobe via apk (upstream image ships no ffmpeg).
- Removed `build.args.VERSION` / `build.args.JELLYFIN_VERSION` from
  config.yaml — the upstream version is now pinned via the `FROM` tag in
  the Dockerfile.

## [4.20.3-1] - 2026-10-24

- Initial HA add-on package for Stremio server v4.20.3.
- Package wraps `Stremio/server-docker` upstream Dockerfile with HA-specific
  defaults (`APP_PATH=/config/stremio`, `NO_CORS=1`, `CASTING_DISABLED=1`).
- Exposes ports 11470 (HTTP) and 12470 (HTTPS).
- Persists `~/.stremio-server` under `/config/stremio` via HA volume mount.
- Upgrade procedure: bump `version:` + `build.args.VERSION` in `addon.yaml`.

### Upgrading from Stremio releases

See `docs/config.md` and README section "Updating to a new Stremio release".

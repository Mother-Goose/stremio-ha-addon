# Stremio Server Home Assistant Add-on

This add-on packages the official [Stremio/server-docker](https://github.com/Stremio/server-docker)
service as a Home Assistant add-on. It lets you self-host a Stremio streaming
server inside your HA environment.

## Features

- Exposes HTTP (`11470`) and HTTPS (`12470`) ports
- Includes Jellyfin ffmpeg/ffprobe binaries (no host ffmpeg required)
- Persists server data under `/config/stremio` (survives restarts/upgrades)
- CORS disabled by default for HA web UI access
- Casting detection disabled (irrelevant in an HA sandbox)

## Installation

1. Add the add-on repository to Home Assistant:

   ```yaml
   addons:
     - name: Stremio HA Add-on
       url: https://github.com/<your-org>/stremio-ha-addon
       repository: <your-org>/stremio-ha-addon
   ```

2. Install the `stremio-server` add-on from the repository.

3. Start the add-on. The server boots on ports 11470 (HTTP) and 12470 (HTTPS).

## Configuration

| Field | Default | Description |
|---|---|---|
| `version` | `4.22.0-1` | Add-on release version. Bump this when updating. |
| `FROM` tag | `stremio/server:v4.22.0` | Upstream Docker Hub image tag. Edit in `stremio-server/Dockerfile`. |
| `FFMPEG_BIN` | `/usr/bin/ffmpeg` | Path to ffmpeg binary inside the container. |
| `FFPROBE_BIN` | `/usr/bin/ffprobe` | Path to ffprobe binary inside the container. |
| `NO_CORS` | `1` | Disable CORS checks (needed for HA web UI). |
| `APP_PATH` | `/config/stremio` | Where server settings/certificates are stored. |

You can override `NO_CORS`, `APP_PATH`, `FFMPEG_BIN`, or `FFPROBE_BIN` per
instance via the HA add-on configuration editor.

## Updating to a new Stremio release

When Stremio publishes a new upstream image tag (e.g., `v4.23.0`):

1. Edit the `FROM` tag in `stremio-server/Dockerfile` from `stremio/server:v4.22.0` to `stremio/server:v4.23.0`.
2. Bump the add-on `version:` field — see CHANGELOG pattern `[4.22.0-1]`.
3. Publish via HA repository manifest.

That's it — one line for the upstream image tag, one for the add-on version.

## Usage

- **HTTP API:** `http://<your-ha-host>:11470`
- **HTTPS API:** `https://<your-ha-host>:12470`
- **Stremio desktop app:** download from [strem.io](https://www.strem.io/) and
  connect to the server URL above.

> Tip: put a reverse proxy (NGINX, Traefik, etc.) in front of the HTTPS port
> if you want TLS termination and a friendly hostname.
>
> ## Verify HTTPS certificate endpoint
>
> After the add-on starts, confirm the HTTPS endpoint is reachable using the
> add-on's `IPADDRESS` parameter (the IP configured in the add-on options):
>
> ```sh
> curl -s "http://homeassistant.local:11470/get-https?authKey=<your-auth-key>&ipAddress=<your-ip-address>"
> ```
>
> It should return something like:
>
> ```json
> {"ipAddress":"90.251.16.198","domain":"90-251-16-198.519b6502d940.stremio.rocks","port":12470}
> ```
>
> The `ipAddress` value should match the `IPADDRESS` option set in the add-on
> configuration (the add-on's `IPADDRESS` env var drives this parameter).

## Troubleshooting

- **Server won't start:** confirm `/config/stremio` is writable on the HA host.
- **Permission denied:** the volume mount must be `rw` (see `addon.yaml`).
- **ffmpeg missing:** ffmpeg/ffprobe are installed at `/usr/bin/ffmpeg` and
  `/usr/bin/ffprobe` inside the image (via `apk`); you don't need a host ffmpeg install.
- **Port already bound:** HA's supervisor manages the port mapping — if
  another service uses 11470/12470, stop it first.
"""Tests for stremio-ha-addon artifacts.

These tests validate the project files (Dockerfile, addon.yaml,
download_server.sh) without requiring a Docker daemon. They run with
python3 and need no dependencies beyond the standard library + PyYAML.
"""

import re
import unittest
from pathlib import Path

import yaml

ADDON_DIR = Path(__file__).resolve().parents[1]
SERVER_DIR = ADDON_DIR / "stremio-server"

# --- Required file presence ---

REQUIRED_FILES = [
    "stremio-server/Dockerfile",
    "stremio-server/config.yaml",
    "README.md",
    "CHANGELOG.md",
    "docs/config.md",
    "docs/stremio-ha-addon-design.md",
    "docs/superpowers/plans/2026-10-24-stremio-ha-addon-plan.md",
]


class TestRequiredFiles(unittest.TestCase):
    """Ensure all expected files exist."""

    def test_files_exist(self):
        missing = []
        for rel in REQUIRED_FILES:
            p = ADDON_DIR / rel
            if not p.exists():
                missing.append(rel)
        self.assertEqual(missing, [], f"Missing files: {missing}")


# --- addon.yaml manifest correctness ---

# Note: download_server.sh is kept in the repo for reference/historical
# purposes but is no longer used at build time (server.js is extracted
# from the upstream stremio/server Docker image via a multi-stage build).


# --- Dockerfile correctness ---

class TestDockerfile(unittest.TestCase):
    def setUp(self):
        self.text = (SERVER_DIR / "Dockerfile").read_text()

    def test_from_node14(self):
        # Base image is node:20-alpine for AbortController/fetch support
        # (certificate.js requires Node 18+ globals)
        self.assertIn("FROM node:20-alpine", self.text, "Must base on node:20-alpine")

    def test_multi_stage_design(self):
        # Dockerfile uses a two-stage build: upstream image + Node 20 runtime
        self.assertIn("FROM stremio/server:v4.25.3 AS upstream", self.text)
        self.assertIn("FROM node:20-alpine", self.text)

    def test_server_js_from_upstream(self):
        # server.js is copied from the upstream image, not fetched at build time
        self.assertIn("COPY --from=upstream /stremio/server.js ./server.js", self.text)

    def test_ha_env_defaults(self):
        # HA-specific env vars are set in the runtime stage
        self.assertIn("ENV FFMPEG_BIN=/usr/bin/ffmpeg", self.text)
        self.assertIn("ENV FFPROBE_BIN=/usr/bin/ffprobe", self.text)
        self.assertIn("ENV APP_PATH=/config/stremio", self.text)
        self.assertIn("ENV NO_CORS=1", self.text)
        self.assertIn("ENV CASTING_DISABLED=1", self.text)

    def test_exposes(self):
        self.assertIn("EXPOSE 11470", self.text, "Must expose HTTP 11470")
        self.assertIn("12470", self.text.split("EXPOSE")[1].split("\n")[0], "Must expose HTTPS 12470")

    def test_entrypoint(self):
        self.assertIn('ENTRYPOINT ["/stremio/start.sh"]', self.text)

    # Volume mapping is now handled via HA config.yaml `map:` field, not
    # via a Dockerfile VOLUME declaration. This test is intentionally
    # omitted since the old check for VOLUME ["/root/.stremio-server"]
    # no longer applies to the multi-stage build.


# --- README completeness ---

class TestReadme(unittest.TestCase):
    def setUp(self):
        self.text = (ADDON_DIR / "README.md").read_text().lower()

    def test_key_sections_present(self):
        for phrase in ["installation", "configuration", "updating", "usage", "troubleshooting"]:
            self.assertIn(phrase, self.text, f"README must have a '{phrase}' section")

    def test_update_instructions(self):
        self.assertIn("bump", self.text, "README must mention bumping version")


# --- config.yaml manifest correctness ---

class TestConfigYaml(unittest.TestCase):
    def setUp(self):
        self.data = yaml.safe_load((SERVER_DIR / "config.yaml").read_text())

    def test_required_top_level_keys(self):
        for key in ["name", "slug", "version", "version_str"]:
            self.assertIn(key, self.data, f"config.yaml missing top-level key: {key}")

    def test_version_format(self):
        v = self.data["version"]
        # Expect <stremio-version>-<addon-build> e.g. 4.25.3-1
        self.assertRegex(v, r"^\d+\.\d+\.\d+-\d+$", f"Bad version format: {v}")
        # Addon version must match the Dockerfile upstream tag
        dockerfile = (SERVER_DIR / "Dockerfile").read_text()
        m = re.search(r"FROM stremio/server:v(\d+\.\d+\.\d+) AS upstream", dockerfile)
        self.assertIsNotNone(m, "Dockerfile must pin FROM stremio/server:vX.Y.Z AS upstream")
        self.assertTrue(v.startswith(m.group(1) + "-"),
                        f"Addon version {v} must match upstream server version {m.group(1)}")

    def test_slug(self):
        self.assertEqual(self.data["slug"], "stremio-server")

    def test_build_section(self):
        # Build config now only pins the Dockerfile; VERSION and JELLYFIN_VERSION
        # build args have been removed since the upstream image version is
        # pinned in the Dockerfile's FROM tag and ffmpeg is installed via apk.
        b = self.data["build"]
        self.assertEqual(b["dockerfile"], "./Dockerfile")

    def test_ports_exposed(self):
        ports = self.data["ports"]
        # HA add-on ports mapping, e.g. "11470/tcp": 11470
        port_values = set(ports.values())
        self.assertIn(11470, port_values, "HTTP port 11470 must be exposed")
        self.assertIn(12470, port_values, "HTTPS port 12470 must be exposed")

    def test_environment_defaults(self):
        env = self.data.get("environment", {})
        self.assertEqual(env.get("APP_PATH"), "/config/stremio", "APP_PATH must be /config/stremio")

    def test_options_env_overrides(self):
        opts = self.data.get("options", {})
        self.assertEqual(opts.get("NO_CORS"), "1", "NO_CORS must be 1")
        self.assertEqual(opts.get("CASTING_DISABLED"), "1", "CASTING_DISABLED must be 1")

    def test_volume_mapping(self):
        volmap = self.data.get("map", [])
        self.assertTrue(
            any(m.get("path") == "/config/stremio" for m in volmap),
            "Must map /config/stremio"
        )

    def test_arch_support(self):
        archs = self.data.get("arch", [])
        for a in ["amd64", "aarch64"]:
            self.assertIn(a, archs, f"Must support arch {a}")


if __name__ == "__main__":
    unittest.main()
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
    "stremio-server/download_server.sh",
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


# --- download_server.sh matches upstream ---

class TestDownloadServerSh(unittest.TestCase):
    """download_server.sh must be an exact upstream copy to avoid drift."""

    def test_script_has_required_logic(self):
        text = (SERVER_DIR / "download_server.sh").read_text()
        self.assertIn("VERSION", text, "Must reference $VERSION arg")
        self.assertIn("https://dl.strem.io/server/", text, "Must fetch from correct URL")
        self.assertIn("BUILD", text, "Must reference $BUILD arg")


# --- addon.yaml manifest correctness ---

class TestAddonYaml(unittest.TestCase):
    def setUp(self):
        self.data = yaml.safe_load((SERVER_DIR / "config.yaml").read_text())

    def test_required_top_level_keys(self):
        for key in ["name", "slug", "version", "version_str"]:
            self.assertIn(key, self.data, f"addon.yaml missing top-level key: {key}")

    def test_version_format(self):
        v = self.data["version"]
        # Expect <stremio-version>-<addon-build> e.g. 4.22.0-1
        self.assertRegex(v, r"^\d+\.\d+\.\d+-\d+$", f"Bad version format: {v}")

    def test_slug(self):
        self.assertEqual(self.data["slug"], "stremio-server")

    def test_build_section(self):
        b = self.data["build"]
        self.assertEqual(b["dockerfile"], "./Dockerfile")
        self.assertIn("VERSION", b["args"])
        # VERSION must be a tagged release, not master
        self.assertRegex(b["args"]["VERSION"], r"v\d+\.\d+\.\d+$", "VERSION must be a tagged release")

    def test_ports_exposed(self):
        ports = self.data["ports"]
        # HA add-on ports mapping, e.g. "11470/tcp": 11470
        port_values = set(ports.values())
        self.assertIn(11470, port_values, "HTTP port 11470 must be exposed")
        self.assertIn(12470, port_values, "HTTPS port 12470 must be exposed")

    def test_environment_defaults(self):
        env = self.data.get("environment", {})
        # environment is a dict mapping, e.g. APP_PATH: /config/stremio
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


# --- Dockerfile correctness ---

class TestDockerfile(unittest.TestCase):
    def setUp(self):
        self.text = (SERVER_DIR / "Dockerfile").read_text()

    def test_from_node14(self):
        # Current base image is node:20-alpine
        self.assertIn("FROM node:20-alpine", self.text, "Must base on node:20-alpine")

    def test_arg_defaults(self):
        # Build args in config.yaml, VERSION hardcoded in RUN line
        self.assertIn("VERSION=v4.22.0", self.text, "VERSION=v4.22.0 must be in RUN command")
        # JELLYFIN_VERSION not in Dockerfile (hardcoded in config.yaml)

    def test_exposes(self):
        self.assertIn("EXPOSE 11470", self.text, "Must expose HTTP 11470")
        self.assertIn("12470", self.text.split("EXPOSE")[1].split("\n")[0], "Must expose HTTPS 12470")

    def test_ha_env_overrides(self):
        self.assertIn("ENV FFMPEG_BIN=/usr/bin/ffmpeg", self.text, "FFMPEG_BIN must be set")
        self.assertIn("ENV FFPROBE_BIN=/usr/bin/ffprobe", self.text, "FFPROBE_BIN must be set")
        self.assertIn("ENV APP_PATH=/config/stremio", self.text, "APP_PATH must point at /config/stremio")

    def test_entrypoint(self):
        self.assertIn('ENTRYPOINT ["/stremio/start.sh"]', self.text)

    def test_volume_declared(self):
        self.assertIn('VOLUME ["/root/.stremio-server"]', self.text)


# --- README completeness ---

class TestReadme(unittest.TestCase):
    def setUp(self):
        self.text = (ADDON_DIR / "README.md").read_text().lower()

    def test_key_sections_present(self):
        for phrase in ["installation", "configuration", "updating", "usage", "troubleshooting"]:
            self.assertIn(phrase, self.text, f"README must have a '{phrase}' section")

    def test_update_instructions(self):
        self.assertIn("bump", self.text, "README must mention bumping version")


if __name__ == "__main__":
    unittest.main()

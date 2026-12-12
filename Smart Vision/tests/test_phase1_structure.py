"""Phase 1 checks: folder structure, documentation, and config.

Uses only the Python standard library, so it runs before any packages are installed:
    py -3.11 -m unittest discover -s tests -v
"""

import importlib
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

REQUIRED_DIRS = [
    "backend/agents", "backend/api", "backend/llm", "backend/rag",
    "backend/safety", "backend/speech", "backend/tools", "backend/vision",
    "frontend/templates", "frontend/static/css", "frontend/static/js",
    "frontend/static/assets", "knowledge_base", "models", "data", "uploads", "tests",
]
REQUIRED_FILES = ["config.py", "requirements.txt", "README.md", "PROJECT_PROGRESS.md", ".gitignore"]
BACKEND_PACKAGES = ["agents", "api", "llm", "rag", "safety", "speech", "tools", "vision"]


class TestPhase1Structure(unittest.TestCase):
    def test_python_version_is_311(self):
        self.assertEqual(sys.version_info[:2], (3, 11), "Run with: py -3.11")

    def test_required_directories_exist(self):
        for d in REQUIRED_DIRS:
            with self.subTest(dir=d):
                self.assertTrue((ROOT / d).is_dir(), f"missing folder {d}")

    def test_required_files_exist(self):
        for f in REQUIRED_FILES:
            with self.subTest(file=f):
                self.assertTrue((ROOT / f).is_file(), f"missing file {f}")

    def test_backend_packages_import(self):
        for pkg in BACKEND_PACKAGES:
            with self.subTest(package=pkg):
                importlib.import_module(f"backend.{pkg}")

    def test_config_values_are_sane(self):
        config = importlib.import_module("config")
        self.assertEqual(config.HOST, "127.0.0.1")
        self.assertTrue(config.UPLOADS_DIR.is_dir())
        self.assertLess(config.DETECTION_MIN_CONFIDENCE, config.DETECTION_CONFIDENT_THRESHOLD)
        self.assertEqual(config.MAX_AGENT_STEPS, 4)
        self.assertGreater(config.MAX_UPLOAD_BYTES, 0)
        self.assertIn("not a replacement", config.DISCLAIMER)

    def test_gitignore_protects_secrets_and_models(self):
        text = (ROOT / ".gitignore").read_text(encoding="utf-8")
        for entry in (".env", ".venv/", "models/*", "uploads/*"):
            with self.subTest(entry=entry):
                self.assertIn(entry, text)


if __name__ == "__main__":
    unittest.main()

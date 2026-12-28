"""The server installs requirements.txt only, so the app may not need our development tools."""
import subprocess
import sys

from app import config

CODE = """
import importlib, pkgutil, sys
for tool in ("sqlalchemy", "alembic", "pytest", "pgserver", "psutil"):
    sys.modules[tool] = None        # importing it now fails, as it would on the server
import app
for module in pkgutil.walk_packages(app.__path__, "app."):
    importlib.import_module(module.name)
"""


def test_the_app_needs_no_development_tools():
    result = subprocess.run([sys.executable, "-c", CODE], cwd=config.BASE_DIR,
                            capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stderr[-500:]

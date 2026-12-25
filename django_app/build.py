"""Builds the folder that is uploaded to AppSail. Works on macOS, Windows and Linux.

The CLI zips the folder as it is and does not run pip, so the packages have to be
inside. The platform options fetch Linux files: compiled code for macOS or Windows
does not load on AppSail.
"""
import os
import pathlib
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
BUILD = HERE / "build"
SOURCES = ["main.py", "manage.py", "config", "rota"]  # add your own files and folders here

if BUILD.exists():
    shutil.rmtree(BUILD)
BUILD.mkdir()
subprocess.run(
    [
        sys.executable, "-m", "pip", "install",
        "--disable-pip-version-check", "--quiet", "--no-deps", "--no-compile",
        "--platform", "manylinux2014_x86_64", "--implementation", "cp",
        "--python-version", "3.13", "--only-binary=:all:",
        "--requirement", str(HERE / "requirements.txt"), "--target", str(BUILD),
    ],
    check=True,
)
for name in SOURCES:
    if (HERE / name).is_dir():
        shutil.copytree(HERE / name, BUILD / name, ignore=shutil.ignore_patterns("__pycache__"))
    else:
        shutil.copy2(HERE / name, BUILD / name)
# Runs with the packages of your virtual environment, not with the Linux ones.
subprocess.run(
    [sys.executable, "manage.py", "collectstatic", "--noinput", "--verbosity", "0"],
    cwd=HERE,
    env={**os.environ, "STATIC_ROOT": str(BUILD / "staticfiles"), "SECRET_KEY": "x" * 50, "DJANGO_LOCAL": ""},
    check=True,
)
print(f"Built {BUILD}")

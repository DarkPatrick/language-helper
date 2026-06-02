[app]
title = Language Helper
package.name = languagehelper
package.domain = org.languagehelper

source.dir = .
source.include_exts = py,kv,png,jpg,atlas,md,txt,json
source.exclude_dirs = .git,.venv,tests,__pycache__,data,.pytest_cache,.mypy_cache
source.exclude_patterns = .env,*.pyc,*.pyo,*.sqlite3,*.sqlite3-journal

version = 0.1.0
requirements = python3,kivy,sqlite3,openssl

orientation = portrait
fullscreen = 0

android.permissions = INTERNET
android.archs = arm64-v8a

[buildozer]
log_level = 2
warn_on_root = 1


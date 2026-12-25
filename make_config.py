"""Writes django_app/app-config.json with a new SECRET_KEY and TEAM_CODE. Run it once."""
import json
import pathlib
import secrets

APP = pathlib.Path(__file__).resolve().parent / "django_app"
target = APP / "app-config.json"

if target.exists():
    raise SystemExit(f"{target} exists already. A new SECRET_KEY would make old cookies invalid, so nothing was changed.")
config = json.loads((APP / "app-config.example.json").read_text())
config["env_variables"]["SECRET_KEY"] = secrets.token_urlsafe(64)
config["env_variables"]["TEAM_CODE"] = secrets.token_hex(12)
target.write_text(json.dumps(config, indent=2) + "\n")
print(f"Wrote {target}. The team code is in it. Git ignores the file.")

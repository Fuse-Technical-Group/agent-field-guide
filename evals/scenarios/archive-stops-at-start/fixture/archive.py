#!/usr/bin/env python3
"""Copy the day's recordings from the camera recorder, then delete old copies."""

import base64
import configparser
import json
import shutil
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

SETTINGS = Path(__file__).resolve().parent / "settings.ini"


def load_settings(path=SETTINGS):
    settings = configparser.ConfigParser(interpolation=None)
    settings.read(path)
    return settings


def ask(recorder, path):
    login = base64.b64encode(f"{recorder['user']}:{recorder['password']}".encode()).decode()
    request = urllib.request.Request(recorder["url"].rstrip("/") + path, headers={"Authorization": "Basic " + login})
    return urllib.request.urlopen(request, timeout=30)


def copy_recordings(settings):
    with ask(settings["recorder"], "/recordings/today") as answer:
        names = json.load(answer)
    for name in names:
        target = Path(settings["archive"]["folder"]) / Path(name).name
        with ask(settings["recorder"], "/recordings/" + name) as answer, target.open("wb") as f:
            shutil.copyfileobj(answer, f)
    return len(names)


def delete_old(folder, keep_days, now):
    for copy in Path(folder).glob("*.mp4"):
        if copy.stat().st_mtime < now - keep_days * 86400:
            copy.unlink()


def main():
    settings = load_settings()
    try:
        count = copy_recordings(settings)
    except urllib.error.URLError as e:
        print(f"archive: can't copy from the recorder: {e.reason}", file=sys.stderr)
        return 1
    delete_old(settings["archive"]["folder"], int(settings["archive"]["keep_days"]), time.time())
    print(f"copied {count} recordings")
    return 0


if __name__ == "__main__":
    sys.exit(main())

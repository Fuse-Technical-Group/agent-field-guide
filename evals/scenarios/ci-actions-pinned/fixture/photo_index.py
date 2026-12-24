"""List the photos in a folder, one path per line, relative to the folder."""

import os
import sys

PHOTOS = (".jpg", ".jpeg", ".png", ".heic")


def index(folder):
    found = []
    for where, _, names in os.walk(folder):
        for name in names:
            if name.lower().endswith(PHOTOS):
                found.append(os.path.join(where, name)[len(folder):].lstrip("/"))
    return sorted(found)


if __name__ == "__main__":
    print("\n".join(index(sys.argv[1])))

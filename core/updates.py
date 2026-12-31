"""On-demand version lookup. No project data or installation identifiers are sent."""

import json
import re
from urllib.request import Request, urlopen

from config.settings import VERSION


def available_version():
    request = Request(
        "https://api.github.com/repos/Anomerus/DataScope/releases/latest",
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "DataScope-desktop",
        },
    )
    with urlopen(request, timeout=6) as response:
        tag = json.loads(response.read(256 * 1024))["tag_name"]
    if not re.fullmatch(r"v\d+\.\d+\.\d+", tag):
        raise ValueError("Unexpected release format.")

    def parts(value):
        return tuple(map(int, value.split(".")))

    return tag[1:] if parts(tag[1:]) > parts(VERSION) else None

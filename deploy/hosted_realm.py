"""Program: AccessLens | Topic: hosted realm | Approach: remove synthetic users and restrict callbacks."""

import json
import re
import sys
from pathlib import Path

if __name__ == "__main__":
    if len(sys.argv) != 2 or not re.fullmatch(
        r"(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}", sys.argv[1]
    ):
        raise SystemExit("Supply the application DNS name without scheme or path")
    origin = "https://" + sys.argv[1]
    realm = json.loads(Path(__file__).with_name("accesslens-realm.json").read_text())
    del realm["users"]
    realm["sslRequired"] = "all"
    client = realm["clients"][0]
    client["redirectUris"] = [origin + "/"]
    client["webOrigins"] = [origin]
    client["attributes"]["post.logout.redirect.uris"] = origin + "/"
    with Path("hosted-realm.json").open("x", encoding="utf8") as f:
        json.dump(realm, f, indent=2)

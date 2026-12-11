"""Validate the Step-5 environment before opening a benchmark queue.

This is a local check only; it never contacts the configured provider.
"""
import os
import sys
from urllib.parse import urlsplit


def main():
    if any(arg in ("--preview", "--help", "-h") for arg in sys.argv[1:]):
        return 0
    # Use fixed error messages: invalid values may themselves contain secrets.
    key = os.environ.get("STEP5_API_KEY", "")
    if not key or any(c.isspace() for c in key):
        return fail("Set STEP5_API_KEY to a nonempty API key without whitespace.")
    base = os.environ.get("STEP5_BASE_URL", "")
    try:
        url = urlsplit(base)
        valid = (url.scheme == "https" and bool(url.hostname)
                 and not url.username and not url.password
                 and not url.query and not url.fragment
                 and not any(c.isspace() for c in base)
                 and "\\" not in base)
        # Parsing hostname alone does not validate a malformed port.
        url.port
    except ValueError:
        valid = False
    if not valid:
        return fail("Set STEP5_BASE_URL to a plain HTTPS Responses base URL "
                    "without credentials, query or fragment.")
    if os.environ.get("STEP5_MODEL") != "step-5":
        return fail("Set STEP5_MODEL=step-5 for this pinned benchmark arm.")
    return 0


def fail(message):
    print("Step-5 setup: " + message, file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())

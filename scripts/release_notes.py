"""Print the changelog section for a release tag such as ``v0.1.0``.

Fails if the tag is not the package's version, or if the changelog has no dated section
for it. Needs only the standard library.
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).parents[1]


def notes(tag: str) -> str:
    """Return the notes for the tag, or exit with what is wrong."""
    source = (ROOT / "src/smitebrain_api/_version.py").read_text(encoding="utf-8")
    found = re.search(r'^__version__ = "(.+)"$', source, re.MULTILINE)
    version = found[1] if found else None
    if tag != f"v{version}":
        sys.exit(f"Tag {tag} does not match the package version {version}.")
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    section = re.search(
        rf"^## \[{re.escape(tag[1:])}\] - \d{{4}}-\d\d-\d\d\n(.+?)(?=^## |^\[|\Z)",
        changelog,
        re.MULTILINE | re.DOTALL,
    )
    if section is None:
        sys.exit(f"CHANGELOG.md has no dated section for {tag[1:]}.")
    return section[1].strip()


if __name__ == "__main__":
    print(notes(sys.argv[1]))

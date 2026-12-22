"""Use only for an independently reviewed release. Never regenerate checksums at startup."""

import hashlib
import json
from pathlib import Path


def manifest(root):
    files = [
        *root.glob("models/*.pkl"),
        *root.glob("data/*.csv"),
        *root.glob("reports/*.csv"),
        root / "data/knowledge_base.json",
    ]
    return {
        f.relative_to(root).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest()
        for f in sorted(files)
    }


if __name__ == "__main__":
    print(json.dumps(manifest(Path(".")), sort_keys=True, indent=2))

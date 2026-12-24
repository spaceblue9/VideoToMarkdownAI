"""Generate an embedded license bootstrap; only accepts Ed25519 public PEM."""
import argparse
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import load_pem_public_key


def generate(entry: Path, target: Path, public_file: Path | None = None):
    public = public_file.read_bytes() if public_file else b""
    if public_file and (len(public) > 16000 or not isinstance(load_pem_public_key(public), Ed25519PublicKey)):
        raise ValueError("Use Ed25519 public.pem only")
    mode = "customer" if public_file else "development"
    text = entry.read_text(encoding="utf-8")
    marker = "from app.main import main"
    if text.count(marker) != 1:
        raise ValueError("Entry marker missing/ambiguous")
    bootstrap = f"from app.licensing import configure\nconfigure({mode!r}, {public!r})\n\n"
    target.write_text(text.replace(marker, bootstrap + marker), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("entry", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("--public-key", type=Path)
    args = parser.parse_args()
    generate(args.entry, args.target, args.public_key)

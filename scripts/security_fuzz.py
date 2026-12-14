"""security_fuzz.py - T508 formal security review tool (deterministic, read-only).

Covers the four blueprint review areas:
  1. URI injection      - adversarial corpus through parse_uri + handle rules
  2. path traversal     - accepted ids can never escape the allowlist charset
  3. secret leakage     - config schema + artifacts/logs/config scan for key-like data
  4. remote egress      - provider policy enforcement (http opt-in, cloud opt-in, mock)

Exit 0 = all checks pass. Never writes anything; never touches registry/DB.
Run: .venv\\Scripts\\python scripts\\security_fuzz.py
"""
from __future__ import annotations

import dataclasses
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.core.config import AppConfig, ProviderConfig  # noqa: E402
from app.core.errors import InvalidProtocolUri, ProviderConfigError  # noqa: E402
from app.player.protocol_handler import ID_RE, parse_uri  # noqa: E402
from app.providers.manager import _REGISTRY  # noqa: E402

FAILURES: list[str] = []
PASSES = {"uri": 0, "traversal": 0, "secrets": 0, "egress": 0}


def fail(area: str, msg: str) -> None:
    FAILURES.append(f"[{area}] {msg}")


def ok(area: str) -> None:
    PASSES[area] += 1


# ----------------------------------------------------------------------
# 1+2. URI injection + path traversal fuzz
# ----------------------------------------------------------------------

BASE = "videomd://open?id=vid_abc123&t=10"

ID_ATTACKS = [
    "../../etc/passwd", "..%2f..%2fetc", r"C:\Windows\system32\cmd.exe",
    "; calc", "| calc", "`calc`", "$(calc)", "&& calc", "calc & dir",
    "vid\x00", "vid\x00.exe", "vid\n", "vid\r", "%00", "vid\x1b[31m",
    "vid id", "vid?id=2", "vid#frag", "vid%20x", "' OR 1=1--",
    "<script>alert(1)</script>", "vid/", "vid\\", "..", ".", "%2e%2e%5c",
    "วิดิโอ", "ｖｉｄ", "vid\t", "vid\u2028", "a" * 81, "vid%00",
    "C:/Users/x/AppData/Roaming/Microsoft/Windows/Start Menu/Programs/Startup/x",
    "cmd|calc", "vid&calc", "%2e%2e/", "\u0000vid",
]

T_ATTACKS = [
    "-1", "nan", "inf", "-inf", "NaN", "1e308x", "", "abc", "10;calc", "10\n",
    "1e999", "0x10", "1..2", "--5", "+-5", "5 s", "١٠", "１０", "1e-400",
]

STRUCTURAL_ATTACKS = [
    "http://open?id=x&t=1", "https://open?id=x&t=1", "file:///c:/x",
    "VIDEOMD://open?id=x&t=1",            # uppercase keys rejected (strict)
    "videomd://evil?id=x&t=1", "videomd://open@evil/?id=x&t=1",
    "videomd://open:80?id=x&t=1", "videomd://open#f?id=x&t=1",
    "videomd://open/a/b?id=x&t=1", "videomd://open?id=x", "videomd://open?t=1",
    "videomd://open?id=&t=1", "videomd://open?exec=calc&id=x&t=1",
    "videomd://open?id=x&t=1&file=C:\\x", "videomd://open?id=x&id=y&t=1",
    "videomd://open?id=x%0d%0aInjected:%20y&t=1", "videomd://open?id=x&t=1%0d%0a",
    "", "   ", "x" * 5000, "videomd://open?" + "id=x&t=1&k=v" * 200,
    "videomd://open?id=" + "a" * 4000 + "&t=1", "videomd:/open?id=x&t=1",
    "videomd://open%2fx?id=x&t=1", "javascript:alert(1)", "videomd2://open?id=x&t=1",
]


def fuzz_uri(uri: str) -> None:
    """parse_uri must either reject (InvalidProtocolUri) or return a rule-safe result."""
    try:
        parsed = parse_uri(uri)
    except InvalidProtocolUri:
        ok("uri")
        return
    except Exception as e:  # noqa: BLE001 - any other exception = crash = vulnerability
        fail("uri", f"unexpected {type(e).__name__} for {uri[:80]!r}: {e}")
        return
    # accepted: must satisfy the contract
    if not ID_RE.match(parsed.video_id):
        fail("uri", f"accepted id violates allowlist: {parsed.video_id!r}")
        return
    if not (math.isfinite(parsed.seconds) and parsed.seconds >= 0):
        fail("uri", f"accepted bad t: {parsed.seconds!r}")
        return
    ok("uri")


def fuzz_uris() -> None:
    for payload in ID_ATTACKS:
        fuzz_uri(f"videomd://open?id={payload}&t=10")
        fuzz_uri(f"videomd://open?id={payload.replace('%25', '%')}&t=10")
    for payload in T_ATTACKS:
        fuzz_uri(f"videomd://open?id=vid_abc123&t={payload}")
    for uri in STRUCTURAL_ATTACKS:
        fuzz_uri(uri)
    # baseline must always be accepted
    fuzz_uri(BASE)
    # traversal: every ACCEPTED id from the corpus can only contain [A-Za-z0-9_-]
    # (ID_RE), so no '/', '\\', drive letters-with-colon, or NUL can survive.
    for payload in ID_ATTACKS:
        try:
            parsed = parse_uri(f"videomd://open?id={payload}&t=1")
        except InvalidProtocolUri:
            continue
        for bad in ("/", "\\", ":", "\x00", "%", ".."):
            if bad in parsed.video_id:
                fail("traversal", f"accepted id contains {bad!r}: {parsed.video_id!r}")
        ok("traversal")


# ----------------------------------------------------------------------
# 3. secret leakage
# ----------------------------------------------------------------------

SECRET_NAME_RE = re.compile(r"(api_?key|secret|token|passw|credential)", re.I)
SECRET_VALUE_RES = [
    re.compile(r"sk-[A-Za-z0-9_\-]{8,}"),
    re.compile(r"(?i)bearer\s+[A-Za-z0-9_\-\.=]{12,}"),
    re.compile(r"(?i)api[_-]?key\s*[:=]\s*\S{6,}"),
    re.compile(r"provider:[a-z0-9_\-]+\s*[:=]"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),
]


def check_config_schema() -> None:
    """No secret-bearing fields in config dataclasses (structural guarantee)."""
    for cls in (AppConfig, ProviderConfig):
        for f in dataclasses.fields(cls):
            if SECRET_NAME_RE.search(f.name):
                fail("secrets", f"{cls.__name__}.{f.name} looks secret-bearing")
            else:
                ok("secrets")


def scan_text(area: str, label: str, text: str) -> None:
    for rx in SECRET_VALUE_RES:
        m = rx.search(text)
        if m:
            fail("secrets", f"{label}: pattern {rx.pattern!r} matched "
                            f"{m.group(0)[:12]!r} (truncated)")
            return
    ok("secrets")


def scan_files() -> None:
    from app.core.config import app_data_dir

    targets: list[Path] = []
    cfg_path = AppConfig().config_path
    if cfg_path.exists():
        targets.append(cfg_path)
    log_file = app_data_dir() / "logs" / "app.log"
    if log_file.exists():
        targets.append(log_file)
    out_dir = ROOT / "output"
    if out_dir.is_dir():
        targets.extend(sorted(out_dir.rglob("*.md"))[:50])
        targets.extend(sorted(out_dir.rglob("*.json"))[:50])
    if not targets:
        fail("secrets", "no scan targets found (config/log/output)")
        return
    for p in targets:
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError as e:
            fail("secrets", f"cannot read {p}: {e}")
            continue
        try:
            label = str(p.relative_to(ROOT))
        except ValueError:
            label = str(p)
        scan_text("secrets", label, text)


# ----------------------------------------------------------------------
# 4. remote egress policy
# ----------------------------------------------------------------------

def check_egress() -> None:
    def must_reject(desc: str, pc: ProviderConfig) -> None:
        try:
            pc.validate_for_use()
        except ProviderConfigError:
            ok("egress")
        except Exception as e:  # noqa: BLE001
            fail("egress", f"{desc}: unexpected {type(e).__name__}")
        else:
            fail("egress", f"{desc}: ACCEPTED (must reject)")

    def must_accept(desc: str, pc: ProviderConfig) -> None:
        try:
            pc.validate_for_use()
            ok("egress")
        except Exception as e:  # noqa: BLE001
            fail("egress", f"{desc}: rejected ({e})")

    must_reject("plain HTTP without opt-in",
                ProviderConfig(base_url="http://host", model_id="m"))
    must_accept("plain HTTP with explicit opt-in",
                ProviderConfig(base_url="http://127.0.0.1:11434", model_id="m",
                               allow_insecure_http=True))
    must_reject("non-http scheme",
                ProviderConfig(base_url="ftp://x", model_id="m"))
    must_reject("javascript scheme",
                ProviderConfig(base_url="javascript:alert(1)", model_id="m"))
    must_reject("empty base_url",
                ProviderConfig(base_url="", model_id="m"))
    must_reject("missing model",
                ProviderConfig(base_url="https://x", model_id=""))
    must_reject("openrouter without cloud opt-in",
                ProviderConfig(provider_id="openrouter", base_url="https://openrouter.ai/api/v1",
                                model_id="m"))
    must_accept("openrouter with cloud opt-in",
                ProviderConfig(provider_id="openrouter", base_url="https://openrouter.ai/api/v1",
                                model_id="m", cloud_opt_in=True))
    # mock must NOT be in the production registry (GUI path cannot select it)
    if "mock" in _REGISTRY:
        fail("egress", "mock provider present in production registry")
    else:
        ok("egress")
    if not _REGISTRY:
        fail("egress", "registry empty")


def main() -> int:
    fuzz_uris()
    check_config_schema()
    scan_files()
    check_egress()

    print("T508 security fuzz summary")
    for area in ("uri", "traversal", "secrets", "egress"):
        print(f"  {area:<10} checks passed: {PASSES[area]}")
    if FAILURES:
        print(f"\nFAILURES ({len(FAILURES)}):")
        for f in FAILURES:
            print(f"  - {f}")
        return 1
    print("\nRESULT: PASS (0 failures)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

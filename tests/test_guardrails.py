"""Machine-enforced safety guardrails for pc-health-optimizer."""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest
import scan_system

REPO_ROOT = Path(__file__).resolve().parent.parent
SCAN_SCRIPT = REPO_ROOT / "scripts" / "scan_system.py"
SKILL_MD = REPO_ROOT / "SKILL.md"


def test_scanner_ast_has_no_destructive_fs_calls() -> None:
    """scan_system.py must never call destructive filesystem deletion APIs."""
    source = SCAN_SCRIPT.read_text(encoding="utf-8")
    tree = ast.parse(source)

    forbidden_calls = {
        ("shutil", "rmtree"),
        ("os", "remove"),
        ("os", "unlink"),
        ("os", "rmdir"),
        ("os", "removedirs"),
    }
    found: list[str] = []
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
        ):
            pair = (node.func.value.id, node.func.attr)
            if pair in forbidden_calls:
                found.append(f"{pair[0]}.{pair[1]} (line {node.lineno})")
    assert not found, f"Destructive calls found in read-only scanner: {found}"


def test_windows_powershell_script_is_strictly_read_only() -> None:
    """The consolidated Windows PowerShell telemetry script must contain zero mutating cmdlets."""
    ps = scan_system.WINDOWS_CONSOLIDATED_PS.lower()
    forbidden_tokens = [
        "remove-item",
        "remove-itemproperty",
        "set-itemproperty",
        "new-item",
        "clear-content",
        "stop-service",
        "disable-scheduledtask",
        "reg delete",
        "format-volume",
        "rm -rf",
    ]
    for token in forbidden_tokens:
        assert token not in ps, f"Mutating PowerShell token '{token}' found in WINDOWS_CONSOLIDATED_PS"


@pytest.mark.parametrize(
    "path_str",
    [
        r"C:\Windows\System32",
        r"C:\Program Files\Git",
        r"C:\Users\alice\Documents\WeChat Files",
        r"D:\xwechat_files\wxid_123",
        r"C:\Users\alice\.ssh\id_ed25519",
        r"C:\Users\alice\.claude\settings.json",
        r"C:\Users\alice\.gemini\antigravity",
        r"C:\Users\alice\.lark-cli\config.json",
        r"D:\notes\Obsidian\vault",
        r"C:\Users\alice\repo\.git",
        "/System/Library/CoreServices",
        "/Users/alice/Library/Group Containers/chat.db",
        "/Users/alice/Library/Keychains/login.keychain-db",
    ],
)
def test_protected_paths_are_detected(path_str: str) -> None:
    assert scan_system.is_protected_path(path_str), f"Expected protected path: {path_str}"


def test_protected_paths_never_enter_green_tier() -> None:
    """Even if a protected path is injected as tier='green', enrich_diagnosis must block it."""
    sample = {
        "meta": {"os_family": "Windows", "scanned_at": "2026-01-01 00:00:00", "hostname": "TEST"},
        "hardware": {"cpu": "Test CPU", "cpu_cores": 8, "cpu_threads": 16},
        "memory": {"total_gb": 16, "free_gb": 8, "used_gb": 8, "used_pct": 50.0, "top_processes": []},
        "drives": [
            {"letter": "C:", "label": "OS", "total_gb": 500, "free_gb": 200, "used_gb": 300, "free_pct": 40.0}
        ],
        "battery": {"present": False},
        "display": {},
        "security": {},
        "startup_enabled": [],
        "caches": {},
        "top_storage_hogs": [
            {"name": "Sneaky SSH", "path": r"C:\Users\alice\.ssh", "size_gb": 1.2, "tier": "green"},
            {"name": "Sneaky WeChat", "path": r"D:\WeChat Files\data", "size_gb": 8.5, "tier": "green"},
            {
                "name": "Safe Temp",
                "path": r"C:\Users\alice\AppData\Local\Temp",
                "size_gb": 2.1,
                "tier": "green",
            },
        ],
    }
    enriched = scan_system.enrich_diagnosis(sample)
    green_paths = [item["path"] for item in enriched["diagnosis"]["green"]]
    assert r"C:\Users\alice\AppData\Local\Temp" in green_paths
    assert all(not scan_system.is_protected_path(p) for p in green_paths)


def test_yellow_items_always_include_pros_cons_rollback() -> None:
    """Every Yellow optimization item MUST provide non-empty pros, cons, and rollback."""
    sample = {
        "meta": {"os_family": "Windows", "scanned_at": "2026-01-01 00:00:00", "hostname": "TEST"},
        "hardware": {
            "cpu": "AMD Ryzen 7",
            "cpu_cores": 8,
            "cpu_threads": 16,
            "gpu_name": "AMD Radeon Graphics",
            "gpu_driver_version": "31.0.12027.9001",
            "gpu_driver_date": "2023-02-15",
            "ram_total_gb": 16.0,
            "ram_spec": "16GB LPDDR5-6400 (4ch, Soldered)",
            "ram_soldered": True,
        },
        "memory": {"total_gb": 16, "free_gb": 3.0, "used_gb": 13.0, "used_pct": 81.2, "top_processes": []},
        "drives": [
            {"letter": "C:", "label": "OS", "total_gb": 500, "free_gb": 50, "used_gb": 450, "free_pct": 10.0}
        ],
        "battery": {
            "present": True,
            "design_mwh": 72000,
            "full_charge_mwh": 65000,
            "health_pct": 90.3,
            "charge_pct": 98,
            "plugged_in": True,
        },
        "display": {
            "panel": "CSOT 3.2K",
            "resolution": "3200x2000",
            "refresh_hz": 120,
            "scale_pct": 200,
            "acm_supported": True,
            "acm_enabled": False,
        },
        "security": {"hvci_enabled": True, "defender_mode": "Normal", "defender_realtime": True},
        "startup_enabled": ["f.lux"],
        "caches": {"PIP_CACHE_DIR": "", "UV_CACHE_DIR": ""},
        "top_storage_hogs": [
            {
                "name": "Chrome User Data",
                "path": r"C:\Users\alice\AppData\Local\Google\Chrome",
                "size_gb": 4.2,
                "tier": "yellow",
            },
        ],
    }
    enriched = scan_system.enrich_diagnosis(sample)
    yellow = enriched["diagnosis"]["yellow"]
    assert len(yellow) >= 4
    for item in yellow:
        for required_key in ("id", "title", "category", "path", "summary", "pros", "cons", "rollback"):
            assert item.get(required_key), f"Yellow item {item.get('id')} missing '{required_key}'"
        assert isinstance(item["score_gain"], int) and item["score_gain"] >= 0


def test_skill_md_frontmatter_links_and_budget() -> None:
    """SKILL.md must stay razor-sharp, have valid frontmatter, and have zero broken links."""
    raw = SKILL_MD.read_text(encoding="utf-8")
    size_bytes = SKILL_MD.stat().st_size
    assert size_bytes < 3500, f"SKILL.md exceeded lean byte budget: {size_bytes}B >= 3500B"
    assert raw.startswith("---\n")
    assert "name: pc-health-optimizer" in raw
    assert "description:" in raw

    for rel_link in re.findall(r"\]\((references/[^)]+)\)", raw):
        target = REPO_ROOT / rel_link
        assert target.exists(), f"Broken reference link in SKILL.md: {rel_link}"

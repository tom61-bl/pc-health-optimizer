"""Cross-platform parser, scoring, sanitization, and dual report builder tests."""

from __future__ import annotations

import build_report
import pytest
import scan_system


def test_parse_windows_driver_date() -> None:
    assert scan_system.parse_windows_driver_date("/Date(1704067200000)/") == "2024-01-01"
    assert scan_system.parse_windows_driver_date("2025-07-19T00:00:00Z") == "2025-07-19"
    assert scan_system.parse_windows_driver_date(None) == ""


def test_parse_battery_design_capacity() -> None:
    html_snippet = "<tr><td>DESIGN CAPACITY</td><td>72,000 mWh</td></tr>"
    assert scan_system.parse_battery_design_capacity(html_snippet) == 72000
    assert scan_system.parse_battery_design_capacity("<html>no battery</html>") is None


def test_parse_windows_telemetry_handles_single_dict_quirks() -> None:
    """PowerShell ConvertTo-Json collapses 1-element arrays into dicts; parser must handle both."""
    raw = {
        "Manufacturer": "Lenovo",
        "Model": "ThinkPad X1 Carbon",
        "BIOS": "N3AET81W",
        "OSCaption": "Microsoft Windows 11 Pro",
        "OSBuild": "26100",
        "TotalRAM_GB": 16.0,
        "FreeRAM_GB": 4.0,
        "CPUName": "Intel Core Ultra 7 155H",
        "CPUCores": 16,
        "CPUThreads": 22,
        "Virtualization": True,
        "RAMModules": {"Capacity": 17179869184, "Speed": 6400, "SMBIOSMemoryType": 35},
        "GPUs": {
            "Name": "Intel Arc Graphics",
            "DriverVersion": "32.0.101.5768",
            "DriverDate": "/Date(1720051200000)/",
            "CurrentHorizontalResolution": 2880,
            "CurrentVerticalResolution": 1800,
            "CurrentRefreshRate": 120,
        },
        "TopProcesses": {"Name": "Code", "RAM_MB": 1450.5},
        "Volumes": {
            "DriveLetter": "C",
            "FileSystemLabel": "Windows",
            "Free_GB": 42.5,
            "Total_GB": 500.0,
            "HealthStatus": "Healthy",
        },
        "PhysicalDisks": {
            "FriendlyName": "Samsung PM9A1",
            "Size_GB": 512,
            "BusType": "NVMe",
            "HealthStatus": "Healthy",
        },
        "BatteryName": "L23M4P71",
        "BatteryChargePct": 96,
        "BatteryFullCharge_mWh": 52400,
        "BatteryPowerOnline": True,
        "Panel": "LEN4149",
        "DPI": 192,
        "ICC": "sRGB.icm",
        "ACMSupported": True,
        "ACMEnabled": False,
        "HVCIEnabled": True,
        "DefenderMode": "Normal",
        "DefenderRealTime": True,
        "EnabledStartup": "f.lux",
    }
    parsed = scan_system.parse_windows_telemetry(raw, design_mwh=57000)
    assert parsed["hardware"]["ram_soldered"] is True
    assert parsed["hardware"]["gpu_driver_date"] == "2024-07-04"
    assert parsed["memory"]["used_pct"] == 75.0
    assert len(parsed["drives"]) == 1
    assert parsed["drives"][0]["letter"] == "C:"
    assert parsed["drives"][0]["free_pct"] == 8.5
    assert parsed["battery"]["health_pct"] == 91.93
    assert parsed["display"]["scale_pct"] == 200
    assert parsed["startup_enabled"] == ["f.lux"]


def test_parse_macos_vm_stat() -> None:
    vm_out = (
        "Mach Virtual Memory Statistics: (page size of 16384 bytes)\n"
        "Pages free:                               131072.\n"
        "Pages speculative:                         65536.\n"
        "Pages purgeable:                           65536.\n"
    )
    mem = scan_system.parse_macos_vm_stat(vm_out, total_ram_bytes=16 * (1024**3))
    assert mem["total_gb"] == 16.0
    assert mem["free_gb"] == 4.0
    assert mem["used_gb"] == 12.0
    assert mem["used_pct"] == 75.0


def test_parse_linux_meminfo() -> None:
    meminfo = "MemTotal:       16777216 kB\nMemFree:         2097152 kB\nMemAvailable:    8388608 kB\n"
    mem = scan_system.parse_linux_meminfo(meminfo)
    assert mem["total_gb"] == 16.0
    assert mem["free_gb"] == 8.0
    assert mem["used_pct"] == 50.0


def test_subscores_sum_matches_health_score() -> None:
    raw = scan_system.parse_windows_telemetry(None)
    raw["drives"] = [
        {"letter": "C:", "label": "OS", "total_gb": 500, "free_gb": 60, "used_gb": 440, "free_pct": 12.0}
    ]
    raw["memory"]["used_pct"] = 80.0
    raw["security"]["hvci_enabled"] = True
    enriched = scan_system.enrich_diagnosis(raw)
    diag = enriched["diagnosis"]
    sub = diag["subscores"]
    assert sum(v["max"] for v in sub.values()) == 100
    assert sum(v["score"] for v in sub.values()) == diag["health_score"]
    assert 0 <= diag["health_score"] <= 100


def test_sanitize_report_data_redacts_pii() -> None:
    home = str(scan_system.Path.home())
    data = {
        "meta": {"hostname": "SECRET-LAPTOP-99"},
        "top_storage_hogs": [{"path": f"{home}\\AppData\\Local\\Temp"}],
    }
    clean = scan_system.sanitize_report_data(data)
    assert clean["meta"]["hostname"] == "WORKSTATION-01"
    assert "<USER_HOME>" in clean["top_storage_hogs"][0]["path"]
    assert home not in clean["top_storage_hogs"][0]["path"]


@pytest.mark.parametrize("lang", ["en", "zh"])
def test_build_reports_and_xss_protection(lang: str) -> None:
    xss = '</script><script>alert("xss")</script>'
    sample = scan_system.enrich_diagnosis(
        {
            "meta": {"os_family": "Windows", "scanned_at": "2026-01-01 12:00:00", "hostname": xss},
            "hardware": {
                "model": f"ProBook {xss}",
                "os": "Windows 11 Pro",
                "cpu": "Ryzen 7",
                "cpu_cores": 8,
                "cpu_threads": 16,
                "ram_spec": "16GB LPDDR5",
                "gpu_name": "Radeon 780M",
                "gpu_driver_version": "31.0",
                "gpu_driver_date": "2023-01-01",
                "disk_model": "NVMe 1TB",
                "disk_health": "Healthy",
            },
            "memory": {
                "total_gb": 16,
                "free_gb": 4,
                "used_gb": 12,
                "used_pct": 75.0,
                "top_processes": [{"Name": xss, "RAM_MB": 500}],
            },
            "drives": [
                {
                    "letter": "C:",
                    "label": "OS",
                    "total_gb": 500,
                    "free_gb": 55,
                    "used_gb": 445,
                    "free_pct": 11.0,
                }
            ],
            "battery": {
                "present": True,
                "design_mwh": 70000,
                "full_charge_mwh": 62000,
                "health_pct": 88.6,
                "charge_pct": 95,
                "plugged_in": True,
            },
            "display": {
                "panel": "OLED 2.8K",
                "resolution": "2880x1800",
                "refresh_hz": 120,
                "scale_pct": 175,
                "acm_supported": True,
                "acm_enabled": False,
            },
            "security": {"hvci_enabled": True},
            "startup_enabled": ["f.lux"],
            "caches": {"PIP_CACHE_DIR": ""},
            "top_storage_hogs": [{"name": "Temp", "path": r"C:\Temp", "size_gb": 1.5, "tier": "green"}],
        }
    )
    md = build_report.build_markdown(sample, lang=lang)
    html_doc = build_report.build_html(sample, lang=lang)

    assert len(md) > 400
    assert len(html_doc) > 4000
    assert "<!DOCTYPE html>" in html_doc
    # Ensure no raw </script> breakout from embedded JSON or HTML interpolation
    assert '</script><script>alert("xss")</script>' not in html_doc

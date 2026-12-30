from __future__ import annotations

import os
import platform
import plistlib
import socket
import urllib.request
from pathlib import Path
from typing import Any

from app.config import ROOT_DIR

APP_NAME = "OnlyMage"
MAC_LABEL = "com.roryrockinland.onlymage"
WIN_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def _win_launcher_cmd(open_browser: bool = True, port: int = 8000) -> str:
    tray_vbs = ROOT_DIR / "scripts" / "start_tray.vbs"
    vbs = tray_vbs if tray_vbs.exists() else (ROOT_DIR / "scripts" / "start_silent.vbs")
    args = f"--port {int(port)}"
    if open_browser:
        args += " --open-browser"
    return f'wscript.exe //B //NoLogo "{vbs}" {args}'


def _linux_desktop_path() -> Path:
    cfg = Path(os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config"))
    return cfg / "autostart" / "onlymage.desktop"


def _mac_plist_path() -> Path:
    return Path.home() / "Library" / "LaunchAgents" / f"{MAC_LABEL}.plist"


def is_onlymage_running(host: str = "127.0.0.1", port: int = 8000, timeout: float = 0.6) -> bool:
    """Check if an OnlyMage server instance is already responding on host:port."""
    check_host = "127.0.0.1" if host in ("0.0.0.0", "::") else host
    try:
        with socket.create_connection((check_host, int(port)), timeout=timeout):
            pass
    except OSError:
        return False
    try:
        req = urllib.request.Request(f"http://{check_host}:{int(port)}/api/branding")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read(512).decode("utf-8", errors="ignore")
            return "OnlyMage" in body
    except Exception:
        return False


def find_free_port(host: str = "127.0.0.1", start_port: int = 8000, max_tries: int = 50) -> int:
    """Find the first free TCP port starting at start_port."""
    check_host = "127.0.0.1" if host in ("0.0.0.0", "::") else host
    for p in range(int(start_port), int(start_port) + max_tries):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind((check_host, p))
                return p
            except OSError:
                continue
    return int(start_port)


def get_autostart_status() -> dict[str, Any]:
    system = platform.system().lower()
    enabled = False
    target = ""
    mechanism = "unsupported"
    open_browser = False

    if system == "windows":
        mechanism = "HKCU Run (Registry)"
        try:
            import winreg  # type: ignore[import-not-found]

            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, WIN_RUN_KEY, 0, winreg.KEY_READ) as key:
                val, _ = winreg.QueryValueEx(key, APP_NAME)
                if val:
                    enabled = True
                    target = str(val)
                    open_browser = "--open-browser" in target
        except FileNotFoundError:
            enabled = False
        except OSError:
            enabled = False
        return {
            "enabled": enabled,
            "supported": True,
            "platform": "windows",
            "mechanism": mechanism,
            "target": target,
            "open_browser_on_startup": open_browser,
        }

    if system == "linux":
        mechanism = "XDG Autostart (.desktop)"
        desk = _linux_desktop_path()
        if desk.is_file():
            content = desk.read_text(encoding="utf-8", errors="ignore")
            enabled = True
            target = str(desk)
            open_browser = "--open-browser" in content
        return {
            "enabled": enabled,
            "supported": True,
            "platform": "linux",
            "mechanism": mechanism,
            "target": target,
            "open_browser_on_startup": open_browser,
        }

    if system == "darwin":
        mechanism = "macOS LaunchAgent (.plist)"
        plist_p = _mac_plist_path()
        if plist_p.is_file():
            enabled = True
            target = str(plist_p)
            try:
                data = plistlib.loads(plist_p.read_bytes())
                open_browser = "--open-browser" in (data.get("ProgramArguments") or [])
            except Exception:
                open_browser = False
        return {
            "enabled": enabled,
            "supported": True,
            "platform": "darwin",
            "mechanism": mechanism,
            "target": target,
            "open_browser_on_startup": open_browser,
        }

    return {
        "enabled": False,
        "supported": False,
        "platform": system,
        "mechanism": mechanism,
        "target": "",
        "open_browser_on_startup": False,
    }


def enable_autostart(open_browser: bool = True, port: int = 8000) -> dict[str, Any]:
    """Enable per-user auto-startup without requiring Administrator/root privileges."""
    system = platform.system().lower()
    port = max(1024, min(65535, int(port)))

    if system == "windows":
        import winreg  # type: ignore[import-not-found]

        cmd = _win_launcher_cmd(open_browser=open_browser, port=port)
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, WIN_RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, cmd)
        return get_autostart_status()

    if system == "linux":
        desk = _linux_desktop_path()
        desk.parent.mkdir(parents=True, exist_ok=True)
        start_sh = ROOT_DIR / "scripts" / "start.sh"
        mode_flag = "--background --open-browser" if open_browser else "--background"
        entry = (
            "[Desktop Entry]\n"
            "Type=Application\n"
            "Version=1.0\n"
            "Name=OnlyMage Studio\n"
            "Comment=OnlyMage Local AI Background Remover (auto-startup)\n"
            f'Exec="{start_sh}" {port} {mode_flag}\n'
            f"Path={ROOT_DIR}\n"
            "Terminal=false\n"
            "Hidden=false\n"
            "X-GNOME-Autostart-enabled=true\n"
        )
        desk.write_text(entry, encoding="utf-8")
        return get_autostart_status()

    if system == "darwin":
        plist_p = _mac_plist_path()
        plist_p.parent.mkdir(parents=True, exist_ok=True)
        py_bin = ROOT_DIR / ".venv" / "bin" / "python"
        args = [
            str(py_bin if py_bin.is_file() else "python3"),
            "-m",
            "app.cli",
            "serve",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ]
        if open_browser:
            args.append("--open-browser")
        data = {
            "Label": MAC_LABEL,
            "ProgramArguments": args,
            "WorkingDirectory": str(ROOT_DIR / "backend"),
            "RunAtLoad": True,
            "KeepAlive": False,
            "EnvironmentVariables": {
                "OMP_NUM_THREADS": "2",
                "OPENBLAS_NUM_THREADS": "2",
                "MKL_NUM_THREADS": "2",
                "OMP_WAIT_POLICY": "PASSIVE",
            },
        }
        plist_p.write_bytes(plistlib.dumps(data))
        return get_autostart_status()

    raise RuntimeError(f"Auto-startup belum didukung di OS: {system}")


def disable_autostart() -> dict[str, Any]:
    """Remove per-user auto-startup registration cleanly."""
    system = platform.system().lower()

    if system == "windows":
        import winreg  # type: ignore[import-not-found]

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, WIN_RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
                winreg.DeleteValue(key, APP_NAME)
        except FileNotFoundError:
            pass
        except OSError:
            pass
        return get_autostart_status()

    if system == "linux":
        desk = _linux_desktop_path()
        if desk.exists():
            desk.unlink(missing_ok=True)
        return get_autostart_status()

    if system == "darwin":
        plist_p = _mac_plist_path()
        if plist_p.exists():
            plist_p.unlink(missing_ok=True)
        return get_autostart_status()

    return get_autostart_status()

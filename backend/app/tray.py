"""OnlyMage lightweight System Tray controller (pystray + Pillow) with live ON/OFF, Auto-Startup, and Quit."""
from __future__ import annotations

import os
import platform
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from typing import Any

from app.config import OUTPUT_DIR, ensure_dirs
from app.core.autostart import (
    disable_autostart,
    enable_autostart,
    find_free_port,
    get_autostart_status,
    is_onlymage_running,
)
from app.core.win_guard import (
    SERVER_LOG_PATH,
    acquire_single_instance_lock,
    clear_runtime_info,
    configure_rotating_log,
    read_runtime_info,
    release_single_instance_lock,
    set_low_priority,
    trim_working_set,
    write_runtime_info,
)
from app.core.worker import cancel_all_jobs


def _make_tray_icon(state: str = "on"):
    """Draw a crisp 64x64 OnlyMage tray icon reflecting server state (on/off/busy)."""
    from PIL import Image, ImageDraw

    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # Outer dark rounded squircle badge
    d.rounded_rectangle((4, 4, 60, 60), radius=14, fill=(14, 16, 24, 255), outline=(60, 68, 88, 255), width=2)

    if state == "on":
        accent = (0, 230, 90, 255)      # Neon green = Server ON & idle
    elif state == "busy":
        accent = (176, 38, 255, 255)    # Neon purple = Processing
    else:
        accent = (120, 128, 145, 255)   # Muted gray = Server OFF

    # Stylized "OM" ring + magic spark dot
    d.ellipse((14, 14, 50, 50), outline=accent, width=6)
    d.ellipse((43, 10, 57, 24), fill=accent)
    return img


def _open_path_in_os(path: str) -> None:
    system = platform.system().lower()
    try:
        if system == "windows":
            os.startfile(path)  # type: ignore[attr-defined]
        elif system == "darwin":
            subprocess.Popen(["open", path])
        else:
            subprocess.Popen(["xdg-open", path])
    except Exception:
        pass


class OnlyMageTrayController:
    def __init__(self, host: str = "127.0.0.1", base_port: int = 8000, open_browser: bool = True, start_server: bool = True):
        self.host = host
        self.base_port = int(base_port)
        self.port = int(base_port)
        self.open_browser_initial = open_browser
        self.initial_start_server = start_server
        self._server: Any = None
        self._server_thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self._icon: Any = None
        self.logger = configure_rotating_log()

    @property
    def url(self) -> str:
        return f"http://{self.host}:{self.port}"

    def is_server_on(self) -> bool:
        return self._server_thread is not None and self._server_thread.is_alive()

    def _update_icon(self) -> None:
        if self._icon is None:
            return
        try:
            state = "on" if self.is_server_on() else "off"
            self._icon.icon = _make_tray_icon(state)
            self._icon.title = f"OnlyMage — {'ON (' + self.url + ')' if state == 'on' else 'OFF (Idle)'}"
            self._icon.update_menu()
        except Exception:
            pass

    def _wait_ready(self, port: int, timeout: float = 15.0) -> bool:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                with socket.create_connection((self.host, port), timeout=0.4):
                    return True
            except OSError:
                time.sleep(0.15)
        return False

    def start_server(self, open_browser_when_ready: bool = False) -> None:
        with self._lock:
            if self.is_server_on():
                if open_browser_when_ready:
                    webbrowser.open(self.url)
                return
            self.port = find_free_port(self.host, self.base_port)
            import uvicorn

            config = uvicorn.Config(
                "app.main:app",
                host=self.host,
                port=self.port,
                reload=False,
                log_level="warning",
                access_log=False,
                use_colors=False,
            )
            server = uvicorn.Server(config)
            self._server = server

            def _run() -> None:
                try:
                    write_runtime_info(self.port, server_on=True, host=self.host)
                    self.logger.info("OnlyMage server started on %s (idle low-RAM mode)", self.url)
                    server.run()
                except Exception as exc:
                    self.logger.error("Server error: %s", exc)
                finally:
                    write_runtime_info(self.port, server_on=False, host=self.host)
                    trim_working_set()
                    self._update_icon()

            t = threading.Thread(target=_run, name="onlymage-uvicorn", daemon=True)
            self._server_thread = t
            t.start()

        # Trim idle RAM once server finishes binding & optionally open browser.
        def _after_bind() -> None:
            ready = self._wait_ready(self.port, timeout=20.0)
            self._update_icon()
            trim_working_set()
            if ready and open_browser_when_ready:
                webbrowser.open(self.url)

        threading.Thread(target=_after_bind, daemon=True).start()

    def stop_server(self) -> None:
        with self._lock:
            srv = self._server
            t = self._server_thread
            self._server = None
            self._server_thread = None

        cancel_all_jobs()
        if srv is not None:
            srv.should_exit = True
        if t is not None and t.is_alive():
            t.join(timeout=4.0)

        try:
            from app.core.bg_remove import clear_all_caches

            clear_all_caches()
        except Exception:
            pass

        write_runtime_info(self.port, server_on=False, host=self.host)
        trim_working_set()
        self.logger.info("OnlyMage server stopped cleanly (RAM freed).")
        self._update_icon()

    def toggle_server(self, _icon: Any = None, _item: Any = None) -> None:
        if self.is_server_on():
            threading.Thread(target=self.stop_server, daemon=True).start()
        else:
            self.start_server(open_browser_when_ready=False)

    def open_ui(self, _icon: Any = None, _item: Any = None) -> None:
        if not self.is_server_on():
            self.start_server(open_browser_when_ready=True)
        else:
            webbrowser.open(self.url)

    def toggle_autostart(self, _icon: Any = None, _item: Any = None) -> None:
        try:
            st = get_autostart_status()
            if st["enabled"]:
                disable_autostart()
                self.logger.info("Auto-startup disabled via Tray.")
            else:
                # Default requested behavior: start Tray + Server + Browser idle low-RAM on login.
                enable_autostart(open_browser=True, port=self.base_port)
                self.logger.info("Auto-startup enabled via Tray.")
        except Exception as exc:
            self.logger.error("Failed toggling autostart: %s", exc)
        self._update_icon()

    def free_ram(self, _icon: Any = None, _item: Any = None) -> None:
        cancel_all_jobs()
        if self.is_server_on():
            try:
                req = urllib.request.Request(f"{self.url}/api/models/unload", method="POST")
                urllib.request.urlopen(req, timeout=2.0).read()
            except Exception:
                pass
        try:
            from app.core.bg_remove import clear_all_caches

            clear_all_caches()
        except Exception:
            pass
        trim_working_set()
        self.logger.info("Manual RAM trim / model unload triggered from Tray.")

    def open_output(self, _icon: Any = None, _item: Any = None) -> None:
        ensure_dirs()
        _open_path_in_os(str(OUTPUT_DIR))

    def open_log(self, _icon: Any = None, _item: Any = None) -> None:
        ensure_dirs()
        if not SERVER_LOG_PATH.exists():
            SERVER_LOG_PATH.write_text("", encoding="utf-8")
        _open_path_in_os(str(SERVER_LOG_PATH))

    def quit(self, _icon: Any = None, _item: Any = None) -> None:
        self.logger.info("Quit requested from Tray.")
        self.stop_server()
        clear_runtime_info()
        release_single_instance_lock()
        if self._icon is not None:
            try:
                self._icon.stop()
            except Exception:
                pass

    def build_menu(self):
        import pystray

        return pystray.Menu(
            pystray.MenuItem(
                lambda _item: f"● OnlyMage — {'ON (:' + str(self.port) + ')' if self.is_server_on() else 'OFF (Idle)'}",
                None,
                enabled=False,
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Buka OnlyMage (Browser)", self.open_ui, default=True),
            pystray.MenuItem(
                "Server ON / OFF",
                self.toggle_server,
                checked=lambda _item: self.is_server_on(),
            ),
            pystray.MenuItem(
                "Auto-Startup ON / OFF",
                self.toggle_autostart,
                checked=lambda _item: bool(get_autostart_status().get("enabled")),
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Kosongkan RAM Model", self.free_ram),
            pystray.MenuItem("Buka Folder Hasil", self.open_output),
            pystray.MenuItem("Buka File Log", self.open_log),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Quit", self.quit),
        )

    def run(self) -> int:
        set_low_priority(idle_mode=False)
        ensure_dirs()

        if not acquire_single_instance_lock():
            info = read_runtime_info()
            target_url = info.get("url") if info and info.get("url") else f"http://{self.host}:{self.base_port}"
            if self.open_browser_initial and target_url:
                webbrowser.open(target_url)
            self.logger.info("OnlyMage tray already running — focused %s", target_url)
            return 0

        if is_onlymage_running(self.host, self.base_port):
            self.logger.info("Existing server detected on %s:%s", self.host, self.base_port)

        if self.initial_start_server:
            self.start_server(open_browser_when_ready=self.open_browser_initial)
        else:
            write_runtime_info(self.port, server_on=False, host=self.host)

        try:
            import pystray

            icon = pystray.Icon(
                "OnlyMage",
                _make_tray_icon("on" if self.initial_start_server else "off"),
                "OnlyMage Studio",
                menu=self.build_menu(),
            )
            self._icon = icon
            icon.run()
            return 0
        except Exception as exc:
            self.logger.warning("System Tray unavailable (%s); falling back to headless server.", exc)
            # Clean fallback if running on a headless Linux box without GUI tray.
            if not self.is_server_on():
                self.start_server(open_browser_when_ready=self.open_browser_initial)
            try:
                while self.is_server_on():
                    time.sleep(1.0)
            except KeyboardInterrupt:
                self.quit()
            return 0
        finally:
            self.stop_server()
            clear_runtime_info()
            release_single_instance_lock()


def run_tray(host: str = "127.0.0.1", port: int = 8000, open_browser: bool = True, start_server: bool = True) -> int:
    ctrl = OnlyMageTrayController(host=host, base_port=port, open_browser=open_browser, start_server=start_server)
    return ctrl.run()

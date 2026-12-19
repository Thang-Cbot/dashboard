"""
desktop_launcher.py — CBOT InvestX Standalone Desktop App (WebView2 + System Tray)
===================================================================================
- Đóng gói chạy độc lập (Portable .exe) trên mọi máy tính Windows 10/11 không cần cài Python.
- Tích hợp Python CLI Dispatcher ở đầu file để mọi lệnh `subprocess.run([sys.executable, ...])`
  (Streamlit, data_scheduler.py, fetch_prices.py, ai_analyzer.py, ...) hoạt động 100% nguyên bản.
- Tự khởi động Streamlit server ẩn + data_scheduler.py chạy ngầm 24/7.
- Mở giao diện trong cửa sổ Desktop WebView2 độc lập (không thanh địa chỉ trình duyệt).
- Bấm nút X thu nhỏ xuống System Tray (góc phải đồng hồ); chuột phải chọn "Thoát hẳn" để dừng sạch.
"""

import os
import sys
import runpy
import traceback
from pathlib import Path

# ── BẮT BUỘC UTF-8 CHO TOÀN BỘ TIẾN TRÌNH CON (CHỐNG LỖI CP1252 / CHARMAP TRÊN WINDOWS) ──
os.environ.setdefault("PYTHONUTF8", "1")
os.environ.setdefault("PYTHONIOENCODING", "utf-8")


def _ensure_utf8_stdio():
    for stream_name in ("stdout", "stderr"):
        stream = getattr(sys, stream_name, None)
        if stream is None:
            try:
                setattr(sys, stream_name, open(os.devnull, "w", encoding="utf-8", errors="replace"))
            except Exception:
                pass
        elif hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


_ensure_utf8_stdio()


def _get_app_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


APP_DIR = _get_app_dir()

# ═══════════════════════════════════════════════════════════════════════════════
# 1. PYTHON CLI DISPATCHER (Cho phép sys.executable chạy -c, -m, hoặc file .py)
# ═══════════════════════════════════════════════════════════════════════════════
def _maybe_dispatch_subcommand():
    if len(sys.argv) < 2:
        return

    arg1 = sys.argv[1]
    # Đảm bảo đường dẫn tìm module luôn có APP_DIR và APP_DIR/Data
    for p in (str(APP_DIR), str(APP_DIR / "Data")):
        if p not in sys.path:
            sys.path.insert(0, p)

    try:
        # Case 1: python -c "<code>"
        if arg1 == "-c" and len(sys.argv) >= 3:
            code_str = sys.argv[2]
            sys.argv = ["-c"] + sys.argv[3:]
            exec(compile(code_str, "<string>", "exec"), {"__name__": "__main__"})
            sys.exit(0)

        # Case 2: python -m <module> [args...]
        if arg1 == "-m" and len(sys.argv) >= 3:
            mod_name = sys.argv[2]
            sys.argv = [mod_name] + sys.argv[3:]
            # Đặc biệt cho streamlit: chạy trực tiếp CLI của streamlit
            if mod_name == "streamlit":
                from streamlit.web import cli as stcli
                sys.exit(stcli.main())
            runpy.run_module(mod_name, run_name="__main__", alter_sys=True)
            sys.exit(0)

        # Case 3: python <script.py> [args...]
        if arg1.lower().endswith(".py"):
            script_path = Path(arg1)
            if not script_path.is_absolute():
                script_path = (APP_DIR / script_path).resolve()
            if script_path.exists():
                script_dir = str(script_path.parent)
                if script_dir not in sys.path:
                    sys.path.insert(0, script_dir)
                sys.argv = [str(script_path)] + sys.argv[2:]
                runpy.run_path(str(script_path), run_name="__main__")
                sys.exit(0)
    except SystemExit:
        raise
    except Exception:
        # Ghi lỗi ra file log thay vì bật hộp thoại popup PyInstaller gây phiền người dùng
        err_txt = traceback.format_exc()
        try:
            log_p = APP_DIR / "Data" / "output" / "desktop_subproc_error.log"
            log_p.parent.mkdir(parents=True, exist_ok=True)
            with open(log_p, "a", encoding="utf-8", errors="replace") as f:
                f.write(f"\n=== Subcommand Error ({arg1}) ===\n{err_txt}\n")
        except Exception:
            pass
        try:
            sys.stderr.write(err_txt + "\n")
        except Exception:
            pass
        sys.exit(1)


_maybe_dispatch_subcommand()


# ═══════════════════════════════════════════════════════════════════════════════
# 2. KHỞI CHẠY DESKTOP APP (CHỈ CHẠY KHI KHÔNG PHẢI SUBCOMMAND)
# ═══════════════════════════════════════════════════════════════════════════════
import time
import socket
import threading
import subprocess
import webbrowser
import urllib.request

os.chdir(str(APP_DIR))
for _p in (str(APP_DIR), str(APP_DIR / "Data")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

IPC_PORT = 48501
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
LOG_DIR = APP_DIR / "Data" / "output"
LOG_DIR.mkdir(parents=True, exist_ok=True)


LOADING_HTML = """<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="utf-8">
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    background: linear-gradient(135deg, #0b1120 0%, #111c33 100%);
    color: #e2e8f0;
    font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
    height: 100vh;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 18px;
    user-select: none;
  }
  .logo { font-size: 32px; font-weight: 800; letter-spacing: 0.5px; }
  .logo span { color: #f59e0b; }
  .sub { font-size: 14px; color: #94a3b8; }
  .spinner {
    width: 44px; height: 44px;
    border: 4px solid rgba(245, 158, 11, 0.2);
    border-top-color: #f59e0b;
    border-radius: 50%;
    animation: spin 0.85s linear infinite;
  }
  @keyframes spin { to { transform: rotate(360deg); } }
</style>
</head>
<body>
  <div class="logo">CBOT <span>InvestX</span></div>
  <div class="spinner"></div>
  <div class="sub">Đang khởi động hệ thống & đồng bộ dữ liệu nông sản (ZW · ZC)...</div>
</body>
</html>
"""


def _check_single_instance() -> bool:
    """Trả về True nếu đã có 1 bản CBOT InvestX đang chạy (và gửi tín hiệu mở lại cửa sổ)."""
    try:
        with socket.create_connection(("127.0.0.1", IPC_PORT), timeout=0.6) as s:
            s.sendall(b"SHOW")
        return True
    except OSError:
        return False


def _find_free_port(preferred: int = 18501) -> int:
    for port in [preferred] + list(range(18502, 18600)):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    return preferred


def _wait_for_streamlit(port: int, timeout: float = 45.0) -> bool:
    url = f"http://127.0.0.1:{port}/_stcore/health"
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1.5) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(0.4)
    return False


def _kill_proc_tree(proc):
    if proc is None:
        return
    try:
        if proc.poll() is None:
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=CREATE_NO_WINDOW,
            )
    except Exception:
        try:
            proc.terminate()
        except Exception:
            pass


def main():
    if _check_single_instance():
        return

    import webview
    import pystray
    from PIL import Image

    port = _find_free_port(18501)
    url = f"http://127.0.0.1:{port}"

    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["STREAMLIT_BROWSER_GATHER_USAGE_STATS"] = "false"
    env["STREAMLIT_GLOBAL_DEVELOPMENT_MODE"] = "false"

    state = {"quitting": False, "window": None, "tray": None, "st_proc": None, "st_log": None}

    # 1. Hàm khởi chạy Streamlit Server nội bộ (độc lập 100%, không cần Streamlit ngoài)
    def start_streamlit():
        try:
            if state["st_log"]:
                state["st_log"].close()
        except Exception:
            pass
        st_log = open(LOG_DIR / "desktop_streamlit.log", "a", encoding="utf-8", errors="ignore")
        st_cmd = [
            sys.executable, "-m", "streamlit", "run", str(APP_DIR / "app.py"),
            "--server.port", str(port),
            "--server.address", "127.0.0.1",
            "--server.headless", "true",
            "--browser.gatherUsageStats", "false",
            "--global.developmentMode", "false",
        ]
        proc = subprocess.Popen(
            st_cmd,
            cwd=str(APP_DIR),
            env=env,
            stdout=st_log,
            stderr=subprocess.STDOUT,
            creationflags=CREATE_NO_WINDOW,
        )
        state["st_proc"] = proc
        state["st_log"] = st_log
        return proc

    start_streamlit()

    # 2. Khởi chạy Data Scheduler chạy ngầm 24/7 (ẩn CMD)
    sched_proc = None
    sched_script = APP_DIR / "Data" / "data_scheduler.py"
    sched_log = None
    if sched_script.exists():
        sched_log = open(LOG_DIR / "desktop_scheduler.log", "w", encoding="utf-8", errors="ignore")
        sched_proc = subprocess.Popen(
            [sys.executable, str(sched_script)],
            cwd=str(APP_DIR),
            env=env,
            stdout=sched_log,
            stderr=subprocess.STDOUT,
            creationflags=CREATE_NO_WINDOW,
        )

    # Watchdog tự phục hồi nếu máy chủ Streamlit nội bộ bị dừng đột ngột
    def watchdog_loop():
        while not state["quitting"]:
            time.sleep(5.0)
            if state["quitting"]:
                break
            proc = state.get("st_proc")
            if proc is None or proc.poll() is not None:
                start_streamlit()
                if _wait_for_streamlit(port, timeout=30.0):
                    w = state.get("window")
                    if w is not None:
                        try:
                            w.load_url(url)
                        except Exception:
                            pass

    threading.Thread(target=watchdog_loop, daemon=True).start()

    def show_window(*_args):
        proc = state.get("st_proc")
        if proc is None or proc.poll() is not None:
            start_streamlit()
            _wait_for_streamlit(port, timeout=25.0)
        w = state["window"]
        if w is not None:
            try:
                w.show()
                w.restore()
                if proc is None or proc.poll() is not None:
                    w.load_url(url)
            except Exception:
                pass

    def open_in_browser(*_args):
        webbrowser.open(url)

    def quit_app(*_args):
        if state["quitting"]:
            return
        state["quitting"] = True
        try:
            if state["tray"] is not None:
                state["tray"].stop()
        except Exception:
            pass
        _kill_proc_tree(state.get("st_proc"))
        _kill_proc_tree(sched_proc)
        for f in (state.get("st_log"), sched_log):
            try:
                if f:
                    f.close()
            except Exception:
                pass
        try:
            if state["window"] is not None:
                state["window"].destroy()
        except Exception:
            pass
        os._exit(0)

    # 3. Lắng nghe IPC single-instance để mở lại cửa sổ khi bấm icon lần 2
    def ipc_listener():
        try:
            srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            srv.bind(("127.0.0.1", IPC_PORT))
            srv.listen(5)
            while not state["quitting"]:
                try:
                    conn, _ = srv.accept()
                    data = conn.recv(64)
                    conn.close()
                    if b"SHOW" in data:
                        show_window()
                except Exception:
                    pass
        except Exception:
            pass

    threading.Thread(target=ipc_listener, daemon=True).start()

    # 4. System Tray Icon (Chạy ngầm 24/7 khi đóng cửa sổ)
    def start_tray():
        icon_path = APP_DIR / "favicon.png"
        if icon_path.exists():
            img = Image.open(icon_path).convert("RGBA")
        else:
            img = Image.new("RGBA", (64, 64), (245, 158, 11, 255))

        menu = pystray.Menu(
            pystray.MenuItem("Mở CBOT InvestX", show_window, default=True),
            pystray.MenuItem("Mở trên trình duyệt Web", open_in_browser),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Thoát hẳn ứng dụng (Dừng cập nhật)", quit_app),
        )
        tray = pystray.Icon("CBOT_InvestX", img, "CBOT InvestX (Đang chạy ngầm 24/7)", menu)
        state["tray"] = tray
        tray.run()

    threading.Thread(target=start_tray, daemon=True).start()

    # 5. Tạo cửa sổ Desktop WebView2
    window = webview.create_window(
        title="CBOT InvestX — Nông Sản Tái Sinh (ZW · ZC)",
        html=LOADING_HTML,
        width=1420,
        height=880,
        min_size=(1024, 680),
        resizable=True,
    )
    state["window"] = window

    def on_closing():
        if state["quitting"]:
            return True
        # Bấm nút X -> Ẩn xuống System Tray thay vì tắt hẳn
        try:
            window.hide()
        except Exception:
            pass
        return False

    window.events.closing += on_closing

    def load_when_ready():
        if _wait_for_streamlit(port, timeout=45.0):
            try:
                window.load_url(url)
            except Exception:
                pass
        else:
            try:
                window.load_html(
                    "<body style='background:#0b1120;color:#f87171;font-family:Segoe UI;padding:40px;'>"
                    "<h2>Không thể khởi động máy chủ CBOT InvestX</h2>"
                    "<p>Vui lòng kiểm tra file log tại <code>Data/output/desktop_streamlit.log</code>.</p>"
                    "</body>"
                )
            except Exception:
                pass

    webview.start(load_when_ready, gui="edgechromium")


if __name__ == "__main__":
    main()

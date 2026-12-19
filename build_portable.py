"""
build_portable.py — Đóng gói CBOT InvestX thành ứng dụng Windows Portable (.exe)
================================================================================
Chạy: python build_portable.py
Đầu ra: D:\\0_Thang_Drive\\Antigravity\\Cbot\\dist_portable\\CBOT_InvestX\\CBOT_InvestX.exe

Thư mục dist_portable\\CBOT_InvestX có thể copy sang bất kỳ máy tính Windows 10/11 nào
(không cần cài Python) và bấm đúp CBOT_InvestX.exe để chạy ngay!
"""

import os
import sys
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DIST_ROOT = ROOT / "dist_portable"
BUILD_ROOT = ROOT / "build_portable"
APP_NAME = "CBOT_InvestX"
OUT_DIR = DIST_ROOT / APP_NAME


def copy_tree_clean(src: Path, dst: Path):
    if not src.exists():
        return
    shutil.copytree(
        src,
        dst,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo", ".git", "*.log"),
    )


def main():
    print("=" * 65)
    print("  DONG GOI CBOT INVESTX PORTABLE WINDOWS (.EXE)")
    print("=" * 65)

    # 1. Đảm bảo app_icon.ico tồn tại
    ico_path = ROOT / "app_icon.ico"
    png_path = ROOT / "favicon.png"
    if not ico_path.exists() and png_path.exists():
        from PIL import Image
        img = Image.open(png_path).convert("RGBA")
        img.save(ico_path, format="ICO", sizes=[(16,16), (32,32), (48,48), (64,64), (128,128), (256,256)])

    # 2. Chạy PyInstaller (--onedir --noconsole)
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--onedir",
        "--noconsole",
        "--clean",
        "--noconfirm",
        "--name", APP_NAME,
        "--distpath", str(DIST_ROOT),
        "--workpath", str(BUILD_ROOT),
        "--specpath", str(BUILD_ROOT),
    ]
    if ico_path.exists():
        cmd += ["--icon", str(ico_path)]

    # Thu gom đầy đủ tài nguyên static + metadata của các thư viện trọng yếu
    collect_all_pkgs = [
        "streamlit",
        "streamlit_autorefresh",
        "plotly",
        "yfinance",
        "curl_cffi",
        "tvDatafeed",
        "pandas_market_calendars",
        "webview",
        "pythonnet",
        "clr_loader",
        "pystray",
        "certifi",
    ]
    for pkg in collect_all_pkgs:
        try:
            __import__(pkg)
            cmd += ["--collect-all", pkg]
        except Exception:
            print(f"  [Skip collect-all] {pkg} khong co trong moi truong")

    hidden_imports = [
        "PIL", "PIL.Image", "PIL.ImageDraw",
        "pytz", "openpyxl", "pdfplumber", "PyPDF2",
        "bs4", "lxml", "requests", "urllib3",
        "pandas", "numpy", "docx", "websocket",
        "altair", "pyarrow", "tornado", "click",
        "packaging", "toml", "tenacity", "cachetools",
        "streamlit.web.cli", "streamlit.runtime.scriptrunner.magic_funcs",
    ]
    for mod in hidden_imports:
        cmd += ["--hidden-import", mod]

    cmd.append(str(ROOT / "desktop_launcher.py"))

    print("\n[1/3] Dang bien dich CBOT_InvestX.exe bang PyInstaller (mat khoang 1-3 phut)...")
    res = subprocess.run(cmd, cwd=str(ROOT))
    if res.returncode != 0:
        print(f"\n[LOI] PyInstaller that bai voi ma loi {res.returncode}")
        sys.exit(res.returncode)

    # 3. Cài đặt trực tiếp CBOT_InvestX.exe và _internal/ vào thư mục gốc Cbot/
    #    (Dùng chung 100% nguồn code & Data duy nhất — tự đồng bộ qua Google Drive sang mọi máy)
    print("\n[2/3] Dang cap nhat CBOT_InvestX.exe va _internal/ vao thu muc goc...")
    stage_exe = OUT_DIR / f"{APP_NAME}.exe"
    stage_internal = OUT_DIR / "_internal"
    if stage_exe.exists():
        shutil.copy2(stage_exe, ROOT / f"{APP_NAME}.exe")
    if stage_internal.exists():
        dst_int = ROOT / "_internal"
        if dst_int.exists():
            shutil.rmtree(dst_int, ignore_errors=True)
        shutil.move(str(stage_internal), str(dst_int))

    # Dọn dẹp thư mục build tạm để Google Drive không đồng bộ bản trùng lặp
    shutil.rmtree(BUILD_ROOT, ignore_errors=True)
    shutil.rmtree(DIST_ROOT, ignore_errors=True)

    print("\n[3/3] HOAN TAT CAP NHAT CBOT_InvestX.exe TAI THU MUC GOC!")
    exe_path = ROOT / f"{APP_NAME}.exe"
    print(f"  -> File khoi chay   : {exe_path}")
    print(f"  -> Dung chung 100%  : app.py, pages/, components/, Data/ tai {ROOT}")


if __name__ == "__main__":
    main()

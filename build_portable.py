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

    # 3. Copy toàn bộ mã nguồn Streamlit + Data vào thư mục Portable
    print("\n[2/3] Dang dong bo ma nguon ung dung (app.py, pages, components, Data)...")
    root_files = [
        "app.py",
        "backtest_engine.py",
        "build_sections.py",
        "export_to_word.py",
        "ict_engine.py",
        "technical_analysis.py",
        "tv_webhook_client.py",
        "seasonal_curve.py",
        "seasonal_calendar.py",
        "run_pro_plus.py",
        "gen_dashboard.py",
        "entry_alarm.py",
        "macro_tracker.py",
        "usda_crawler.py",
        "update_active_data.py",
        "crop_compare.py",
        "favicon.png",
        "app_icon.ico",
    ]
    for fname in root_files:
        src = ROOT / fname
        if src.exists():
            shutil.copy2(src, OUT_DIR / fname)

    for folder in [".streamlit", "pages", "components", "Data"]:
        src_dir = ROOT / folder
        if src_dir.exists():
            copy_tree_clean(src_dir, OUT_DIR / folder)

    # 4. Tạo file hướng dẫn sử dụng nhanh
    readme_txt = (
        "CBOT INVESTX — UNG DUNG PHAN TICH NONG SAN DOC LAP (PORTABLE)\n"
        "==============================================================\n\n"
        "1. CACH SU DUNG:\n"
        "   - Copy nguyen thu muc 'CBOT_InvestX' nay sang bat ky may tinh Windows 10/11 nao.\n"
        "   - Khong can cai Python, khong can mo trinh duyet hay cua so lenh.\n"
        "   - Bam dup vao file 'CBOT_InvestX.exe' de mo ung dung.\n\n"
        "2. CHAY NGAM 24/7 (SYSTEM TRAY):\n"
        "   - Khi bam nut [X] dong cua so, app se tu thu nho xuong khay he thong\n"
        "     (goc phai dong ho Windows) va tiep tuc chay ngam cap nhat gia H1/Macro/COT.\n"
        "   - De mo lai: Bam dup icon CBOT o goc phai dong ho (hoac bam lai CBOT_InvestX.exe).\n"
        "   - De thoat han: Chuot phai icon o khay he thong -> chon 'Thoat han ung dung'.\n\n"
        "3. TAO SHORTCUT NGOAI DESKTOP:\n"
        "   - Chuot phai vao 'CBOT_InvestX.exe' -> Send to -> Desktop (create shortcut).\n"
    )
    (OUT_DIR / "Huong_Dan_Su_Dung.txt").write_text(readme_txt, encoding="utf-8")

    print("\n[3/3] HOAN TAT DONG GOI PORTABLE!")
    exe_path = OUT_DIR / f"{APP_NAME}.exe"
    total_mb = sum(f.stat().st_size for f in OUT_DIR.rglob("*") if f.is_file()) / (1024 * 1024)
    print(f"  -> Thu muc Portable : {OUT_DIR}")
    print(f"  -> File khoi chay   : {exe_path}")
    print(f"  -> Tong dung luong  : {total_mb:.1f} MB")


if __name__ == "__main__":
    main()

"""
data_config.py — Cấu hình Trung tâm (Central Config)
======================================================
File này định nghĩa TẤT CẢ đường dẫn dữ liệu cho toàn bộ hệ thống Cbot.
Mọi lệnh khác chỉ cần import từ đây để đảm bảo đồng bộ 100%.

Cách dùng:
    import sys, os
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'Data'))
    from data_config import OUTPUT_DIR, FUNDAMENTAL_DATA, get_csv_path
    # hoặc từ trong thư mục Data/:
    from data_config import OUTPUT_DIR, FUNDAMENTAL_DATA, get_csv_path
"""

import os
from pathlib import Path

# ─────────────────────────────────────────────
# THƯ MỤC GỐC
# ─────────────────────────────────────────────
# Thư mục chứa file data_config.py này (= Cbot/Data/)
DATA_DIR = Path(__file__).parent.resolve()

# Thư mục gốc Cbot/ (= cha của Data/)
CBOT_ROOT = DATA_DIR.parent

# Thư mục output — nguồn dữ liệu chuẩn DUY NHẤT
OUTPUT_DIR = DATA_DIR / "output"

# ─────────────────────────────────────────────
# JSON DATA FILES
# ─────────────────────────────────────────────
FUNDAMENTAL_DATA   = OUTPUT_DIR / "fundamental_data.json"
MACRO_DATA         = OUTPUT_DIR / "macro_data.json"
COT_DATA           = OUTPUT_DIR / "cot_data.json"
DAILY_HISTORY      = OUTPUT_DIR / "daily_market_history.json"
LAST_SIGNALS       = OUTPUT_DIR / "last_signals.json"
DATA_STATUS        = OUTPUT_DIR / "data_status.json"

# ─────────────────────────────────────────────
# CSV PRICE FILES
# ─────────────────────────────────────────────
# Các suffix hợp lệ: "active", "swing", "dca"
def get_csv_path(commodity_code: str, suffix: str) -> Path:
    """Trả về đường dẫn tuyệt đối đến file CSV H1 của hợp đồng."""
    return OUTPUT_DIR / f"{commodity_code}_{suffix}_H1.csv"

def get_csv_str(commodity_code: str, suffix: str) -> str:
    return str(get_csv_path(commodity_code, suffix))

def get_d1_csv_path(commodity_code: str, suffix: str) -> Path:
    """Trả về đường dẫn tuyệt đối đến file CSV D1 của hợp đồng."""
    return OUTPUT_DIR / f"{commodity_code}_{suffix}_D1.csv"

def get_d1_csv_str(commodity_code: str, suffix: str) -> str:
    return str(get_d1_csv_path(commodity_code, suffix))

# ─────────────────────────────────────────────
# USDA CRAWLER PATH
# ─────────────────────────────────────────────
# Đường dẫn đến usda_crawler.py trong thư mục gốc Cbot/
USDA_CRAWLER_PATH  = CBOT_ROOT / "usda_crawler.py"

# ─────────────────────────────────────────────
# TECHNICAL ANALYSIS PATH
# ─────────────────────────────────────────────
TECHNICAL_ANALYSIS_PATH = CBOT_ROOT / "technical_analysis.py"

# ─────────────────────────────────────────────
# DANH SÁCH CÁC MÃ HÀNG HÓA CHÍNH
# ─────────────────────────────────────────────
COMMODITY_CODES = {
    "ZC": "CORN",
    "ZW": "WHEAT"
}

# ─────────────────────────────────────────────
# MÃ CFTC (dùng cho COT fetch)
# ─────────────────────────────────────────────
CFTC_CODES = {
    "002602": "ZC",  # Corn
    "001602": "ZW"   # Wheat
}

# ─────────────────────────────────────────────
# TICKER SYMBOLS (yfinance)
# ─────────────────────────────────────────────
MACRO_TICKERS = {
    "brent": "BZ=F",
    "dxy":   "DX-Y.NYB",
    "zw_ref": "ZW=F",   # Tham chiếu liên thị trường lúa mì
    "zc_ref": "ZC=F",   # Tham chiếu liên thị trường ngô
}

# Cấu hình tháng giao dịch cho từng hàng hóa
CONTRACT_MONTHS = {
    "ZC": [("H", 3), ("K", 5), ("N", 7), ("U", 9), ("Z", 12)],
    "ZW": [("H", 3), ("K", 5), ("N", 7), ("U", 9), ("Z", 12)],
}

# Hợp đồng DCA (vụ mới) cho từng mã
DCA_CONTRACT = {
    "ZC": ("Z", 12),
    "ZW": ("Z", 12),
}

# Tiền tố mã CQG tương ứng cho từng hàng hóa
CQG_PREFIX = {
    "ZW": "ZWA",
    "ZC": "ZCE",
    "ZS": "ZSE",
}

MONTH_CODE_BY_NUM = {
    1: "F", 2: "G", 3: "H", 4: "J", 5: "K", 6: "M",
    7: "N", 8: "Q", 9: "U", 10: "V", 11: "X", 12: "Z",
}

def _calc_days_to_fnd(year: int, month: int, current_date=None) -> int:
    """Tính số ngày từ current_date đến FND (ngày cuối cùng của tháng liền trước tháng đáo hạn)."""
    import calendar
    from datetime import date, datetime
    if current_date is None:
        ref_date = date.today()
    elif isinstance(current_date, datetime):
        ref_date = current_date.date()
    else:
        ref_date = current_date
    fnd_year = year - 1 if month == 1 else year
    fnd_month = 12 if month == 1 else month - 1
    last_day = calendar.monthrange(fnd_year, fnd_month)[1]
    return (date(fnd_year, fnd_month, last_day) - ref_date).days


def _build_contract_dict(commodity_code: str, ticker: str, year: int, month: int) -> dict:
    """Tạo dict thông tin chuẩn hóa cho 1 hợp đồng (Yahoo ticker, CBOT short, CQG code, nhãn VN)."""
    code = str(commodity_code).upper().strip()
    short = str(ticker).split(".")[0].upper().strip()
    m_code = MONTH_CODE_BY_NUM.get(int(month), short[len(code):len(code)+1] or "H")
    yy = str(year)[-2:]
    cqg_pref = CQG_PREFIX.get(code, code)
    return {
        "ticker": ticker if "." in str(ticker) else f"{short}.CBT",
        "short": short,
        "cqg": f"{cqg_pref}{m_code}{yy}",
        "year": int(year),
        "month": int(month),
        "month_code": m_code,
        "label_vn": f"HĐ Tháng {int(month):02d}/{int(year)}",
        "full_label": f"{short} (HĐ Tháng {int(month):02d}/{int(year)})",
    }


def get_contract_info(commodity_code: str, role: str = "active", current_date=None) -> dict:
    """
    Trả về thông tin hợp đồng hiện hành (active / swing / dca) hoàn toàn TỰ ĐỘNG:
      1. Ưu tiên đọc từ Data/output/contracts_meta.json (nếu còn hiệu lực, chưa qua FND đối với active).
      2. Nếu chưa có hoặc đã quá hạn FND -> tự động tính hợp đồng kỳ kế tiếp từ CONTRACT_MONTHS.
    """
    import json
    from datetime import date, datetime

    code = str(commodity_code).upper().strip()
    role = str(role).lower().strip()
    ref_date = current_date.date() if isinstance(current_date, datetime) else (current_date or date.today())

    # 1. Đọc từ contracts_meta.json
    meta_path = OUTPUT_DIR / "contracts_meta.json"
    if meta_path.exists():
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            c_meta = meta.get(code, {}).get(role)
            if isinstance(c_meta, dict) and c_meta.get("ticker") and c_meta.get("year") and c_meta.get("month"):
                yr, mo = int(c_meta["year"]), int(c_meta["month"])
                # Với hợp đồng active, đảm bảo chưa vượt qua ngày FND (tự động loại HĐ đã đáo hạn/giao hàng)
                if role != "active" or _calc_days_to_fnd(yr, mo, ref_date) > 0:
                    return _build_contract_dict(code, c_meta["ticker"], yr, mo)
        except Exception:
            pass

    # 2. Fallback tự tính theo lịch CBOT (tự động bỏ qua mọi HĐ đã qua FND)
    months_cfg = CONTRACT_MONTHS.get(code, [("H", 3), ("K", 5), ("N", 7), ("U", 9), ("Z", 12)])
    valid = []
    for yr in (ref_date.year, ref_date.year + 1, ref_date.year + 2):
        for m_code, m_num in months_cfg:
            if _calc_days_to_fnd(yr, m_num, ref_date) > 0:
                valid.append((f"{code}{m_code}{str(yr)[2:]}.CBT", yr, m_num))

    if role == "dca" and code in DCA_CONTRACT:
        m_code, dca_m = DCA_CONTRACT[code]
        dca_yr = ref_date.year + 1 if ref_date.month >= dca_m else ref_date.year
        return _build_contract_dict(code, f"{code}{m_code}{str(dca_yr)[2:]}.CBT", dca_yr, dca_m)

    if not valid:
        return _build_contract_dict(code, f"{code}H{str(ref_date.year + 1)[2:]}.CBT", ref_date.year + 1, 3)

    pick = valid[1] if (role == "swing" and len(valid) > 1) else valid[0]
    return _build_contract_dict(code, pick[0], pick[1], pick[2])


def get_cqg_symbol(commodity_code: str, role: str = "active") -> str:
    """Trả về mã CQG động (VD: ZWAH27, ZCEH27)."""
    return get_contract_info(commodity_code, role)["cqg"]


def get_short_symbol(commodity_code: str, role: str = "active") -> str:
    """Trả về mã ngắn CBOT động (VD: ZWH27, ZCH27)."""
    return get_contract_info(commodity_code, role)["short"]

# ─────────────────────────────────────────────
# KIỂM TRA / KHỞI TẠO
# ─────────────────────────────────────────────
def ensure_output_dir():
    """Đảm bảo thư mục output tồn tại."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

def get_all_status() -> dict:
    """Đọc trạng thái cập nhật mới nhất của từng module."""
    import json
    if DATA_STATUS.exists():
        try:
            with open(DATA_STATUS, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}

def update_status(module: str, status: str, detail: str = ""):
    """Cập nhật trạng thái cho một module vào data_status.json."""
    import json
    from datetime import datetime
    data = get_all_status()
    data[module] = {
        "status": status,
        "detail": detail,
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    ensure_output_dir()
    with open(DATA_STATUS, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    print("=== DATA CONFIG — Cbot Data Project ===")
    print(f"DATA_DIR       : {DATA_DIR}")
    print(f"OUTPUT_DIR     : {OUTPUT_DIR}")
    print(f"FUNDAMENTAL    : {FUNDAMENTAL_DATA}")
    print(f"MACRO_DATA     : {MACRO_DATA}")
    print(f"COT_DATA       : {COT_DATA}")
    print(f"ZC active CSV  : {get_csv_path('ZC', 'active')}")
    print(f"ZW swing  CSV  : {get_csv_path('ZW', 'swing')}")
    ensure_output_dir()
    print("Output dir OK.")

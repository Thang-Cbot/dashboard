"""
tv_webhook_client.py — Module Kết Nối Nến M5 Realtime Từ TradingView (Qua Google Apps Script Webhook)
=====================================================================================================
Cơ chế hoạt động:
  1. TradingView (khung M5) bắn Webhook POST mỗi 5 phút lên Google Apps Script (GAS).
  2. GAS lưu trữ nến M5 mới nhất + lịch sử nến M5 trong giờ + tổng hợp thành nến H1 đang chạy.
  3. Module này gọi HTTP GET tới link GAS để lấy dữ liệu M5 Realtime (0 độ trễ), tự động quy đổi
     múi giờ UTC -> Giờ Việt Nam (UTC+7) và ghép trực tiếp vào dữ liệu phân tích của hệ thống
     (cả trên Localhost và trên thang-cbot.streamlit.app).
"""

import os
import json
import datetime
from pathlib import Path
import requests

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "Data"
OUTPUT_DIR = DATA_DIR / "output"
CONFIG_FILE = DATA_DIR / "webhook_config.json"
CACHE_M5_FILE = OUTPUT_DIR / "tv_realtime_m5.json"

VN_OFFSET = datetime.timedelta(hours=7)


def parse_to_vn_datetime(raw_time) -> datetime.datetime:
    """
    Chuyển đổi thời gian từ TradingView (ISO UTC '...Z', epoch ms, hoặc chuỗi giờ)
    sang giờ Việt Nam (UTC+7).
    """
    if not raw_time:
        return datetime.datetime.utcnow() + VN_OFFSET

    s = str(raw_time).strip()
    try:
        # Trường hợp epoch milliseconds (từ Pine Script time_close)
        if s.isdigit():
            ts = int(s)
            if ts > 1e11:
                ts = ts / 1000.0
            dt_utc = datetime.datetime.utcfromtimestamp(ts)
            return dt_utc + VN_OFFSET

        # Trường hợp ISO 8601 UTC (VD: 2026-11-05T06:34:43Z)
        if s.endswith("Z"):
            clean_s = s[:-1].split(".")[0].replace("T", " ")
            dt_utc = datetime.datetime.strptime(clean_s, "%Y-%m-%d %H:%M:%S")
            return dt_utc + VN_OFFSET

        # Trường hợp có +00:00
        if "+00:00" in s:
            clean_s = s.replace("+00:00", "").split(".")[0].replace("T", " ")
            dt_utc = datetime.datetime.strptime(clean_s, "%Y-%m-%d %H:%M:%S")
            return dt_utc + VN_OFFSET

        # Trường hợp đã là chuỗi giờ thông thường
        clean_s = s.split(".")[0].replace("T", " ")
        if len(clean_s) == 16:
            return datetime.datetime.strptime(clean_s, "%Y-%m-%d %H:%M")
        return datetime.datetime.strptime(clean_s[:19], "%Y-%m-%d %H:%M:%S")
    except Exception:
        return datetime.datetime.utcnow() + VN_OFFSET


def get_webhook_url() -> str:
    """Lấy URL Google Apps Script Webhook từ file cấu hình hoặc biến môi trường."""
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                cfg = json.load(f)
                url = cfg.get("webhook_url", "").strip()
                if url:
                    return url
        except Exception:
            pass
    return os.environ.get("TV_WEBHOOK_URL", "").strip()


def save_webhook_url(url: str) -> bool:
    """Lưu URL Google Apps Script Webhook vào Data/webhook_config.json."""
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        cfg = {
            "webhook_url": url.strip(),
            "updated_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        print(f"[TV_WEBHOOK] Lỗi lưu cấu hình URL: {e}")
        return False


def fetch_realtime_m5(timeout: int = 5) -> dict:
    """
    Gọi GET tới Google Apps Script Webhook để lấy dữ liệu nến M5 mới nhất.
    Tự động bổ sung trường time_vn (Giờ Việt Nam UTC+7) cho từng mã.
    """
    url = get_webhook_url()
    if not url:
        return load_cached_m5()

    try:
        resp = requests.get(url, timeout=timeout)
        if resp.status_code == 200:
            data = resp.json()
            if isinstance(data, dict) and data.get("status") == "ok":
                # Chuẩn hóa giờ Việt Nam cho tất cả các mã
                for sym, s_obj in data.get("symbols", {}).items():
                    m5 = s_obj.get("latest_m5")
                    if m5 and m5.get("time"):
                        vn_dt = parse_to_vn_datetime(m5["time"])
                        m5["time_vn"] = vn_dt.strftime("%Y-%m-%d %H:%M:%S")
                        m5["h1_bar_vn"] = vn_dt.strftime("%Y-%m-%d %H:00")
                OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
                with open(CACHE_M5_FILE, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
                return data
    except Exception as e:
        print(f"[TV_WEBHOOK] Không thể kết nối GAS ({e}), dùng cache gần nhất.")

    return load_cached_m5()


def load_cached_m5() -> dict:
    """Đọc dữ liệu M5 từ file cache cục bộ."""
    if CACHE_M5_FILE.exists():
        try:
            with open(CACHE_M5_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"status": "empty", "symbols": {}}


def normalize_commodity_key(raw_symbol: str) -> str:
    """Chuyển đổi mã ticker từ TradingView (VD: ZWAZ2026, ZW1!, ZC1!, ZCEZ26) về mã gốc ZW, ZC, ZS."""
    s = str(raw_symbol).upper().strip()
    if s.startswith("ZW") or "WHEAT" in s:
        return "ZW"
    if s.startswith("ZC") or "CORN" in s:
        return "ZC"
    if s.startswith("ZS") or "SOY" in s:
        return "ZS"
    return s


def merge_realtime_m5_into_candles(candles: list, commodity: str) -> list:
    """
    Ghép nến M5 Realtime (từ TradingView Webhook) vào danh sách nến H1:
      - Quy đổi thời gian nến M5 từ UTC sang giờ Việt Nam (UTC+7) khớp chuẩn với CSV H1.
      - Nếu nến M5 thuộc cùng giờ với cây nến H1 cuối cùng: cập nhật High, Low, Close.
      - Nếu nến M5 thuộc giờ mới: tự động tạo cây nến H1 đang chạy (forming H1 candle)
        từ các nến M5 trong giờ đó và tính lại EMA21, EMA50, RSI, ATR tức thời.
    """
    if not candles:
        return candles

    rt_data = fetch_realtime_m5(timeout=4)
    symbols_map = rt_data.get("symbols", {})
    if not symbols_map:
        return candles

    sym_data = symbols_map.get(commodity.upper())
    if not sym_data:
        for k, v in symbols_map.items():
            if normalize_commodity_key(k) == commodity.upper():
                sym_data = v
                break

    if not sym_data or not sym_data.get("latest_m5"):
        return candles

    latest_m5 = sym_data["latest_m5"]
    forming_h1 = sym_data.get("forming_h1") or latest_m5

    try:
        m5_close = float(latest_m5.get("close", 0))
        if m5_close <= 0:
            return candles

        m5_open = float(forming_h1.get("open", latest_m5.get("open", m5_close)))
        m5_high = float(forming_h1.get("high", latest_m5.get("high", m5_close)))
        m5_low = float(forming_h1.get("low", latest_m5.get("low", m5_close)))

        vn_dt = parse_to_vn_datetime(latest_m5.get("time"))
        h1_time_str = vn_dt.strftime("%Y-%m-%d %H:00")

        last_c = candles[-1]
        last_time_prefix = str(last_c.get("time", ""))[:13]
        new_time_prefix = h1_time_str[:13]

        prev_ema21 = float(last_c.get("ema21", m5_close))
        prev_ema50 = float(last_c.get("ema50", m5_close))
        prev_atr = float(last_c.get("atr", abs(m5_high - m5_low) or 5.0))
        prev_rsi = float(last_c.get("rsi", 50.0))

        k21 = 2.0 / (21.0 + 1.0)
        k50 = 2.0 / (50.0 + 1.0)
        # Không lấy ema21/ema50/atr/rsi của khung M5 đè lên khung H1 để tránh méo chỉ báo H1
        new_ema21 = round(m5_close * k21 + prev_ema21 * (1 - k21), 4)
        new_ema50 = round(m5_close * k50 + prev_ema50 * (1 - k50), 4)
        new_rsi = round(prev_rsi, 2)
        new_atr = round(prev_atr, 4)

        if new_time_prefix == last_time_prefix:
            candles[-1]["high"] = max(float(last_c["high"]), m5_high)
            candles[-1]["low"] = min(float(last_c["low"]), m5_low)
            candles[-1]["close"] = m5_close
            candles[-1]["ema21"] = new_ema21
            candles[-1]["ema50"] = new_ema50
            candles[-1]["rsi"] = new_rsi
            candles[-1]["atr"] = new_atr
            candles[-1]["is_realtime_m5"] = True
        elif new_time_prefix > last_time_prefix:
            new_bar = dict(last_c)
            new_bar.update({
                "time": h1_time_str,
                "open": m5_open,
                "high": m5_high,
                "low": m5_low,
                "close": m5_close,
                "ema21": new_ema21,
                "ema50": new_ema50,
                "rsi": new_rsi,
                "atr": new_atr,
                "is_realtime_m5": True
            })
            candles.append(new_bar)
    except Exception as e:
        print(f"[TV_WEBHOOK] Lỗi ghép nến M5 cho {commodity}: {e}")

    return candles


def is_us_session_vn(dt_vn: datetime.datetime = None) -> bool:
    """
    Kiểm tra thời điểm hiện tại (Giờ Việt Nam UTC+7) có thuộc Phiên Mỹ cao điểm
    của CBOT (19:30 -> 02:00 sáng hôm sau) hay không.
    """
    if dt_vn is None:
        dt_vn = datetime.datetime.utcnow() + VN_OFFSET
    hm = dt_vn.hour * 60 + dt_vn.minute
    return (hm >= 19 * 60 + 30) or (hm <= 2 * 60)


def get_m15_m30_closed_impulse(commodity: str, last_closed_h1: dict) -> dict:
    """
    TẦNG 1B (Adaptive Fast Mode — M15/M30 Đóng Cửa):
    Xác định cấu trúc xung lực sớm trong lòng cây nến H1 khi vào Phiên Mỹ (19:30 - 02:00 VN)
    hoặc khi có nến Xung Lực (Displacement >= 0.75 * ATR_H1, thân nến >= 55%).
    Chỉ chốt cấu trúc trên cụm nến M15 / M30 ĐÃ ĐÓNG CỬA (tối thiểu 3 nến M5 = 15 phút),
    tuyệt đối không dùng nến M5 lẻ chưa đóng cụm 15 phút để tránh nhiễu râu nến.
    """
    if not last_closed_h1:
        return {"is_active": False}

    c_code = normalize_commodity_key(commodity).upper()
    cached = load_cached_m5()
    symbols = cached.get("symbols", {})
    sym_data = symbols.get(c_code)
    if not sym_data:
        for k, v in symbols.items():
            if normalize_commodity_key(k) == c_code:
                sym_data = v
                break

    atr_h1 = float(last_closed_h1.get("atr", 3.5) or 3.5)
    ema21_h1 = float(last_closed_h1.get("ema21", last_closed_h1.get("close", 0)))
    h1_high = float(last_closed_h1.get("high", 0))
    h1_low = float(last_closed_h1.get("low", 0))

    # Lấy dữ liệu từ history_m5 hoặc forming_h1
    history_m5 = (sym_data or {}).get("history_m5", [])
    forming_h1 = (sym_data or {}).get("forming_h1", {})
    latest_m5 = (sym_data or {}).get("latest_m5", {})

    if not latest_m5:
        return {"is_active": False}

    vn_dt = parse_to_vn_datetime(latest_m5.get("time"))
    in_us_session = is_us_session_vn(vn_dt)
    current_hour_prefix = vn_dt.strftime("%Y-%m-%d %H")

    # Lọc các nến M5 trong giờ hiện tại đã hoàn tất mốc M15 (:15, :30, :45)
    hour_m5 = []
    for bar in history_m5:
        b_dt = parse_to_vn_datetime(bar.get("time"))
        if b_dt.strftime("%Y-%m-%d %H") == current_hour_prefix:
            hour_m5.append((b_dt, bar))

    m5_count = max(len(hour_m5), int(forming_h1.get("m5_count", 0) or 0))
    # Phải có ít nhất 3 nến M5 (tức đã đóng xong ít nhất 1 cây nến M15) mới xét cấu trúc Tầng 1B
    if m5_count < 3:
        return {"is_active": False}

    # Chỉ lấy đến mốc M15 đã đóng gần nhất (lấy bội số của 3 nến M5: 3 nến = M15, 6 nến = M30, 9 nến = M45)
    closed_m15_bars_count = (min(len(hour_m5), 12) // 3) * 3
    if closed_m15_bars_count >= 3:
        locked_bars = [b for _, b in hour_m5[:closed_m15_bars_count]]
        b_open = float(locked_bars[0].get("open", forming_h1.get("open", 0)))
        b_high = max(float(x.get("high", 0)) for x in locked_bars)
        b_low = min(float(x.get("low", 999999)) for x in locked_bars)
        b_close = float(locked_bars[-1].get("close", 0))
        tf_minutes = closed_m15_bars_count * 5
    else:
        # Fallback từ forming_h1 nếu đã đủ >= 3 nến M5
        b_open = float(forming_h1.get("open", latest_m5.get("open", 0)))
        b_high = float(forming_h1.get("high", latest_m5.get("high", 0)))
        b_low = float(forming_h1.get("low", latest_m5.get("low", 0)))
        b_close = float(forming_h1.get("close", latest_m5.get("close", 0)))
        tf_minutes = (m5_count // 3) * 15

    if b_open <= 0 or b_close <= 0 or b_high <= b_low:
        return {"is_active": False}

    candle_range = b_high - b_low
    body_size = abs(b_close - b_open)
    body_ratio = body_size / candle_range if candle_range > 0 else 0.0

    # Ngưỡng kích hoạt:
    # - Trong Phiên Mỹ: Biên độ cụm M15/M30 >= 0.65 * ATR_H1 và thân nến >= 55%
    # - Ngoài Phiên Mỹ (Đột biến tin tức): Biên độ cụm M15/M30 >= 0.85 * ATR_H1 và thân nến >= 60%
    min_atr_mult = 0.65 if in_us_session else 0.85
    min_body_ratio = 0.55 if in_us_session else 0.60

    is_displacement = (candle_range >= min_atr_mult * atr_h1) and (body_ratio >= min_body_ratio)
    if not is_displacement:
        return {"is_active": False}

    side = "MUA" if b_close > b_open else "BÁN"
    # Kiểm tra phá vỡ cấu trúc ngắn hạn (vượt EMA21_H1 hoặc cực trị nến H1 trước)
    if side == "MUA" and b_close < ema21_h1 and b_close < h1_high:
        return {"is_active": False}
    if side == "BÁN" and b_close > ema21_h1 and b_close > h1_low:
        return {"is_active": False}

    # Điểm đón Entry chuẩn ICT cho sóng mạnh: Equilibrium 50% (0.5 Fibo / FVG) của cụm nến xung lực M15/M30
    fvg_eq_entry = round((b_open + b_close) / 2.0, 2)
    if side == "MUA":
        sl_price = round(b_low - 0.35 * atr_h1, 2)
        risk = round(max(2.0, fvg_eq_entry - sl_price), 2)
        tp1 = round(fvg_eq_entry + 1.0 * risk, 2)
        tp2 = round(fvg_eq_entry + 1.5 * risk, 2)
        tp3 = round(fvg_eq_entry + 2.0 * risk, 2)
    else:
        sl_price = round(b_high + 0.35 * atr_h1, 2)
        risk = round(max(2.0, sl_price - fvg_eq_entry), 2)
        tp1 = round(fvg_eq_entry - 1.0 * risk, 2)
        tp2 = round(fvg_eq_entry - 1.5 * risk, 2)
        tp3 = round(fvg_eq_entry - 2.0 * risk, 2)

    tf_label = "M30 Đóng Cửa" if tf_minutes >= 30 else "M15 Đóng Cửa"
    regime_str = "Phiên Mỹ (Fast Mode)" if in_us_session else "Đột Biến Biên Độ (Displacement)"

    return {
        "is_active": True,
        "timeframe_label": tf_label,
        "regime_label": regime_str,
        "side": side,
        "open": round(b_open, 2),
        "high": round(b_high, 2),
        "low": round(b_low, 2),
        "close": round(b_close, 2),
        "entry_target": fvg_eq_entry,
        "sl_price": sl_price,
        "tp1_price": tp1,
        "tp2_price": tp2,
        "tp3_price": tp3,
        "risk_pts": risk,
        "body_pct": int(round(body_ratio * 100)),
        "atr_ratio": round(candle_range / atr_h1, 2),
        "time_vn": vn_dt.strftime("%Y-%m-%d %H:%M")
    }


def _get_latest_h1_time_vn(commodity: str):
    """Đọc mốc thời gian mới nhất của file CSV H1 Active (giờ VN) để so sánh độ mới của nến M5."""
    h1_path = OUTPUT_DIR / f"{normalize_commodity_key(commodity).upper()}_active_H1.csv"
    if not h1_path.exists():
        return None
    try:
        with open(h1_path, "rb") as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            f.seek(max(0, size - 512), os.SEEK_SET)
            lines = f.read().decode("utf-8", errors="ignore").strip().splitlines()
        for line in reversed(lines):
            parts = line.split(",")
            if parts and len(parts[0]) >= 16 and parts[0][:4].isdigit():
                return parse_to_vn_datetime(parts[0])
    except Exception:
        pass
    return None


def is_m5_fresh(commodity: str, m5_time_vn) -> bool:
    """
    Kiểm tra nến M5 có còn mới (fresh) so với dữ liệu H1 Active hay không.
    Nếu Alert TradingView bị dừng/hết hạn khiến nến M5 cũ hơn nến H1 mới nhất -> trả về False
    để hệ thống tự động rơi về dùng giá H1/D1 thực tế, tránh ghi đè giá cũ.
    """
    try:
        m5_dt = parse_to_vn_datetime(m5_time_vn)
        h1_dt = _get_latest_h1_time_vn(commodity)
        if h1_dt is not None and m5_dt < h1_dt:
            return False
        return True
    except Exception:
        return True


def get_latest_m5_price(commodity: str, max_cache_age_sec: int = 60, allow_stale: bool = False) -> dict:
    """
    Lấy giá nến M5 Realtime mới nhất (close, open, high, low, volume, time_vn, diff, pct).
    Tự động kéo dữ liệu mới từ Google Apps Script nếu cache đã quá 60 giây.
    Dùng để thay thế hoặc đè lên giá nến H1 trên toàn bộ các trang Streamlit.
    """
    c_code = normalize_commodity_key(commodity).upper()
    
    # Kiểm tra tuổi cache, nếu quá 60s hoặc chưa có thì tự động fetch từ GAS Webhook
    need_refresh = True
    if CACHE_M5_FILE.exists():
        try:
            mtime = CACHE_M5_FILE.stat().st_mtime
            age = (datetime.datetime.now() - datetime.datetime.fromtimestamp(mtime)).total_seconds()
            if age < max_cache_age_sec:
                need_refresh = False
        except Exception:
            need_refresh = True

    if need_refresh:
        cached = fetch_realtime_m5(timeout=3)
    else:
        cached = load_cached_m5()

    symbols = cached.get("symbols", {})
    sym_data = symbols.get(c_code)
    if not sym_data:
        for k, v in symbols.items():
            if normalize_commodity_key(k) == c_code:
                sym_data = v
                break
    if not sym_data or not sym_data.get("latest_m5"):
        return None

    m5 = sym_data["latest_m5"]
    forming = sym_data.get("forming_h1") or m5
    try:
        close = float(m5.get("close", 0))
        if close <= 0:
            return None
        open_p = float(forming.get("open", m5.get("open", close)))
        high_p = float(forming.get("high", m5.get("high", close)))
        low_p  = float(forming.get("low", m5.get("low", close)))
        vol    = int(m5.get("volume", 0))
        time_vn = m5.get("time_vn") or str(m5.get("time", ""))
        if not allow_stale and not is_m5_fresh(c_code, time_vn):
            return None
        diff = round(close - open_p, 2)
        pct  = round((diff / open_p * 100.0), 2) if open_p > 0 else 0.0

        # Lấy tên contract thực tế từ TradingView và gắn mã kỳ hạn Active động (VD: ZWH27 (ZW1!))
        try:
            import sys as _sys
            if str(DATA_DIR) not in _sys.path:
                _sys.path.insert(0, str(DATA_DIR))
            from data_config import get_contract_info as _get_cinfo
            _act_info = _get_cinfo(c_code, "active")
            _act_short = _act_info["short"]
            _act_cqg = _act_info["cqg"]
        except Exception:
            _act_short = c_code
            _act_cqg = c_code

        raw_contract = str(m5.get("contract") or "").strip()
        if not raw_contract or raw_contract.upper().endswith("1!"):
            actual_contract = f"{_act_short} ({raw_contract})" if raw_contract else _act_short
        else:
            actual_contract = raw_contract
        return {
            "symbol": c_code,
            "contract": actual_contract,
            "active_short": _act_short,
            "active_cqg": _act_cqg,
            "close": close,
            "open": open_p,
            "high": high_p,
            "low": low_p,
            "volume": vol,
            "diff": diff,
            "pct": pct,
            "time_vn": time_vn,
            "interval": m5.get("interval", "M5"),
            "is_m5": True
        }
    except Exception:
        return None


def merge_realtime_m5_into_df(df, commodity: str):
    """
    Ghép nến M5 Realtime vào DataFrame nến H1 của Pandas (dùng cho biểu đồ và bảng giá).
    """
    if df is None or df.empty:
        return df

    m5_info = get_latest_m5_price(commodity)
    if not m5_info:
        return df

    import pandas as pd
    try:
        tcol = next((c for c in df.columns if c.lower() in ['time', 'datetime', 'date', 'timestamp']), None)
        if not tcol:
            return df

        m5_close = m5_info["close"]
        m5_open  = m5_info["open"]
        m5_high  = m5_info["high"]
        m5_low   = m5_info["low"]
        time_vn  = m5_info["time_vn"]
        h1_time_str = str(time_vn)[:13] + ":00"

        last_idx = df.index[-1]
        last_time_val = str(df.loc[last_idx, tcol])[:13]
        new_time_val  = str(h1_time_str)[:13]

        ccol = next((c for c in df.columns if c.lower() == 'close'), 'Close')
        hcol = next((c for c in df.columns if c.lower() == 'high'), 'High')
        lcol = next((c for c in df.columns if c.lower() == 'low'), 'Low')
        ocol = next((c for c in df.columns if c.lower() == 'open'), 'Open')

        if new_time_val == last_time_val:
            df.loc[last_idx, hcol] = max(float(df.loc[last_idx, hcol]), m5_high)
            df.loc[last_idx, lcol] = min(float(df.loc[last_idx, lcol]), m5_low)
            df.loc[last_idx, ccol] = m5_close
        elif new_time_val > last_time_val:
            new_row = df.loc[last_idx].to_dict()
            new_row[tcol] = pd.to_datetime(h1_time_str) if isinstance(df.loc[last_idx, tcol], pd.Timestamp) else h1_time_str
            new_row[ocol] = m5_open
            new_row[hcol] = m5_high
            new_row[lcol] = m5_low
            new_row[ccol] = m5_close
            df = pd.concat([df, pd.DataFrame([new_row])], ignore_index=True)
    except Exception as e:
        print(f"[TV_WEBHOOK] Lỗi ghép M5 vào DataFrame cho {commodity}: {e}")

    return df


def sync_m5_to_active_h1_csv():
    """
    Cập nhật trực tiếp giá nến M5 mới nhất (hợp đồng Active / 1!) vào file CSV H1 Active
    (và file Swing nếu Swing trùng mã với Active), tránh ghi đè nhầm giá Active lên HĐ kỳ xa (DCA/Swing khác kỳ).
    """
    import pandas as pd
    for comm in ["ZC", "ZW"]:
        m5_info = get_latest_m5_price(comm)
        if not m5_info:
            continue
        csv_files = [
            OUTPUT_DIR / f"{comm}_active_H1.csv",
            OUTPUT_DIR / f"{comm}_90d_H1.csv",
        ]
        try:
            import sys as _sys
            if str(DATA_DIR) not in _sys.path:
                _sys.path.insert(0, str(DATA_DIR))
            from data_config import get_contract_info as _get_cinfo
            if _get_cinfo(comm, "swing")["short"] == _get_cinfo(comm, "active")["short"]:
                csv_files.append(OUTPUT_DIR / f"{comm}_swing_H1.csv")
        except Exception:
            pass
        for cf in csv_files:
            if cf.exists():
                try:
                    df = pd.read_csv(cf)
                    df = merge_realtime_m5_into_df(df, comm)
                    df.to_csv(cf, index=False)
                except Exception as e:
                    print(f"[TV_WEBHOOK] Lỗi cập nhật M5 vào {cf.name}: {e}")


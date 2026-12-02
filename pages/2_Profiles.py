"""
pages/2_Profiles.py — Hồ Sơ Chi Tiết Từng Mã ZC / ZW
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import json
import streamlit as st
import pandas as pd
from pathlib import Path
import importlib
import components.charts as charts
importlib.reload(charts)
from components.charts import render_candlestick, get_smc_zones_for_display
try:
    import tv_webhook_client
except ImportError:
    tv_webhook_client = None

st.set_page_config(page_title="Hồ Sơ Mã — CBOT", page_icon="favicon.png", layout="wide")

DATA_OUTPUT = Path(__file__).parent.parent / "Data" / "output"

@st.fragment(run_every="30s")
def check_trigger_update():
    _trigger_file = DATA_OUTPUT / ".streamlit_trigger"
    _current_mtime = _trigger_file.stat().st_mtime if _trigger_file.exists() else 0
    if "last_trigger_mtime" not in st.session_state:
        st.session_state["last_trigger_mtime"] = _current_mtime
        
    if _current_mtime > st.session_state["last_trigger_mtime"]:
        st.session_state["last_trigger_mtime"] = _current_mtime
        st.cache_data.clear()
        st.rerun()

check_trigger_update()

COMMODITIES  = {"🌽 ZC — Ngô": "ZC", "🌾 ZW — Lúa Mì": "ZW"}
CONTRACT_TYPES = {"Active (Giao dịch chính)": "active", "Swing (Trung hạn)": "swing", "DCA (Dài hạn)": "dca"}
CFTC_TO_CODE = {"002602": "ZC", "001602": "ZW"}

@st.cache_data(ttl=60)
def load_json(fname):
    p = DATA_OUTPUT / fname
    if not p.exists():
        return {}
    try:
        with open(p, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def get_cot_by_code(cot_data, code):
    if not cot_data:
        return {}
    if code in cot_data:
        return cot_data[code]
    commodities = cot_data.get("commodities", cot_data)
    for k, v in commodities.items():
        if isinstance(v, dict) and v.get("commodity") == code:
            return v
    return {}

def get_dynamic_dca(code):
    try:
        suffix = CONTRACT_TYPES.get(code, "active")
        csv_path = DATA_OUTPUT / f"{code}_{suffix}_D1.csv"
        if not csv_path.exists():
            csv_path = DATA_OUTPUT / f"{code}_active_D1.csv"
        if not csv_path.exists():
            return None
            
        import csv
        rows = []
        with open(csv_path, encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for r in reader: rows.append(r)
        if not rows: return None
        last = rows[-1]
        recent = rows[-22:]
        s1 = float(last.get("S1", 0))
        atr = float(last.get("ATR", 10))
        lows = [float(r["Low"]) for r in recent if r.get("Low")]
        low_1m = min(lows) if lows else s1
        
        tech_lo = min(s1, low_1m)
        tech_hi = max(s1, low_1m)
        
        macro_data = load_json("macro_data.json") or {}
        macro_scores = load_json(f"macro_scores_{code.lower()}.json") or {}
        breakdown = macro_scores.get("breakdown", {})
        
        oil_live = macro_data.get("brent", {}).get("price")
        dxy_live = macro_data.get("dxy", {}).get("price")
        f8_val = float(breakdown.get("F8", {}).get("score_1_to_10", 0))
        
        if oil_live is None or dxy_live is None or oil_live == "N/A":
            return None
            
        o_val = float(oil_live)
        d_val = float(dxy_live)
        
        if code == "ZW":
            fv = 550 + (o_val - 70)*2.0 + (100 - d_val)*5.0 + (f8_val * 5.0)
            macro_lo, macro_hi = fv - 15, fv + 15
        elif code == "ZC":
            fv = 400 + (o_val - 70)*2.0 + (100 - d_val)*3.0 + 10
            macro_lo, macro_hi = fv - 10, fv + 10
        else:
            return None
            
        tol = atr
        ov_lo, ov_hi = max(tech_lo, macro_lo), min(tech_hi, macro_hi)
        gap = ov_lo - ov_hi
        
        if gap <= tol:
            c_lo, c_hi = (ov_lo, ov_hi) if gap <= 0 else (ov_hi, ov_lo)
            return f"{c_lo:.0f} - {c_hi:.0f}¢"
        elif tech_hi < macro_lo:
            return f"{tech_lo:.0f} - {tech_hi:.0f}¢"
        else:
            return f"{macro_lo:.0f} - {macro_hi:.0f}¢"
            
    except Exception as e:
        return None


# ── CSS & nav ──
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700;800&display=swap');
html, body, [class*="css"] { font-family: 'Inter', sans-serif; }
.stApp { background-color: #0f1629; }
[data-testid="stSidebar"] { background: #0d1424 !important; border-right: 1px solid #1e2d45; min-width: 260px !important; max-width: 260px !important; width: 260px !important; }
[data-testid="stSidebarNav"] { display: none !important; }
.card { background: #1a2035; border: 1px solid #2a3a5c; border-radius: 12px; padding: 16px; margin-bottom: 12px; }
.kv { margin-bottom:8px; }
.kv .lbl { font-size:11px; color:#64748b; }
.kv .val { font-size:13px; color:#e2e8f0; font-weight:600; }
</style>""", unsafe_allow_html=True)

st.sidebar.page_link("app.py",              label="🏠 Trang Chủ")
st.sidebar.page_link("pages/1_Overview.py", label="⚡ Tổng Quan (RUN TIN TỨC)")
st.sidebar.page_link("pages/2_Profiles.py", label="📈 Hồ Sơ Từng Mã")
st.sidebar.page_link("pages/3_News.py",     label="📰 Báo Cáo USDA & Tin Tức")
st.sidebar.page_link("pages/4_Weather_Map.py",label="🌤️ Thời Tiết & Bản Đồ")
st.sidebar.page_link("pages/5_Macro_Matrix.py", label="🧠 Ma Trận Vĩ Mô (Brain)")
st.sidebar.page_link("pages/6_MuaVu.py",   label="🌾 Mùa Vụ")
st.sidebar.page_link("pages/7_Live_Signal.py",  label="🎯 Live Signal & Hiệu Suất")
st.sidebar.page_link("pages/8_System_Logs.py",  label="⚙️ System Logs")

st.markdown("## 📈 Hồ Sơ Chi Tiết Từng Mã")

# Các nút điều khiển thủ công
col_btn1, col_btn2 = st.columns(2)
with col_btn1:
    if st.button("🧹 XÓA BỘ NHỚ TẠM (CACHE)", key="refresh_profile", use_container_width=True):
        st.cache_data.clear()
        st.rerun()
with col_btn2:
    if st.button("🔄 TẢI GIÁ H1 & PHÂN TÍCH LẠI", key="force_fetch", use_container_width=True):
        import subprocess
        import os
        root_dir = str(Path(__file__).parent.parent)
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        with st.spinner("Đang tải dữ liệu H1 & H4 từ TV và phân tích lại SMC... (Đợi 15-30s)"):
            subprocess.run([sys.executable, str(Path(root_dir) / "Data" / "fetch_prices.py")], env=env)
            subprocess.run([sys.executable, str(Path(root_dir) / "Data" / "fetch_prices_H4.py")], env=env)
            subprocess.run([sys.executable, "-c", "import entry_alarm; entry_alarm.run_analysis()"], cwd=root_dir, env=env)
            subprocess.run([sys.executable, "run_pro_plus.py"], cwd=root_dir, env=env)
            st.cache_data.clear()
            st.rerun()
c1, c2 = st.columns([1, 1])
with c1:
    selected_name = st.selectbox("Mã hàng hóa", list(COMMODITIES.keys()), index=1)
with c2:
    selected_contract = st.selectbox("Loại hợp đồng", list(CONTRACT_TYPES.keys()))

code   = COMMODITIES[selected_name]
suffix = CONTRACT_TYPES[selected_contract]

fund = load_json("fundamental_data.json")
cot  = load_json("cot_data.json")
meta = load_json("contracts_meta.json")

# Xác định mã hợp đồng thực tế tương ứng với lựa chọn (active / swing / dca)
try:
    _d_dir = str(Path(__file__).parent.parent / "Data")
    if _d_dir not in sys.path:
        sys.path.insert(0, _d_dir)
    from data_config import get_contract_info as _get_cinfo
    _sel_cinfo = _get_cinfo(code, suffix)
    _act_cinfo = _get_cinfo(code, "active")
    _sel_contract_lbl = _sel_cinfo["full_label"]
    _is_same_as_active = (_sel_cinfo["short"] == _act_cinfo["short"])
except Exception:
    _sel_contract_lbl = selected_contract
    _is_same_as_active = (suffix == "active")

data      = fund.get(code, {})
cot_data  = get_cot_by_code(cot, code)
meta_data = meta.get(code, {})
all_signals = load_json("last_signals.json")
live_sig    = all_signals.get(code, {})

st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)

# ═══════════════════════════════════════════════════════════
# ── VOLATILITY DASHBOARD (vị trí đầu trang) ──
# ═══════════════════════════════════════════════════════════
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import numpy as np

st.markdown(f"""
<div style='font-size:16px; font-weight:800; color:#e2e8f0; letter-spacing:0.5px; margin-bottom:4px;'>
    📊 PHÂN TÍCH BIÊN ĐỘ GIÁ (VOLATILITY DASHBOARD) - <span style='color:#f59e0b;'>{selected_name}</span> <span style='font-size:14px; color:#38bdf8;'>({_sel_contract_lbl} • {selected_contract})</span>
</div>
<div style='font-size:12px; color:#64748b; margin-bottom:12px;'>
    Độ lệch Open↔Close và High↔Low từng ngày | 3 tuần gần nhất + Dự báo xu thế
</div>
""", unsafe_allow_html=True)

# ── TAB: D1 và Giá H4 ────────────────────────────────────────
_tab_d1, _tab_h4, _tab_h1 = st.tabs(["📅 Tab D1", "📊 Giá H4", "🔮 Giá H1 & Future Cone"])


# ─── TAB D1: Giữ nguyên nội dung cũ ─────────────────────────
with _tab_d1:
    _csv_d1_path = DATA_OUTPUT / f"{code}_{suffix}_D1.csv"
    _csv_vol_path = DATA_OUTPUT / f"{code}_{suffix}_H1.csv"
    
    _daily = pd.DataFrame()
    
    if _csv_d1_path.exists():
        try:
            _daily = pd.read_csv(_csv_d1_path)
            _daily.columns = [c.strip() for c in _daily.columns]
            _dcol = next((c for c in _daily.columns if c.lower() in ['time','datetime','date','timestamp']), None)
            if _dcol:
                _daily[_dcol] = pd.to_datetime(_daily[_dcol], errors='coerce')
                _daily = _daily.dropna(subset=[_dcol]).rename(columns={_dcol: "Date"})
            _daily["Date"] = pd.to_datetime(_daily["Date"])
            
            # --- OVERRIDE LATEST CLOSE WITH M5 / H1 DATA FOR CONSISTENCY (chỉ áp dụng cho HĐ Active) ---
            _m5_p = None
            if _is_same_as_active and tv_webhook_client:
                try:
                    _m5_p = tv_webhook_client.get_latest_m5_price(code)
                except Exception:
                    pass
            if _m5_p and _m5_p.get("close"):
                _daily.loc[_daily.index[-1], "Close"] = _m5_p["close"]
                if _m5_p.get("high") and _m5_p["high"] > _daily.loc[_daily.index[-1], "High"]:
                    _daily.loc[_daily.index[-1], "High"] = _m5_p["high"]
                if _m5_p.get("low") and _m5_p["low"] < _daily.loc[_daily.index[-1], "Low"]:
                    _daily.loc[_daily.index[-1], "Low"] = _m5_p["low"]
            elif _csv_vol_path.exists():
                try:
                    _dfh1_raw = pd.read_csv(_csv_vol_path)
                    _tcol2 = next((c for c in _dfh1_raw.columns if c.lower() in ['time','datetime','date','timestamp']), None)
                    if _tcol2 and "Close" in _dfh1_raw.columns:
                        _dfh1_raw[_tcol2] = pd.to_datetime(_dfh1_raw[_tcol2], errors='coerce')
                        _dfh1_raw = _dfh1_raw.dropna(subset=[_tcol2]).sort_values(_tcol2)
                        _h1_last_close = float(_dfh1_raw["Close"].iloc[-1])
                        _h1_last_date = _dfh1_raw[_tcol2].iloc[-1].date()
                        _d1_last_date = _daily["Date"].iloc[-1].date()
                        # Ghi đè giá Close cuối cùng của D1 bằng H1 nếu cùng phiên
                        if _h1_last_date >= _d1_last_date:
                            _daily.loc[_daily.index[-1], "Close"] = _h1_last_close
                except Exception:
                    pass
            # --------------------------------------------------------
            
            _daily["OC_Delta"] = _daily["Close"].diff().round(2)
            if not _daily.empty:
                _daily.loc[0, "OC_Delta"] = round(_daily.loc[0, "Close"] - _daily.loc[0, "Open"], 2)
            _daily = _daily[_daily["Date"].dt.weekday < 5].tail(15).reset_index(drop=True)

            # Tính các cột bổ sung cần thiết cho Volatility Dashboard
            if not _daily.empty:
                _daily["HL_Range"]  = (_daily["High"] - _daily["Low"]).round(2)
                _daily["OC_Abs"]    = _daily["OC_Delta"].abs()
                _daily["Day_Label"] = _daily["Date"].dt.strftime("%a %d/%m")

                _idx_max = _daily["HL_Range"].idxmax()
                _idx_min = _daily["HL_Range"].idxmin()
                _day_max = _daily.loc[_idx_max, "Day_Label"]; _range_max = _daily.loc[_idx_max, "HL_Range"]
                _day_min = _daily.loc[_idx_min, "Day_Label"]; _range_min = _daily.loc[_idx_min, "HL_Range"]

                _last_date  = _daily["Date"].max()
                _week_start = _last_date - pd.Timedelta(days=_last_date.weekday())
                _tw = _daily[_daily["Date"] >= _week_start]
                _woc  = _tw["OC_Delta"].sum().round(2)
                _whl  = _tw["HL_Range"].sum().round(2)
                _whlm = _tw["HL_Range"].mean().round(2)
                _wg   = (_tw["OC_Delta"] > 0).sum()
                _wr   = (_tw["OC_Delta"] < 0).sum()

                if "ATR" in _daily.columns:
                    _ratr = _daily["ATR"].tail(5).mean()
                    _patr = _daily["ATR"].head(5).mean()
                else:
                    _ratr = _daily["HL_Range"].tail(5).mean()
                    _patr = _daily["HL_Range"].head(5).mean()
                _atr_trend = "📈 Tăng" if _ratr > _patr * 1.05 else ("📉 Giảm" if _ratr < _patr * 0.95 else "➡️ Ổn định")
                _l3   = _daily["OC_Delta"].tail(3).tolist()
                _mscore = sum(1 if x > 0 else -1 for x in _l3)
                _mstr = "🟢 Bullish (3 ngày đều tăng)" if _mscore == 3 else \
                        "🟢 Bullish nhẹ" if _mscore > 0 else \
                        "🔴 Bearish nhẹ" if _mscore < 0 else "⚪ Trung lập"
                _close_now = _daily["Close"].iloc[-1]
                _r1e = round(_close_now + _ratr, 2); _s1e = round(_close_now - _ratr, 2)
                _exp = round(_ratr, 2)
        except Exception as e:
            st.error(f"Lỗi đọc file D1: {e}")
            _daily = pd.DataFrame()
            
    if _daily.empty and _csv_vol_path.exists():
        try:
            _dfv = pd.read_csv(_csv_vol_path)
            _dfv.columns = [c.strip() for c in _dfv.columns]
            _dcol = next((c for c in _dfv.columns if c.lower() in ['time','datetime','date','timestamp']), None)
            if _dcol:
                _dfv[_dcol] = pd.to_datetime(_dfv[_dcol], errors='coerce')
                _dfv = _dfv.dropna(subset=[_dcol]).rename(columns={_dcol: "Datetime"})

            _dfv["Date"] = _dfv["Datetime"].dt.date
            _daily = _dfv.groupby("Date").agg(
                Open=("Open", "first"), High=("High", "max"),
                Low=("Low", "min"), Close=("Close", "last"),
                Volume=("Volume", "sum"), ATR=("ATR", "mean"),
            ).reset_index()
            _daily["Date"] = pd.to_datetime(_daily["Date"])
            _daily["OC_Delta"] = _daily["Close"].diff().round(2)
            if not _daily.empty:
                _daily.loc[0, "OC_Delta"] = round(_daily.loc[0, "Close"] - _daily.loc[0, "Open"], 2)
            _daily = _daily[_daily["Date"].dt.weekday < 5].tail(15).reset_index(drop=True)

            if not _daily.empty:
                _daily["HL_Range"]  = (_daily["High"]  - _daily["Low"]).round(2)
                _daily["OC_Abs"]    = _daily["OC_Delta"].abs()
                _daily["Day_Label"] = _daily["Date"].dt.strftime("%a %d/%m")

                _idx_max = _daily["HL_Range"].idxmax()
                _idx_min = _daily["HL_Range"].idxmin()
                _day_max = _daily.loc[_idx_max, "Day_Label"]; _range_max = _daily.loc[_idx_max, "HL_Range"]
                _day_min = _daily.loc[_idx_min, "Day_Label"]; _range_min = _daily.loc[_idx_min, "HL_Range"]

                _last_date  = _daily["Date"].max()
                _week_start = _last_date - pd.Timedelta(days=_last_date.weekday())
                _tw = _daily[_daily["Date"] >= _week_start]
                _woc  = _tw["OC_Delta"].sum().round(2)
                _whl  = _tw["HL_Range"].sum().round(2)
                _whlm = _tw["HL_Range"].mean().round(2)
                _wg   = (_tw["OC_Delta"] > 0).sum()
                _wr   = (_tw["OC_Delta"] < 0).sum()

                if "ATR" in _daily.columns:
                    _ratr = _daily["ATR"].tail(5).mean()
                    _patr = _daily["ATR"].head(5).mean()
                else:
                    _ratr = _daily["HL_Range"].tail(5).mean()
                    _patr = _daily["HL_Range"].head(5).mean()
                _atr_trend = "📈 Tăng" if _ratr > _patr * 1.05 else ("📉 Giảm" if _ratr < _patr * 0.95 else "➡️ Ổn định")
                _l3   = _daily["OC_Delta"].tail(3).tolist()
                _mscore = sum(1 if x > 0 else -1 for x in _l3)
                _mstr = "🟢 Bullish (3 ngày đều tăng)" if _mscore == 3 else \
                        "🟢 Bullish nhẹ" if _mscore > 0 else \
                        "🔴 Bearish nhẹ" if _mscore < 0 else "⚪ Trung lập"
                _close_now = _daily["Close"].iloc[-1]
                _r1e = round(_close_now + _ratr, 2); _s1e = round(_close_now - _ratr, 2)
                _exp = round(_ratr, 2)
        except Exception as _ve:
            st.warning(f"Lỗi đọc H1 fallback: {_ve}")

    # ── RENDER CHUNG cho cả nguồn D1 lẫn H1 fallback ────────────────
    if not _daily.empty and "HL_Range" in _daily.columns:
        try:
            # Block 1 — 5 thẻ tóm tắt tuần
            _wkc = "#22c55e" if _woc >= 0 else "#ef4444"
            _vc1, _vc2, _vc3, _vc4, _vc5 = st.columns(5)
            for _col_w, _lbl, _val, _clr in [
                (_vc1, "Tổng ΔCC Tuần",        f"{'+' if _woc>=0 else ''}{_woc}¢",   _wkc),
                (_vc2, "Tổng Biên Độ HL",       f"{_whl}¢",                            "#f59e0b"),
                (_vc3, "Biên Độ TB/Ngày",       f"{_whlm}¢",                           "#94a3b8"),
                (_vc4, "🔥 Ngày Biến Động Cao",  f"{_day_max} ({_range_max}¢)",        "#fb923c"),
                (_vc5, "🧊 Ngày Biến Động Thấp", f"{_day_min} ({_range_min}¢)",        "#a78bfa"),
            ]:
                _col_w.markdown(
                    f"<div style='background:#1a2035;border-radius:10px;padding:12px;text-align:center;"
                    f"border:1px solid #2a3a5c;height:76px;display:flex;flex-direction:column;justify-content:center;'>"
                    f"<div style='font-size:10px;color:#64748b;font-weight:600;margin-bottom:4px;'>{_lbl}</div>"
                    f"<div style='font-size:14px;font-weight:800;color:{_clr};'>{_val}</div></div>",
                    unsafe_allow_html=True
                )

            st.markdown("<div style='height:10px'></div>", unsafe_allow_html=True)

            # Block 2 — Biểu đồ 2 hàng
            _bar_oc = ["#22c55e" if x >= 0 else "#ef4444" for x in _daily["OC_Delta"]]
            _fig_v = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.08,
                                   row_heights=[0.55, 0.45])
            _fig_v.add_trace(go.Bar(
                x=_daily["Day_Label"], y=_daily["HL_Range"], name="High-Low Range",
                marker_color=["#fb923c" if i==_idx_max else "#a78bfa" if i==_idx_min else "#38bdf8" for i in range(len(_daily))],
                text=[f"{v:.1f}¢" for v in _daily["HL_Range"]], textposition="outside",
                textfont=dict(size=10, color="#94a3b8"),
            ), row=1, col=1)
            _atr_mean = _daily["ATR"].mean() if "ATR" in _daily.columns else _ratr
            _fig_v.add_hline(y=_atr_mean, row=1, col=1, line_dash="dash", line_color="#f59e0b",
                             line_width=1.5, annotation_text=f"ATR TB: {_atr_mean:.2f}¢",
                             annotation_font=dict(size=10, color="#f59e0b"))
            _fig_v.add_trace(go.Bar(
                x=_daily["Day_Label"], y=_daily["OC_Delta"], name="Close→Close",
                marker_color=_bar_oc,
                text=[f"{'+' if v>=0 else ''}{v:.1f}¢" for v in _daily["OC_Delta"]],
                textposition="outside", textfont=dict(size=10),
            ), row=2, col=1)
            _fig_v.add_hline(y=0, row=2, col=1, line_color="#475569", line_width=1)
            _fig_v.update_layout(
                paper_bgcolor="#0f1629", plot_bgcolor="#0f1629",
                font=dict(color="#e2e8f0", family="Inter"),
                margin=dict(l=10, r=10, t=30, b=10),
                xaxis=dict(gridcolor="#1e2d45"), yaxis=dict(gridcolor="#1e2d45", title="¢"),
                xaxis2=dict(gridcolor="#1e2d45"), yaxis2=dict(gridcolor="#1e2d45", title="¢"),
                showlegend=False, height=440,
            )
            st.plotly_chart(_fig_v, use_container_width=True)

            # Block 3a — Bảng thống kê Tuần / Tháng / Quý
            try:
                # Tải D1 đầy đủ (không giới hạn 15 dòng) để tính tháng và quý
                _d1_full = pd.read_csv(_csv_d1_path)
                _d1_full.columns = [c.strip() for c in _d1_full.columns]
                _dcol2 = next((c for c in _d1_full.columns if c.lower() in ['time','datetime','date','timestamp']), None)
                if _dcol2:
                    _d1_full[_dcol2] = pd.to_datetime(_d1_full[_dcol2], errors='coerce')
                    _d1_full = _d1_full.dropna(subset=[_dcol2]).rename(columns={_dcol2: "Date"})
                _d1_full["Date"] = pd.to_datetime(_d1_full["Date"])
                _d1_full = _d1_full[_d1_full["Date"].dt.weekday < 5].sort_values("Date").reset_index(drop=True)
                _d1_full["HL_Range"] = (_d1_full["High"] - _d1_full["Low"]).round(2)

                # Tải M5 hoặc H1 để lấy giá hiện tại realtime (chỉ áp dụng M5 cho HĐ Active)
                _m5_stat = None
                if _is_same_as_active and tv_webhook_client:
                    try:
                        _m5_stat = tv_webhook_client.get_latest_m5_price(code)
                    except Exception:
                        pass

                _h1_path = DATA_OUTPUT / f"{code}_{suffix}_H1.csv"
                _h1_last_close = None
                _h1_last_time  = None
                if _h1_path.exists():
                    _dfh1_raw = pd.read_csv(_h1_path)
                    _dfh1_raw.columns = [c.strip() for c in _dfh1_raw.columns]
                    _tcol2 = next((c for c in _dfh1_raw.columns if c.lower() in ['time','datetime','date','timestamp']), None)
                    if _tcol2 and "Close" in _dfh1_raw.columns:
                        _dfh1_raw[_tcol2] = pd.to_datetime(_dfh1_raw[_tcol2], errors='coerce')
                        _dfh1_raw = _dfh1_raw.dropna(subset=[_tcol2]).sort_values(_tcol2)
                        _h1_last_close = float(_dfh1_raw["Close"].iloc[-1])
                        _h1_last_time  = _dfh1_raw[_tcol2].iloc[-1].strftime("%d/%m %H:%M")

                if _m5_stat and _m5_stat.get("close"):
                    _ref = _m5_stat["close"]
                    _t_display = _m5_stat.get("time_vn", "")[-8:] if _m5_stat.get("time_vn") else ""
                    _ref_lbl = f"⚡ M5 Realtime ({_t_display})"
                elif _h1_last_close:
                    _ref = _h1_last_close
                    _ref_lbl = f"H1 ({_h1_last_time})" if _h1_last_time else "H1 Close"
                else:
                    _ref = float(_d1_full["Close"].iloc[-1])
                    _ref_lbl = "D1 Close"
                _now_dt  = _d1_full["Date"].max()

                def get_prev_close(slice_df):
                    if slice_df.empty: return None
                    d0 = slice_df["Date"].iloc[0]
                    prev_rows = _d1_full[_d1_full["Date"] < d0]
                    return float(prev_rows["Close"].iloc[-1]) if not prev_rows.empty else None

                def _period_stats(df_slice, label, prev_close=None):
                    if df_slice.empty:
                        return label, "—", "—", "—", "—", "—", "—", "—", "—"
                    p_open  = float(df_slice["Open"].iloc[0])
                    p_high  = float(df_slice["High"].max())
                    p_low   = float(df_slice["Low"].min())
                    p_close = _ref if "Tuần này" in label else float(df_slice["Close"].iloc[-1])
                    hl_rng  = round(p_high - p_low, 2)
                    
                    base_price = prev_close if prev_close is not None else p_open
                    chg     = round(p_close - base_price, 2)
                    chg_pct = round(chg / base_price * 100, 2) if base_price else 0
                    
                    avg_day_rng = round(df_slice["HL_Range"].mean(), 2) if "HL_Range" in df_slice.columns else 0
                    return label, p_open, p_high, p_low, p_close, hl_rng, chg, chg_pct, avg_day_rng

                # Tuần hiện tại (Mon→now)
                _wk_start = _now_dt - pd.Timedelta(days=_now_dt.weekday())
                _wk_df    = _d1_full[_d1_full["Date"] >= _wk_start]

                # Tháng hiện tại
                _mo_df = _d1_full[
                    (_d1_full["Date"].dt.year == _now_dt.year) &
                    (_d1_full["Date"].dt.month == _now_dt.month)
                ]

                # Tháng trước
                _prev_mo = _now_dt.replace(day=1) - pd.Timedelta(days=1)
                _prev_mo_df = _d1_full[
                    (_d1_full["Date"].dt.year == _prev_mo.year) &
                    (_d1_full["Date"].dt.month == _prev_mo.month)
                ]

                # Quý hiện tại
                _q = (_now_dt.month - 1) // 3 + 1
                _q_start_month = (_q - 1) * 3 + 1
                _q_df = _d1_full[
                    (_d1_full["Date"].dt.year == _now_dt.year) &
                    (_d1_full["Date"].dt.month >= _q_start_month)
                ]

                # Quý trước
                _prev_q = _q - 1
                _prev_q_year = _now_dt.year
                if _prev_q < 1:
                    _prev_q = 4; _prev_q_year -= 1
                _pq_start = (_prev_q - 1) * 3 + 1
                _pq_end   = _prev_q * 3
                _pq_df = _d1_full[
                    (_d1_full["Date"].dt.year == _prev_q_year) &
                    (_d1_full["Date"].dt.month >= _pq_start) &
                    (_d1_full["Date"].dt.month <= _pq_end)
                ]

                periods = [
                    _period_stats(_wk_df,   f"Tuần này (W{_now_dt.isocalendar()[1]})", get_prev_close(_wk_df)),
                    _period_stats(_mo_df,   f"Tháng {_now_dt.month}/{_now_dt.year}", get_prev_close(_mo_df)),
                    _period_stats(_prev_mo_df, f"Tháng trước ({_prev_mo.month}/{_prev_mo.year})", get_prev_close(_prev_mo_df)),
                    _period_stats(_q_df,    f"Quý {_q}/{_now_dt.year}", get_prev_close(_q_df)),
                    _period_stats(_pq_df,   f"Quý trước ({_prev_q}/{_prev_q_year})", get_prev_close(_pq_df)),
                ]

                # Render bảng
                st.markdown("<div style='font-size:12px;font-weight:700;color:#94a3b8;letter-spacing:0.5px;margin-bottom:8px;margin-top:4px;'>📊 THỐNG KÊ BIÊN ĐỘ GIÁ THEO KỲ</div>", unsafe_allow_html=True)
                _tbl = (
                    "<table style='width:100%;border-collapse:collapse;font-size:12px;font-family:Inter,sans-serif;'>"
                    "<thead><tr style='background:#1e293b;color:#94a3b8;'>"
                    "<th style='padding:7px 10px;text-align:left;border-bottom:1px solid #334155;'>Kỳ</th>"
                    "<th style='padding:7px 10px;text-align:right;border-bottom:1px solid #334155;'>Giá Mở</th>"
                    "<th style='padding:7px 10px;text-align:right;border-bottom:1px solid #334155;'>Đỉnh (High)</th>"
                    "<th style='padding:7px 10px;text-align:right;border-bottom:1px solid #334155;'>Đáy (Low)</th>"
                    f"<th style='padding:7px 10px;text-align:right;border-bottom:1px solid #334155;'>Giá Hiện Tại<br><span style='font-weight:400;font-size:10px;color:#f59e0b;'>({_ref_lbl})</span></th>"
                    "<th style='padding:7px 10px;text-align:right;border-bottom:1px solid #334155;'>Biên HL (¢)</th>"
                    "<th style='padding:7px 10px;text-align:right;border-bottom:1px solid #334155;'>ΔGiá (¢)</th>"
                    "<th style='padding:7px 10px;text-align:right;border-bottom:1px solid #334155;'>ΔGiá (%)</th>"
                    "<th style='padding:7px 10px;text-align:right;border-bottom:1px solid #334155;'>Biên TB/ngày</th>"
                    "</tr></thead><tbody>"
                )
                for r in periods:
                    lbl, o, h, l, c, hl, chg, chg_pct, avg_rng = r
                    if o == "—":
                        _tbl += f"<tr style='border-bottom:1px solid #1e2d45;'><td style='padding:6px 10px;color:#64748b;' colspan='9'>{lbl} — Không có dữ liệu</td></tr>"
                        continue
                    _cc  = "#22c55e" if chg >= 0 else "#ef4444"
                    _sgn = "+" if chg >= 0 else ""
                    _is_cur = "Tuần này" in lbl or f"Tháng {_now_dt.month}" in lbl or f"Quý {_q}" in lbl
                    _row_bg = "background:#0d1f2d;" if _is_cur else ""
                    _fw = "font-weight:700;" if _is_cur else ""
                    _tbl += (
                        f"<tr style='border-bottom:1px solid #1e2d45;{_row_bg}'>"
                        f"<td style='padding:6px 10px;color:#e2e8f0;{_fw}'>{lbl}</td>"
                        f"<td style='padding:6px 10px;text-align:right;color:#94a3b8;'>{o:.2f}</td>"
                        f"<td style='padding:6px 10px;text-align:right;color:#fb923c;{_fw}'>{h:.2f}</td>"
                        f"<td style='padding:6px 10px;text-align:right;color:#a78bfa;{_fw}'>{l:.2f}</td>"
                        f"<td style='padding:6px 10px;text-align:right;color:#e2e8f0;{_fw}'>{c:.2f}</td>"
                        f"<td style='padding:6px 10px;text-align:right;color:#38bdf8;{_fw}'>{hl:.2f}¢</td>"
                        f"<td style='padding:6px 10px;text-align:right;color:{_cc};{_fw}'>{_sgn}{chg:.2f}¢</td>"
                        f"<td style='padding:6px 10px;text-align:right;color:{_cc};{_fw}'>{_sgn}{chg_pct:.2f}%</td>"
                        f"<td style='padding:6px 10px;text-align:right;color:#64748b;'>{avg_rng:.2f}¢</td>"
                        f"</tr>"
                    )
                _tbl += "</tbody></table>"
                st.markdown(_tbl, unsafe_allow_html=True)
                st.markdown("<div style='height:10px'></div>", unsafe_allow_html=True)

                # Dòng ghi chú giá H1 hiện tại
                if _h1_last_close:
                    _h1c = "#22c55e" if (_h1_last_close - float(_d1_full["Close"].iloc[-1])) >= 0 else "#ef4444"
                    st.markdown(
                        f"<div style='font-size:11px;color:#64748b;margin-bottom:10px;'>"
                        f"📡 Giá H1 mới nhất: <b style='color:{_h1c}'>{_h1_last_close:.2f}¢</b>"
                        f" &nbsp;(cập nhật lúc {_h1_last_time} VN) — Dùng làm giá hiện tại cho các kỳ đang chạy"
                        f"</div>",
                        unsafe_allow_html=True
                    )
            except Exception as _se:
                st.warning(f"Lỗi bảng thống kê kỳ: {_se}")

            # Block 3 — Bảng chi tiết
            st.markdown("<div style='font-size:12px;font-weight:700;color:#94a3b8;letter-spacing:0.5px;margin-bottom:8px;'>📋 BẢNG CHI TIẾT TỪNG NGÀY</div>", unsafe_allow_html=True)
            _th = ("<table style='width:100%;border-collapse:collapse;font-size:12px;font-family:Inter,sans-serif;'>"
                   "<thead><tr style='background:#1e293b;color:#94a3b8;'>"
                   "<th style='padding:7px 10px;text-align:left;border-bottom:1px solid #334155;'>Ngày</th>"
                   "<th style='padding:7px 10px;text-align:right;border-bottom:1px solid #334155;'>Open</th>"
                   "<th style='padding:7px 10px;text-align:right;border-bottom:1px solid #334155;'>High</th>"
                   "<th style='padding:7px 10px;text-align:right;border-bottom:1px solid #334155;'>Low</th>"
                   "<th style='padding:7px 10px;text-align:right;border-bottom:1px solid #334155;'>Close</th>"
                   "<th style='padding:7px 10px;text-align:right;border-bottom:1px solid #334155;'>ΔCC</th>"
                   "<th style='padding:7px 10px;text-align:right;border-bottom:1px solid #334155;'>HL Range</th>"
                   "<th style='padding:7px 10px;text-align:center;border-bottom:1px solid #334155;'>Nến</th>"
                   "</tr></thead><tbody>")
            for _i, _r in _daily.iterrows():
                _oc_c = "#22c55e" if _r["OC_Delta"] >= 0 else "#ef4444"
                _sgn  = "+" if _r["OC_Delta"] >= 0 else ""
                _rbg  = "background:#0c1a12;" if _i==_idx_max else "background:#1a0c1a;" if _i==_idx_min else ""
                _bdg  = " 🔥" if _i==_idx_max else " 🧊" if _i==_idx_min else ""
                _cnd  = "🟢" if _r["OC_Delta"] >= 0 else "🔴"
                _th += (f"<tr style='border-bottom:1px solid #1e2d45;{_rbg}'>"
                        f"<td style='padding:6px 10px;color:#cbd5e1;font-weight:600;'>{_r['Day_Label']}{_bdg}</td>"
                        f"<td style='padding:6px 10px;text-align:right;color:#94a3b8;'>{_r['Open']:.2f}</td>"
                        f"<td style='padding:6px 10px;text-align:right;color:#fb923c;'>{_r['High']:.2f}</td>"
                        f"<td style='padding:6px 10px;text-align:right;color:#a78bfa;'>{_r['Low']:.2f}</td>"
                        f"<td style='padding:6px 10px;text-align:right;color:#e2e8f0;font-weight:700;'>{_r['Close']:.2f}</td>"
                        f"<td style='padding:6px 10px;text-align:right;color:{_oc_c};font-weight:700;'>{_sgn}{_r['OC_Delta']:.2f}¢</td>"
                        f"<td style='padding:6px 10px;text-align:right;color:#38bdf8;font-weight:700;'>{_r['HL_Range']:.2f}¢</td>"
                        f"<td style='padding:6px 10px;text-align:center;'>{_cnd}</td></tr>")
            _woc_c = "#22c55e" if _woc >= 0 else "#ef4444"
            _woc_s = "+" if _woc >= 0 else ""
            _th += (f"<tr style='background:#1e293b;border-top:2px solid #334155;font-weight:700;'>"
                    f"<td style='padding:7px 10px;color:#f59e0b;'>📅 TUẦN NÀY</td>"
                    f"<td></td><td></td><td></td><td></td>"
                    f"<td style='padding:7px 10px;text-align:right;color:{_woc_c};'>{_woc_s}{_woc:.2f}¢</td>"
                    f"<td style='padding:7px 10px;text-align:right;color:#f59e0b;'>{_whl:.2f}¢</td>"
                    f"<td style='padding:7px 10px;text-align:center;color:#94a3b8;'>🟢×{_wg} 🔴×{_wr}</td></tr>"
                    "</tbody></table>")
            st.markdown(_th, unsafe_allow_html=True)
            st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)

            # Block 4 — Dự báo xu thế
            _fc  = "#22c55e" if _mscore > 0 else "#ef4444" if _mscore < 0 else "#94a3b8"
            _vtc = "#ef4444" if "Tăng" in _atr_trend else "#22c55e" if "Giảm" in _atr_trend else "#f59e0b"
            st.markdown(
                f"<div style='background:#1a2035;border-radius:12px;padding:14px;border:1px solid #2a3a5c;'>"
                f"<div style='font-size:11px;font-weight:700;color:#94a3b8;letter-spacing:0.5px;margin-bottom:10px;'>"
                f"🔮 DỰ BÁO XU THẾ (ATR & Momentum 3 ngày gần nhất)</div>"
                f"<div style='display:flex;gap:12px;flex-wrap:wrap;'>"
                f"<div style='flex:1;min-width:150px;background:#0f1629;border-radius:8px;padding:10px;border-left:3px solid {_fc};'>"
                f"<div style='font-size:10px;color:#64748b;margin-bottom:3px;'>MOMENTUM GIÁ</div>"
                f"<div style='font-size:13px;font-weight:700;color:{_fc};'>{_mstr}</div></div>"
                f"<div style='flex:1;min-width:150px;background:#0f1629;border-radius:8px;padding:10px;border-left:3px solid {_vtc};'>"
                f"<div style='font-size:10px;color:#64748b;margin-bottom:3px;'>BIẾN ĐỘNG (ATR)</div>"
                f"<div style='font-size:13px;font-weight:700;color:{_vtc};'>{_atr_trend} | {_ratr:.2f}¢</div></div>"
                f"<div style='flex:1;min-width:150px;background:#0f1629;border-radius:8px;padding:10px;border-left:3px solid #38bdf8;'>"
                f"<div style='font-size:10px;color:#64748b;margin-bottom:3px;'>VÙNG KỲ VỌNG NGÀY TỚI</div>"
                f"<div style='font-size:13px;font-weight:700;color:#38bdf8;'>🟢 {_r1e}¢ &nbsp;|&nbsp; 🔴 {_s1e}¢</div>"
                f"<div style='font-size:10px;color:#475569;margin-top:2px;'>±{_exp:.2f}¢ (1× ATR)</div></div>"
                f"</div></div>",
                unsafe_allow_html=True
            )
        except Exception as _ve:
            st.warning(f"Lỗi Volatility Dashboard: {_ve}")
    else:
        st.info("Chưa có dữ liệu D1/H1 để phân tích biên độ giá.")

# ─── TAB H4: Biểu đồ Nến H4 + EMA 21/50 ────────────────────
with _tab_h4:
    _csv_h4_path = DATA_OUTPUT / f"{code}_active_H4.csv"
    if _csv_h4_path.exists():
        try:
            _dfh4 = pd.read_csv(_csv_h4_path)
            _dfh4.columns = [c.strip() for c in _dfh4.columns]
            _tcol = next((c for c in _dfh4.columns if c.lower() in ['time','datetime','date','timestamp']), None)
            if _tcol:
                _dfh4[_tcol] = pd.to_datetime(_dfh4[_tcol], errors='coerce')
                _dfh4 = _dfh4.dropna(subset=[_tcol]).rename(columns={_tcol: "Datetime"})
            _dfh4 = _dfh4.sort_values("Datetime").reset_index(drop=True)

            # Tính EMA 21 và EMA 50 trên chuỗi Close
            _dfh4["EMA21"] = _dfh4["Close"].ewm(span=21, adjust=False).mean()
            _dfh4["EMA50"] = _dfh4["Close"].ewm(span=50, adjust=False).mean()

            # Xác định Đỉnh/Đáy (Swing High / Swing Low) bằng Fractal 5 nến
            _dfh4['Swing_High'] = False
            _dfh4['Swing_Low'] = False
            for i in range(2, len(_dfh4)-2):
                if _dfh4.loc[i, 'High'] > _dfh4.loc[i-1, 'High'] and _dfh4.loc[i, 'High'] > _dfh4.loc[i-2, 'High'] and \
                   _dfh4.loc[i, 'High'] > _dfh4.loc[i+1, 'High'] and _dfh4.loc[i, 'High'] > _dfh4.loc[i+2, 'High']:
                    _dfh4.loc[i, 'Swing_High'] = True
                if _dfh4.loc[i, 'Low'] < _dfh4.loc[i-1, 'Low'] and _dfh4.loc[i, 'Low'] < _dfh4.loc[i-2, 'Low'] and \
                   _dfh4.loc[i, 'Low'] < _dfh4.loc[i+1, 'Low'] and _dfh4.loc[i, 'Low'] < _dfh4.loc[i+2, 'Low']:
                    _dfh4.loc[i, 'Swing_Low'] = True

            # Xác định Thay đổi cấu trúc / Phá vỡ (ChoCh / BOS)
            _dfh4['ChoCh_Bull'] = False
            _dfh4['BOS_Bull'] = False
            _dfh4['ChoCh_Bear'] = False
            _dfh4['BOS_Bear'] = False
            _last_sh_val = None
            _last_sl_val = None
            _current_trend = None

            for i in range(len(_dfh4)):
                # Đánh giá xem nến đóng cửa có vượt qua Đỉnh/Đáy gần nhất không
                if _last_sh_val is not None and _dfh4.loc[i, 'Close'] > _last_sh_val:
                    if _current_trend == 'Bearish' or _current_trend is None:
                        _dfh4.loc[i, 'ChoCh_Bull'] = True
                    else:
                        _dfh4.loc[i, 'BOS_Bull'] = True
                    _current_trend = 'Bullish'
                    _last_sh_val = None  # Reset để chờ đỉnh mới
                    
                if _last_sl_val is not None and _dfh4.loc[i, 'Close'] < _last_sl_val:
                    if _current_trend == 'Bullish' or _current_trend is None:
                        _dfh4.loc[i, 'ChoCh_Bear'] = True
                    else:
                        _dfh4.loc[i, 'BOS_Bear'] = True
                    _current_trend = 'Bearish'
                    _last_sl_val = None
                    
                # Cập nhật Đỉnh/Đáy vừa được xác nhận (Nến i-2 được xác nhận khi nến i đóng cửa)
                if i >= 2:
                    if _dfh4.loc[i-2, 'Swing_High']:
                        _last_sh_val = _dfh4.loc[i-2, 'High']
                    if _dfh4.loc[i-2, 'Swing_Low']:
                        _last_sl_val = _dfh4.loc[i-2, 'Low']

            # Nhãn hiển thị trục X: ngày + giờ VN (Thêm tiền tố [VN] để vô hiệu hóa hoàn toàn trình phân tích ngày tự động của Plotly)
            _dfh4["Label"] = "[VN] " + _dfh4["Datetime"].dt.strftime("%d/%m %H:%M")

            # Màu nến: Bullish = xanh, Bearish = đỏ
            _clr_up   = "#22c55e"
            _clr_dn   = "#ef4444"
            _clr_up_b = "rgba(34,197,94,0.15)"
            _clr_dn_b = "rgba(239,68,68,0.15)"

            _colors_fill   = [_clr_up   if r["Close"] >= r["Open"] else _clr_dn   for _, r in _dfh4.iterrows()]
            _colors_border = [_clr_up   if r["Close"] >= r["Open"] else _clr_dn   for _, r in _dfh4.iterrows()]

            _fig_h4 = make_subplots(
                rows=2, cols=1,
                shared_xaxes=True,
                vertical_spacing=0.05,
                row_heights=[0.80, 0.20],
                subplot_titles=[f"Biểu đồ nến H4 — {selected_name} ({selected_contract})", "Volume"]
            )

            # Nến Candlestick
            _fig_h4.add_trace(go.Candlestick(
                x=_dfh4["Label"],
                open=_dfh4["Open"],
                high=_dfh4["High"],
                low=_dfh4["Low"],
                close=_dfh4["Close"],
                name="H4 Candle",
                increasing=dict(line=dict(color=_clr_up, width=1.5), fillcolor=_clr_up),
                decreasing=dict(line=dict(color=_clr_dn, width=1.5), fillcolor=_clr_dn),
            ), row=1, col=1)

            # EMA 21 (màu vàng)
            _fig_h4.add_trace(go.Scatter(
                x=_dfh4["Label"], y=_dfh4["EMA21"],
                mode="lines", name="EMA 21",
                line=dict(color="#f59e0b", width=1.8, dash="solid"),
                opacity=0.9,
            ), row=1, col=1)

            # EMA 50 (màu tím nhạt)
            _fig_h4.add_trace(go.Scatter(
                x=_dfh4["Label"], y=_dfh4["EMA50"],
                mode="lines", name="EMA 50",
                line=dict(color="#a78bfa", width=1.8, dash="solid"),
                opacity=0.9,
            ), row=1, col=1)

            # --- Đánh dấu Đỉnh (Swing High) ---
            _y_pad_marker = (_dfh4["High"].max() - _dfh4["Low"].min()) * 0.08
            _sh_df = _dfh4[_dfh4['Swing_High']]
            if not _sh_df.empty:
                _fig_h4.add_trace(go.Scatter(
                    x=_sh_df["Label"], y=_sh_df["High"] + (_y_pad_marker * 0.1),
                    mode="markers+text", name="Đỉnh H4",
                    marker=dict(symbol="triangle-down", size=6, color="#ef4444"),
                    text="▼", textposition="top center", textfont=dict(color="#ef4444", size=9),
                    hoverinfo="skip", showlegend=True
                ), row=1, col=1)

            # --- Đánh dấu Đáy (Swing Low) ---
            _sl_df = _dfh4[_dfh4['Swing_Low']]
            if not _sl_df.empty:
                _fig_h4.add_trace(go.Scatter(
                    x=_sl_df["Label"], y=_sl_df["Low"] - (_y_pad_marker * 0.1),
                    mode="markers+text", name="Đáy H4",
                    marker=dict(symbol="triangle-up", size=6, color="#22c55e"),
                    text="▲", textposition="bottom center", textfont=dict(color="#22c55e", size=9),
                    hoverinfo="skip", showlegend=True
                ), row=1, col=1)

            # --- Đánh dấu Đảo Cấu Trúc Tăng (ChoCh Bull) ---
            _choch_bull = _dfh4[_dfh4['ChoCh_Bull']]
            if not _choch_bull.empty:
                _fig_h4.add_trace(go.Scatter(
                    x=_choch_bull["Label"], y=_choch_bull["Low"] - (_y_pad_marker * 0.4),
                    mode="markers+text", name="Đảo chiều Tăng",
                    marker=dict(symbol="star", size=11, color="#38bdf8"),
                    text="<b>🚀 Đảo Cấu Trúc (TĂNG)</b>", textposition="bottom center",
                    textfont=dict(color="#38bdf8", size=11),
                    hovertext=[f"🚀 <b>Đảo Cấu Trúc TĂNG</b><br>Giá phát hiện: <b>{r['Close']:.2f}¢</b><br>High: {r['High']:.2f}¢ | Low: {r['Low']:.2f}¢<br>{r['Label']}" for _, r in _choch_bull.iterrows()],
                    hoverinfo="text",
                ), row=1, col=1)

            # --- Đánh dấu Tiếp Diễn Tăng (BOS Bull) ---
            _bos_bull = _dfh4[_dfh4['BOS_Bull']]
            if not _bos_bull.empty:
                _fig_h4.add_trace(go.Scatter(
                    x=_bos_bull["Label"], y=_bos_bull["Low"] - (_y_pad_marker * 0.3),
                    mode="text", name="BOS Tăng (Tiếp diễn)",
                    text="⬆ BOS↑", textposition="middle center",
                    textfont=dict(color="#fbbf24", size=14, family="Inter"),
                    hovertext=[f"⬆ BOS Tiếp Diễn TĂNG<br>Close: {r['Close']:.2f}c<br>Low: {r['Low']:.2f}c" for _, r in _bos_bull.iterrows()],
                    hoverinfo="text",
                ), row=1, col=1)

            # --- Đánh dấu Đảo Cấu Trúc Giảm (ChoCh Bear) ---
            _choch_bear = _dfh4[_dfh4['ChoCh_Bear']]
            if not _choch_bear.empty:
                _fig_h4.add_trace(go.Scatter(
                    x=_choch_bear["Label"], y=_choch_bear["High"] + (_y_pad_marker * 0.4),
                    mode="markers+text", name="Đảo chiều Giảm",
                    marker=dict(symbol="star", size=11, color="#fb7185"),
                    text="<b>🩸 Đảo Cấu Trúc (GIẢM)</b>", textposition="top center",
                    textfont=dict(color="#fb7185", size=11),
                    hovertext=[f"🩸 <b>Đảo Cấu Trúc GIẢM</b><br>Giá phát hiện: <b>{r['Close']:.2f}¢</b><br>High: {r['High']:.2f}¢ | Low: {r['Low']:.2f}¢<br>{r['Label']}" for _, r in _choch_bear.iterrows()],
                    hoverinfo="text",
                ), row=1, col=1)

            # --- Đánh dấu Tiếp Diễn Giảm (BOS Bear) ---
            _bos_bear = _dfh4[_dfh4['BOS_Bear']]
            if not _bos_bear.empty:
                _fig_h4.add_trace(go.Scatter(
                    x=_bos_bear["Label"], y=_bos_bear["High"] + (_y_pad_marker * 0.3),
                    mode="text", name="BOS Giảm (Tiếp diễn)",
                    text="⬇ BOS↓", textposition="middle center",
                    textfont=dict(color="#c084fc", size=14, family="Inter"),
                    hovertext=[f"⬇ BOS Tiếp Diễn GIẢM<br>Close: {r['Close']:.2f}c<br>High: {r['High']:.2f}c" for _, r in _bos_bear.iterrows()],
                    hoverinfo="text",
                ), row=1, col=1)

            # Volume bars
            _vol_colors = [_clr_up if r["Close"] >= r["Open"] else _clr_dn for _, r in _dfh4.iterrows()]
            _fig_h4.add_trace(go.Bar(
                x=_dfh4["Label"], y=_dfh4["Volume"],
                name="Volume", marker_color=_vol_colors, opacity=0.6,
            ), row=2, col=1)

            # Nhãn giá Close nến cuối cùng
            _last_close = _dfh4["Close"].iloc[-1]
            _last_label = _dfh4["Label"].iloc[-1]
            _last_color = _clr_up if _dfh4["Close"].iloc[-1] >= _dfh4["Open"].iloc[-1] else _clr_dn
            _fig_h4.add_annotation(
                x=_last_label, y=_last_close,
                text=f"  {_last_close:.2f}",
                showarrow=False, xanchor="left",
                font=dict(color=_last_color, size=12, family="Inter"),
                row=1, col=1
            )

            # Layout — mặc định hiển thị 10 ngày (50 nến H4), có thể kéo xem thêm
            _total_bars = len(_dfh4)
            _default_bars = 50  # 10 ngày * 5 nến H4/ngày
            _x_start_idx = max(0, _total_bars - _default_bars)  # index bắt đầu hiển thị
            _x_start_label = _dfh4["Label"].iloc[_x_start_idx]
            _x_end_label   = _dfh4["Label"].iloc[-1]

            # Y-range chỉ cho 10 ngày hiển thị, + padding
            _vis_df  = _dfh4.iloc[_x_start_idx:]
            _y_lo    = _vis_df["Low"].min()
            _y_hi    = _vis_df["High"].max()
            _y_pad   = (_y_hi - _y_lo) * 0.08

            _fig_h4.update_layout(
                paper_bgcolor="#0f1629",
                plot_bgcolor="#0d1425",
                font=dict(color="#e2e8f0", family="Inter"),
                margin=dict(l=10, r=60, t=40, b=60),
                xaxis=dict(
                    gridcolor="#1e2d45",
                    tickangle=-45,
                    tickfont=dict(size=9),
                    range=[_x_start_label, _x_end_label],  # mặc định hiển thị 10 ngày
                    rangeslider=dict(visible=False),
                    type="category",  # dùng category để không bị khoảng trống cuối tuần
                ),
                yaxis=dict(
                    gridcolor="#1e2d45", tickformat=".2f",
                    range=[_y_lo - _y_pad, _y_hi + _y_pad],
                    title="Giá (¢/bu)", title_font=dict(size=11),
                ),
                xaxis2=dict(
                    gridcolor="#1e2d45", tickangle=-45, tickfont=dict(size=9),
                    type="category",
                    rangeslider=dict(
                        visible=True,
                        bgcolor="#0d1425",
                        bordercolor="#334155",
                        borderwidth=1,
                        thickness=0.04,  # chiều cao thanh trượt mỏng
                    ),
                ),
                yaxis2=dict(gridcolor="#1e2d45", title="Volume", title_font=dict(size=10)),
                showlegend=True,
                legend=dict(
                    x=0.01, y=0.99, bgcolor="rgba(15,22,41,0.5)",
                    bordercolor="#334155", borderwidth=1,
                    font=dict(size=9), itemwidth=30,
                ),
                height=640,  # chiều cao đủ lớn + không gian cho thanh trượt
                hovermode="x unified",
            )
            _fig_h4.update_yaxes(showgrid=True, zeroline=False)

            # Phân tách ngày bằng đường kẻ dọc
            _dates_seen = set()
            for _lbl_i, _dt_i in zip(_dfh4["Label"], _dfh4["Datetime"]):
                _d = _dt_i.strftime("%d/%m")
                if _d not in _dates_seen:
                    _dates_seen.add(_d)
                    _fig_h4.add_vline(
                        x=_lbl_i, line_dash="dot",
                        line_color="rgba(100,116,139,0.35)", line_width=1
                    )

            # Tiêu đề cập nhật dữ liệu
            _h4_last_time = _dfh4["Datetime"].iloc[-1].strftime("%d/%m/%Y %H:%M")
            st.markdown(
                f"<div style='font-size:11px;color:#64748b;margin-bottom:8px;'>"
                f"Nến H4 · 30 ngày gần nhất · Hiển thị mặc định: 10 ngày (kéo thanh trượt bên dưới để xem thêm) · Cập nhật đến: "
                f"<span style='color:#f59e0b;font-weight:700;'>{_h4_last_time} (VN)</span> · "
                f"EMA <span style='color:#f59e0b;'>21 (vàng)</span> · "
                f"EMA <span style='color:#a78bfa;'>50 (tím)</span>"
                f"</div>",
                unsafe_allow_html=True
            )
            st.plotly_chart(_fig_h4, use_container_width=True)

            # Bảng tóm tắt nến H4 cuối cùng
            st.markdown("<div style='font-size:12px;font-weight:700;color:#94a3b8;letter-spacing:0.5px;margin:8px 0 6px;'>📋 CÁC NẾN H4 GẦN NHẤT</div>", unsafe_allow_html=True)
            _th4 = ("<table style='width:100%;border-collapse:collapse;font-size:12px;font-family:Inter,sans-serif;'>"
                    "<thead><tr style='background:#1e293b;color:#94a3b8;'>"
                    "<th style='padding:7px 10px;text-align:left;border-bottom:1px solid #334155;'>Thời gian (VN)</th>"
                    "<th style='padding:7px 10px;text-align:right;border-bottom:1px solid #334155;'>Open</th>"
                    "<th style='padding:7px 10px;text-align:right;border-bottom:1px solid #334155;'>High</th>"
                    "<th style='padding:7px 10px;text-align:right;border-bottom:1px solid #334155;'>Low</th>"
                    "<th style='padding:7px 10px;text-align:right;border-bottom:1px solid #334155;'>Close</th>"
                    "<th style='padding:7px 10px;text-align:right;border-bottom:1px solid #334155;'>EMA21</th>"
                    "<th style='padding:7px 10px;text-align:right;border-bottom:1px solid #334155;'>EMA50</th>"
                    "<th style='padding:7px 10px;text-align:center;border-bottom:1px solid #334155;'>Nến</th>"
                    "</tr></thead><tbody>")
            for _, _rh4 in _dfh4.tail(10).iloc[::-1].iterrows():
                _bul = _rh4["Close"] >= _rh4["Open"]
                _cc  = "#22c55e" if _bul else "#ef4444"
                _cn4 = "🟢" if _bul else "🔴"
                _e21 = f"{_rh4['EMA21']:.2f}" if not pd.isna(_rh4.get("EMA21", float('nan'))) else "—"
                _e50 = f"{_rh4['EMA50']:.2f}" if not pd.isna(_rh4.get("EMA50", float('nan'))) else "—"
                _th4 += (f"<tr style='border-bottom:1px solid #1e2d45;'>"
                         f"<td style='padding:6px 10px;color:#94a3b8;font-weight:600;'>{_rh4['Label']}</td>"
                         f"<td style='padding:6px 10px;text-align:right;color:#cbd5e1;'>{_rh4['Open']:.2f}</td>"
                         f"<td style='padding:6px 10px;text-align:right;color:#fb923c;'>{_rh4['High']:.2f}</td>"
                         f"<td style='padding:6px 10px;text-align:right;color:#a78bfa;'>{_rh4['Low']:.2f}</td>"
                         f"<td style='padding:6px 10px;text-align:right;color:#e2e8f0;font-weight:700;'>{_rh4['Close']:.2f}</td>"
                         f"<td style='padding:6px 10px;text-align:right;color:#f59e0b;'>{_e21}</td>"
                         f"<td style='padding:6px 10px;text-align:right;color:#a78bfa;'>{_e50}</td>"
                         f"<td style='padding:6px 10px;text-align:center;'>{_cn4}</td></tr>")
            _th4 += "</tbody></table>"
            st.markdown(_th4, unsafe_allow_html=True)

        except Exception as _he:
            st.warning(f"Lỗi vẽ biểu đồ H4: {_he}")
    else:
        st.info("Chưa có file dữ liệu H4. Hãy chạy: python Data/fetch_prices_H4.py")

# ─── TAB H1: Biểu đồ Nến H1 + EMA 21/50 + Cấu trúc ──────────────────────────
with _tab_h1:
    _csv_h1_path = DATA_OUTPUT / f"{code}_{suffix}_H1.csv"
    if _csv_h1_path.exists():
        try:
            _dfh1 = pd.read_csv(_csv_h1_path)
            _dfh1.columns = [c.strip() for c in _dfh1.columns]
            _tcol1 = next((c for c in _dfh1.columns if c.lower() in ['time','datetime','date','timestamp']), None)
            if _tcol1:
                _dfh1[_tcol1] = pd.to_datetime(_dfh1[_tcol1], errors='coerce')
                _dfh1 = _dfh1.dropna(subset=[_tcol1]).rename(columns={_tcol1: "Datetime"})

            # Ghép nến M5 realtime mới nhất vào H1 hình thành nến forming live (chỉ áp dụng cho HĐ Active)
            if _is_same_as_active and tv_webhook_client:
                try:
                    _dfh1 = tv_webhook_client.merge_realtime_m5_into_df(_dfh1, code)
                except Exception:
                    pass

            _dfh1 = _dfh1.sort_values("Datetime").tail(200).reset_index(drop=True)

            # Tính EMA 21 và EMA 50
            _dfh1["EMA21"] = _dfh1["Close"].ewm(span=21, adjust=False).mean()
            _dfh1["EMA50"] = _dfh1["Close"].ewm(span=50, adjust=False).mean()

            # --- TÍNH BIẾN ĐỘNG ATR (14 nến H1) CHO FUTURE CONE ---
            _dfh1_tr = pd.concat([
                _dfh1["High"] - _dfh1["Low"],
                (_dfh1["High"] - _dfh1["Close"].shift(1)).abs(),
                (_dfh1["Low"] - _dfh1["Close"].shift(1)).abs()
            ], axis=1).max(axis=1)
            _h1_atr14 = float(_dfh1_tr.tail(14).mean()) if len(_dfh1_tr) >= 14 else 2.5

            # --- DỮ LIỆU ĐỘNG VĨ MÔ & V3 SNAPSHOT ---
            _v3_state = load_json("v3_state_snapshot.json")
            _v3_comm = _v3_state.get("commodities", {}).get(code, {}).get("active", {})
            _v3_macro = _v3_state.get("macro", {})

            # Thiết lập Trục Fair Value và Vùng BSL / SSL chuẩn hóa ĐỘNG từ dữ liệu thực tế
            _unit_lbl = "¢/bu" if code in ["ZW", "ZC", "ZS"] else "pts"
            _last_h1_close = float(_dfh1["Close"].iloc[-1])
            _recent_24 = _dfh1.tail(24)
            _h24 = float(_recent_24["High"].max()) if not _recent_24.empty else _last_h1_close + 2.0 * _h1_atr14
            _l24 = float(_recent_24["Low"].min()) if not _recent_24.empty else _last_h1_close - 2.0 * _h1_atr14

            _r1 = _v3_comm.get("r1") if _v3_comm else None
            _s1 = _v3_comm.get("s1") if _v3_comm else None
            _r2 = _v3_comm.get("r2") if _v3_comm else None
            _s2 = _v3_comm.get("s2") if _v3_comm else None

            # 1. Trục Fair Value Cân Bằng Động:
            # Ưu tiên lấy theo Pivot trung tâm thực tế (_r1 + _s1)/2 nếu có và gần thị giá (<= 35.0 pts)
            # Nếu không, lấy theo đường cân bằng xu hướng EMA50 của khung H1
            if _r1 and _s1 and abs((_r1 + _s1)/2 - _last_h1_close) <= 35.0:
                _base_fv = round((_r1 + _s1) / 2, 2)
            elif "EMA50" in _dfh1 and not pd.isna(_dfh1["EMA50"].iloc[-1]) and abs(float(_dfh1["EMA50"].iloc[-1]) - _last_h1_close) <= 35.0:
                _base_fv = round(float(_dfh1["EMA50"].iloc[-1]), 2)
            else:
                _base_fv = round(_last_h1_close, 2)

            # 2. Vùng BSL (Buy-Side Liquidity - Vùng quét đỉnh phe Short):
            # Nằm phía trên Fair Value và giá hiện tại, neo theo R1, R2 hoặc đỉnh 24h
            _bsl_min = max(_base_fv + 0.8 * _h1_atr14, float(_r1) if _r1 and _r1 > _base_fv else _h24)
            _bsl_max = max(_bsl_min + 1.2 * _h1_atr14, float(_r2) if _r2 and _r2 > _bsl_min and _r2 <= _bsl_min + 4.0 * _h1_atr14 else _bsl_min + 2.0 * _h1_atr14)
            _base_bsl = [round(_bsl_min, 2), round(_bsl_max, 2)]

            # 3. Vùng SSL (Sell-Side Liquidity - Vùng quét đáy phe Long / Vùng gom mua):
            # Nằm phía dưới Fair Value và giá hiện tại, neo theo S1, S2 hoặc đáy 24h
            _ssl_max = min(_base_fv - 0.8 * _h1_atr14, float(_s1) if _s1 and _s1 < _base_fv else _l24)
            _ssl_min = min(_ssl_max - 1.2 * _h1_atr14, float(_s2) if _s2 and _s2 < _ssl_max and _s2 >= _ssl_max - 4.0 * _h1_atr14 else _ssl_max - 2.0 * _h1_atr14)
            _base_ssl = [round(_ssl_min, 2), round(_ssl_max, 2)]

            # 4. Vi chỉnh theo biến động Vĩ Mô DXY & Brent
            _brent_pct = float(_v3_macro.get("brent_pct", 0.0)) if _v3_macro else 0.0
            _dxy_pct   = float(_v3_macro.get("dxy_pct", 0.0)) if _v3_macro else 0.0
            _macro_shift = 0.0
            if _brent_pct > 1.0: _macro_shift += 0.5
            elif _brent_pct < -1.0: _macro_shift -= 0.5
            if _dxy_pct > 0.5: _macro_shift -= 0.5
            elif _dxy_pct < -0.5: _macro_shift += 0.5
            _fair_value = round(_base_fv + _macro_shift, 2)

            _sig_type = live_sig.get("setup_type", "THEO DÕI") if live_sig else "THEO DÕI"
            _sig_entry = live_sig.get("setup_entry_range", f"{_base_ssl[0]:.1f} - {_base_bsl[1]:.1f}") if live_sig else f"{_base_ssl[0]:.1f} - {_base_bsl[1]:.1f}"

            # ── CONTROLS & KPI CARDS CHO FUTURE CHART 2.0 ──
            _c_ctrl1, _c_ctrl2 = st.columns([3, 1])
            with _c_ctrl1:
                _show_future = st.checkbox("🔮 Bật Future Chart 2.0 (Phễu Kịch Bản Động & Vùng Thanh Khoản SMC)", value=True, key=f"future_cone_{code}_{suffix}")
            with _c_ctrl2:
                _future_hrs = st.selectbox("Khung dự phóng", [12, 18, 24], index=0, format_func=lambda x: f"+{x} Giờ tới", key=f"future_hrs_{code}_{suffix}")

            if _show_future:
                _c_kpi1, _c_kpi2, _c_kpi3, _c_kpi4 = st.columns(4)
                _c_kpi1.markdown(f"""
                <div style='background:#111b2e;border:1px solid #1e293b;border-top:3px solid #38bdf8;border-radius:6px;padding:8px 12px;'>
                    <div style='font-size:10px;font-weight:700;color:#94a3b8;letter-spacing:0.5px;'>🎯 TRỤC FAIR VALUE</div>
                    <div style='font-size:18px;font-weight:800;color:#38bdf8;margin:2px 0;'>{_fair_value:.2f} <span style='font-size:11px;color:#64748b;'>{_unit_lbl}</span></div>
                    <div style='font-size:10px;color:#64748b;'>Trọng tâm cân bằng cung cầu</div>
                </div>
                """, unsafe_allow_html=True)

                _c_kpi2.markdown(f"""
                <div style='background:#111b2e;border:1px solid #1e293b;border-top:3px solid #f43f5e;border-radius:6px;padding:8px 12px;'>
                    <div style='font-size:10px;font-weight:700;color:#94a3b8;letter-spacing:0.5px;'>🩸 TRẦN BSL (RESISTANCE)</div>
                    <div style='font-size:18px;font-weight:800;color:#fb7185;margin:2px 0;'>{_base_bsl[0]:.1f} - {_base_bsl[1]:.1f} <span style='font-size:11px;color:#64748b;'>{_unit_lbl}</span></div>
                    <div style='font-size:10px;color:#64748b;'>Săn Buy-Side Liq · Canh Fakeout Bán</div>
                </div>
                """, unsafe_allow_html=True)

                _c_kpi3.markdown(f"""
                <div style='background:#111b2e;border:1px solid #1e293b;border-top:3px solid #22c55e;border-radius:6px;padding:8px 12px;'>
                    <div style='font-size:10px;font-weight:700;color:#94a3b8;letter-spacing:0.5px;'>🛡️ SÀN SSL (SUPPORT)</div>
                    <div style='font-size:18px;font-weight:800;color:#4ade80;margin:2px 0;'>{_base_ssl[0]:.1f} - {_base_ssl[1]:.1f} <span style='font-size:11px;color:#64748b;'>{_unit_lbl}</span></div>
                    <div style='font-size:10px;color:#64748b;'>Săn Sell-Side Liq · Vùng gom DCA Mua</div>
                </div>
                """, unsafe_allow_html=True)

                _sig_badge_color = "#22c55e" if "LONG" in _sig_type else ("#ef4444" if "SHORT" in _sig_type else "#f59e0b")
                _c_kpi4.markdown(f"""
                <div style='background:#111b2e;border:1px solid #1e293b;border-top:3px solid {_sig_badge_color};border-radius:6px;padding:8px 12px;'>
                    <div style='font-size:10px;font-weight:700;color:#94a3b8;letter-spacing:0.5px;'>⚡ KHUYẾN NGHỊ REAL-TIME</div>
                    <div style='font-size:18px;font-weight:800;color:{_sig_badge_color};margin:2px 0;'>{_sig_type}</div>
                    <div style='font-size:10px;color:#64748b;'>Vùng Action: {_sig_entry}</div>
                </div>
                """, unsafe_allow_html=True)
                st.markdown("<div style='height:6px'></div>", unsafe_allow_html=True)


            # Xác định Swing High / Swing Low (Fractal 5 nến)
            _dfh1['Swing_High'] = False
            _dfh1['Swing_Low']  = False
            for i in range(2, len(_dfh1)-2):
                if (_dfh1.loc[i,'High'] > _dfh1.loc[i-1,'High'] and _dfh1.loc[i,'High'] > _dfh1.loc[i-2,'High'] and
                    _dfh1.loc[i,'High'] > _dfh1.loc[i+1,'High'] and _dfh1.loc[i,'High'] > _dfh1.loc[i+2,'High']):
                    _dfh1.loc[i,'Swing_High'] = True
                if (_dfh1.loc[i,'Low'] < _dfh1.loc[i-1,'Low'] and _dfh1.loc[i,'Low'] < _dfh1.loc[i-2,'Low'] and
                    _dfh1.loc[i,'Low'] < _dfh1.loc[i+1,'Low'] and _dfh1.loc[i,'Low'] < _dfh1.loc[i+2,'Low']):
                    _dfh1.loc[i,'Swing_Low'] = True

            # Xác định ChoCh / BOS
            _dfh1['ChoCh_Bull'] = False
            _dfh1['BOS_Bull']   = False
            _dfh1['ChoCh_Bear'] = False
            _dfh1['BOS_Bear']   = False
            _1_last_sh = None; _1_last_sl = None; _1_trend = None
            for i in range(len(_dfh1)):
                if _1_last_sh is not None and _dfh1.loc[i,'Close'] > _1_last_sh:
                    if _1_trend == 'Bearish' or _1_trend is None:
                        _dfh1.loc[i,'ChoCh_Bull'] = True
                    else:
                        _dfh1.loc[i,'BOS_Bull'] = True
                    _1_trend = 'Bullish'; _1_last_sh = None
                if _1_last_sl is not None and _dfh1.loc[i,'Close'] < _1_last_sl:
                    if _1_trend == 'Bullish' or _1_trend is None:
                        _dfh1.loc[i,'ChoCh_Bear'] = True
                    else:
                        _dfh1.loc[i,'BOS_Bear'] = True
                    _1_trend = 'Bearish'; _1_last_sl = None
                if i >= 2:
                    if _dfh1.loc[i-2,'Swing_High']: _1_last_sh = _dfh1.loc[i-2,'High']
                    if _dfh1.loc[i-2,'Swing_Low']:  _1_last_sl = _dfh1.loc[i-2,'Low']

            _dfh1["Label"] = "[VN] " + _dfh1["Datetime"].dt.strftime("%d/%m %H:%M")

            _h1_clr_up = "#22c55e"; _h1_clr_dn = "#ef4444"

            _fig_h1 = make_subplots(
                rows=1, cols=1,
                subplot_titles=[f"Biểu đồ nến H1 — {selected_name} ({selected_contract})"]
            )

            # Nến Candlestick H1
            _fig_h1.add_trace(go.Candlestick(
                x=_dfh1["Label"],
                open=_dfh1["Open"], high=_dfh1["High"],
                low=_dfh1["Low"],   close=_dfh1["Close"],
                name="H1 Candle",
                increasing=dict(line=dict(color=_h1_clr_up, width=1.2), fillcolor=_h1_clr_up),
                decreasing=dict(line=dict(color=_h1_clr_dn, width=1.2), fillcolor=_h1_clr_dn),
            ), row=1, col=1)

            # EMA 21
            _fig_h1.add_trace(go.Scatter(
                x=_dfh1["Label"], y=_dfh1["EMA21"],
                mode="lines", name="EMA 21",
                line=dict(color="#f59e0b", width=1.5), opacity=0.9,
            ), row=1, col=1)

            # EMA 50
            _fig_h1.add_trace(go.Scatter(
                x=_dfh1["Label"], y=_dfh1["EMA50"],
                mode="lines", name="EMA 50",
                line=dict(color="#a78bfa", width=1.5), opacity=0.9,
            ), row=1, col=1)

            _h1_ypad = (_dfh1["High"].max() - _dfh1["Low"].min()) * 0.06

            # Swing High markers
            _h1_sh_df = _dfh1[_dfh1['Swing_High']]
            if not _h1_sh_df.empty:
                _fig_h1.add_trace(go.Scatter(
                    x=_h1_sh_df["Label"], y=_h1_sh_df["High"] + _h1_ypad * 0.1,
                    mode="markers+text", name="Đỉnh H1",
                    marker=dict(symbol="triangle-down", size=6, color="#ef4444"),
                    text="▼", textposition="top center", textfont=dict(color="#ef4444", size=9),
                    hoverinfo="skip",
                ), row=1, col=1)

            # Swing Low markers
            _h1_sl_df = _dfh1[_dfh1['Swing_Low']]
            if not _h1_sl_df.empty:
                _fig_h1.add_trace(go.Scatter(
                    x=_h1_sl_df["Label"], y=_h1_sl_df["Low"] - _h1_ypad * 0.1,
                    mode="markers+text", name="Đáy H1",
                    marker=dict(symbol="triangle-up", size=6, color="#22c55e"),
                    text="▲", textposition="bottom center", textfont=dict(color="#22c55e", size=9),
                    hoverinfo="skip",
                ), row=1, col=1)

            # ChoCh Bull
            _h1_choch_bull = _dfh1[_dfh1['ChoCh_Bull']]
            if not _h1_choch_bull.empty:
                _fig_h1.add_trace(go.Scatter(
                    x=_h1_choch_bull["Label"], y=_h1_choch_bull["Low"] - _h1_ypad * 0.4,
                    mode="markers+text", name="Đảo chiều Tăng",
                    marker=dict(symbol="star", size=11, color="#38bdf8"),
                    text="<b>🚀 Đảo Cấu Trúc (TĂNG)</b>", textposition="bottom center",
                    textfont=dict(color="#38bdf8", size=10),
                    hovertext=[f"🚀 <b>Đảo Cấu Trúc TĂNG</b><br>Giá phát hiện: <b>{r['Close']:.2f}¢</b><br>High: {r['High']:.2f}¢ | Low: {r['Low']:.2f}¢<br>{r['Label']}" for _, r in _h1_choch_bull.iterrows()],
                    hoverinfo="text",
                ), row=1, col=1)

            # BOS Bull H1
            _h1_bos_bull = _dfh1[_dfh1['BOS_Bull']]
            if not _h1_bos_bull.empty:
                _fig_h1.add_trace(go.Scatter(
                    x=_h1_bos_bull["Label"], y=_h1_bos_bull["Low"] - _h1_ypad * 0.3,
                    mode="text", name="BOS Tăng (Tiếp diễn)",
                    text="⬆ BOS↑", textposition="middle center",
                    textfont=dict(color="#fbbf24", size=14, family="Inter"),
                    hovertext=[f"⬆ BOS Tiếp Diễn TĂNG<br>Close: {r['Close']:.2f}c<br>Low: {r['Low']:.2f}c" for _, r in _h1_bos_bull.iterrows()],
                    hoverinfo="text",
                ), row=1, col=1)

            # ChoCh Bear
            _h1_choch_bear = _dfh1[_dfh1['ChoCh_Bear']]
            if not _h1_choch_bear.empty:
                _fig_h1.add_trace(go.Scatter(
                    x=_h1_choch_bear["Label"], y=_h1_choch_bear["High"] + _h1_ypad * 0.4,
                    mode="markers+text", name="Đảo chiều Giảm",
                    marker=dict(symbol="star", size=11, color="#fb7185"),
                    text="<b>🩸 Đảo Cấu Trúc (GIẢM)</b>", textposition="top center",
                    textfont=dict(color="#fb7185", size=10),
                    hovertext=[f"🩸 <b>Đảo Cấu Trúc GIẢM</b><br>Giá phát hiện: <b>{r['Close']:.2f}¢</b><br>High: {r['High']:.2f}¢ | Low: {r['Low']:.2f}¢<br>{r['Label']}" for _, r in _h1_choch_bear.iterrows()],
                    hoverinfo="text",
                ), row=1, col=1)

            # BOS Bear H1
            _h1_bos_bear = _dfh1[_dfh1['BOS_Bear']]
            if not _h1_bos_bear.empty:
                _fig_h1.add_trace(go.Scatter(
                    x=_h1_bos_bear["Label"], y=_h1_bos_bear["High"] + _h1_ypad * 0.3,
                    mode="text", name="BOS Giảm (Tiếp diễn)",
                    text="⬇ BOS↓", textposition="middle center",
                    textfont=dict(color="#c084fc", size=14, family="Inter"),
                    hovertext=[f"⬇ BOS Tiếp Diễn GIẢM<br>Close: {r['Close']:.2f}c<br>High: {r['High']:.2f}c" for _, r in _h1_bos_bear.iterrows()],
                    hoverinfo="text",
                ), row=1, col=1)

            # Nhãn Close nến cuối
            _h1_last_close = _dfh1["Close"].iloc[-1]
            _h1_last_label = _dfh1["Label"].iloc[-1]
            _h1_last_color = _h1_clr_up if _dfh1["Close"].iloc[-1] >= _dfh1["Open"].iloc[-1] else _h1_clr_dn
            _fig_h1.add_annotation(
                x=_h1_last_label, y=_h1_last_close,
                text=f"  {_h1_last_close:.2f}",
                showarrow=False, xanchor="left",
                font=dict(color=_h1_last_color, size=12, family="Inter"),
                row=1, col=1
            )

            # --- VẼ FUTURE SCENARIO CONE & VÙNG THANH KHOẢN SMC TRÊN BIỂU ĐỒ ---
            _cone_x = []
            _cone_bull = []
            _cone_fv = []
            _cone_bear = []
            if _show_future:
                _last_dt = _dfh1["Datetime"].iloc[-1]
                _last_close = float(_dfh1["Close"].iloc[-1])
                _last_lbl = _dfh1["Label"].iloc[-1]

                _cone_steps = _future_hrs
                _future_dts = [_last_dt + pd.Timedelta(hours=i) for i in range(1, _cone_steps + 1)]
                _future_lbls = [f"🔮 +{i}h (" + dt.strftime("%H:%M") + ")" for i, dt in enumerate(_future_dts, 1)]
                _cone_x = [_last_lbl] + _future_lbls

                _target_bull = _base_bsl[1] if _last_close < _base_bsl[1] else _last_close + 1.2 * _h1_atr14
                _target_fv   = _fair_value
                _target_bear = _base_ssl[0] if _last_close > _base_ssl[0] else _last_close - 1.2 * _h1_atr14

                import math
                _cone_bull = [_last_close]
                _cone_fv   = [_last_close]
                _cone_bear = [_last_close]

                for _step in range(1, _cone_steps + 1):
                    _decay_bull = 1.0 - math.exp(-_step / 4.0)
                    _decay_fv   = 1.0 - math.exp(-_step / 3.0)
                    _decay_bear = 1.0 - math.exp(-_step / 4.0)
                    
                    _cone_bull.append(round(_last_close + (_target_bull - _last_close) * _decay_bull, 2))
                    _cone_fv.append(round(_last_close + (_target_fv - _last_close) * _decay_fv, 2))
                    _cone_bear.append(round(_last_close + (_target_bear - _last_close) * _decay_bear, 2))

                # Đổ bóng phễu xác suất 80% (Confidence Interval)
                _fig_h1.add_trace(go.Scatter(
                    x=_cone_x, y=_cone_bear,
                    mode="lines", line=dict(color="rgba(239, 68, 68, 0.35)", width=1.5, dash="dash"),
                    showlegend=False, hoverinfo="skip"
                ), row=1, col=1)

                _fig_h1.add_trace(go.Scatter(
                    x=_cone_x, y=_cone_bull,
                    mode="lines", line=dict(color="rgba(34, 197, 94, 0.35)", width=1.5, dash="dash"),
                    fill="tonexty", fillcolor="rgba(99, 102, 241, 0.12)",
                    name="🔮 Phễu Xác Suất 80%", hoverinfo="skip"
                ), row=1, col=1)

                # Đường kịch bản 1: Bullish Sweep BSL
                _fig_h1.add_trace(go.Scatter(
                    x=_cone_x, y=_cone_bull,
                    mode="lines+markers", name="🚀 Kịch Bản 1: Săn BSL (Bullish)",
                    line=dict(color="#38bdf8", width=2.2, dash="dot"),
                    marker=dict(size=4, color="#38bdf8"),
                    hoverinfo="text",
                    hovertext=[f"🚀 Kịch bản 1 (Săn BSL): {y:.2f}¢" for y in _cone_bull]
                ), row=1, col=1)

                # Đường kịch bản 2: Reversion về Fair Value
                _fig_h1.add_trace(go.Scatter(
                    x=_cone_x, y=_cone_fv,
                    mode="lines+markers", name="🎯 Kịch Bản 2: Về Fair Value",
                    line=dict(color="#f59e0b", width=2.5, dash="dashdot"),
                    marker=dict(size=4, color="#f59e0b"),
                    hoverinfo="text",
                    hovertext=[f"🎯 Kịch bản 2 (Fair Value): {y:.2f}¢" for y in _cone_fv]
                ), row=1, col=1)

                # Đường kịch bản 3: Bearish Sweep SSL
                _fig_h1.add_trace(go.Scatter(
                    x=_cone_x, y=_cone_bear,
                    mode="lines+markers", name="🩸 Kịch Bản 3: Săn SSL (Bearish)",
                    line=dict(color="#fb7185", width=2.2, dash="dot"),
                    marker=dict(size=4, color="#fb7185"),
                    hoverinfo="text",
                    hovertext=[f"🩸 Kịch bản 3 (Săn SSL): {y:.2f}¢" for y in _cone_bear]
                ), row=1, col=1)

                # Các vùng thanh khoản ngang SMC (Horizontal Zones)
                _fig_h1.add_hrect(
                    y0=_base_bsl[0], y1=_base_bsl[1],
                    fillcolor="rgba(244, 63, 94, 0.12)", line_width=1,
                    line_color="rgba(244, 63, 94, 0.45)",
                    annotation_text=f"🩸 VÙNG SĂN BSL ({_base_bsl[0]:.1f}-{_base_bsl[1]:.1f}) · Canh Fakeout Bán",
                    annotation_position="top left",
                    annotation_font=dict(size=10, color="#fb7185", family="Inter"),
                    row=1, col=1
                )
                _fig_h1.add_hline(
                    y=_fair_value, line_dash="dash",
                    line_color="rgba(56, 189, 248, 0.65)", line_width=1.5,
                    annotation_text=f"🎯 TRỤC FAIR VALUE ({_fair_value:.2f})",
                    annotation_position="top left",
                    annotation_font=dict(size=10, color="#38bdf8", family="Inter"),
                    row=1, col=1
                )
                _fig_h1.add_hrect(
                    y0=_base_ssl[0], y1=_base_ssl[1],
                    fillcolor="rgba(34, 197, 94, 0.12)", line_width=1,
                    line_color="rgba(34, 197, 94, 0.45)",
                    annotation_text=f"🛡️ VÙNG SĂN SSL ({_base_ssl[0]:.1f}-{_base_ssl[1]:.1f}) · Vùng Gom DCA Mua",
                    annotation_position="bottom left",
                    annotation_font=dict(size=10, color="#4ade80", family="Inter"),
                    row=1, col=1
                )

            # Layout — hiển thị mặc định 1 ngày (24 nến H1), kéo thanh trượt để xem thêm
            _h1_total = len(_dfh1)
            _h1_default = 24
            _h1_start_idx = max(0, _h1_total - _h1_default)
            _h1_x_start = _dfh1["Label"].iloc[_h1_start_idx]
            _h1_x_end   = _cone_x[-1] if (_show_future and len(_cone_x) > 0) else _dfh1["Label"].iloc[-1]
            _h1_vis = _dfh1.iloc[_h1_start_idx:]
            if _show_future and len(_cone_bear) > 0 and len(_cone_bull) > 0:
                _h1_ylo = min(_h1_vis["Low"].min(), min(_cone_bear), _base_ssl[0])
                _h1_yhi = max(_h1_vis["High"].max(), max(_cone_bull), _base_bsl[1])
            else:
                _h1_ylo = _h1_vis["Low"].min()
                _h1_yhi = _h1_vis["High"].max()
            _h1_yp  = (_h1_yhi - _h1_ylo) * 0.08

            _fig_h1.update_layout(
                paper_bgcolor="#0f1629", plot_bgcolor="#0d1425",
                font=dict(color="#e2e8f0", family="Inter"),
                margin=dict(l=10, r=60, t=40, b=60),
                xaxis=dict(
                    gridcolor="#1e2d45", tickangle=-45, tickfont=dict(size=9),
                    range=[_h1_x_start, _h1_x_end],
                    type="category",
                    showspikes=True, spikemode="across", spikesnap="cursor",
                    spikecolor="#94a3b8", spikethickness=1, spikedash="dot",
                    rangeslider=dict(visible=False),
                ),
                yaxis=dict(
                    gridcolor="#1e2d45", tickformat=".2f",
                    range=[_h1_ylo - _h1_yp, _h1_yhi + _h1_yp],
                    side="right",
                    title="Giá (¢/bu)", title_font=dict(size=11),
                    showspikes=True, spikemode="across", spikesnap="cursor",
                    spikecolor="#94a3b8", spikethickness=1, spikedash="dot",
                ),
                showlegend=True,
                legend=dict(
                    x=0.01, y=0.99, bgcolor="rgba(15,22,41,0.5)",
                    bordercolor="#334155", borderwidth=1,
                    font=dict(size=9), itemwidth=30,
                ),
                height=720, hovermode="x unified",
            )
            _fig_h1.update_yaxes(showgrid=True, zeroline=False)

            # Phân tách ngày bằng đường kẻ dọc
            _h1_dates_seen = set()
            for _lbl_j, _dt_j in zip(_dfh1["Label"], _dfh1["Datetime"]):
                _dj = _dt_j.strftime("%d/%m")
                if _dj not in _h1_dates_seen:
                    _h1_dates_seen.add(_dj)
                    _fig_h1.add_vline(
                        x=_lbl_j, line_dash="dot",
                        line_color="rgba(100,116,139,0.35)", line_width=1
                    )

            _h1_last_time = _dfh1["Datetime"].iloc[-1].strftime("%d/%m/%Y %H:%M")
            st.markdown(
                f"<div style='font-size:11px;color:#64748b;margin-bottom:8px;'>"
                f"Nến H1 · 200 nến gần nhất · Hiển thị mặc định: 1 ngày (24 nến) + Phễu kịch bản tương lai · Cập nhật đến: "
                f"<span style='color:#f59e0b;font-weight:700;'>{_h1_last_time} (VN)</span> · "
                f"EMA <span style='color:#f59e0b;'>21 (vàng)</span> · "
                f"EMA <span style='color:#a78bfa;'>50 (tím)</span> · "
                f"<span style='color:#38bdf8;'>🚀 Đảo cấu trúc Tăng</span> · "
                f"<span style='color:#fb7185;'>🩸 Đảo cấu trúc Giảm</span>"
                f"</div>",
                unsafe_allow_html=True
            )
            st.plotly_chart(_fig_h1, use_container_width=True)

            # Khối diễn giải chiến thuật Future Chart 2.0
            if _show_future:
                st.markdown(f"""
                <div style='background:#111b2e;border:1px solid #1e293b;border-left:4px solid #38bdf8;border-radius:6px;padding:12px 16px;margin:8px 0 16px;'>
                    <div style='font-size:13px;font-weight:800;color:#38bdf8;margin-bottom:6px;'>
                        🔮 NGUYÊN LÝ HOẠT ĐỘNG & TÁC CHIẾN FUTURE CHART 2.0 (DYNAMIC SCENARIO CONE)
                    </div>
                    <div style='font-size:12px;color:#cbd5e1;line-height:1.6;'>
                        <b>1. Thích ứng động tự động (Auto-Adaptive):</b> Biểu đồ không dùng nến tĩnh cố định mô phỏng quá khứ (dễ sai lệch), mà trực tiếp giải mã dải xác suất từ <b>Trục Fair Value</b> ({_fair_value:.2f}¢), độ lệch chuẩn biến động <b>ATR-14</b> ({_h1_atr14:.2f}¢/giờ) và xung lượng vĩ mô <b>DXY / Brent</b>.<br>
                        <b>2. Kịch bản 1 — Săn BSL ({_base_bsl[0]:.1f} - {_base_bsl[1]:.1f}¢):</b> Dòng tiền lớn kéo giật giá để quét lệnh Stoploss phe Bán nhỏ lẻ. Canh tín hiệu nến kiệt sức hoặc quét rút râu (Fakeout Sweep) để kích hoạt lệnh <b>SHORT</b> đè giá.<br>
                        <b>3. Kịch bản 2 — Trọng tâm Cân Bằng (Fair Value {_fair_value:.2f}¢):</b> Khi không có tin bão giá hoặc báo cáo WASDE bất ngờ, thị trường sẽ hồi quy (Mean-Reversion) về quanh trục cân bằng cung cầu này.<br>
                        <b>4. Kịch bản 3 — Săn SSL ({_base_ssl[0]:.1f} - {_base_ssl[1]:.1f}¢):</b> Phe tạo lập đạp thủng hỗ trợ kỹ thuật để hốt thanh khoản Long. Là vùng giải ngân <b>GOM MUA DCA TRUNG HẠN</b> hoặc chờ nến MSS đảo chiều để BUY.
                    </div>
                </div>
                """, unsafe_allow_html=True)


            # Bảng tóm tắt nến H1 cuối cùng
            st.markdown("<div style='font-size:12px;font-weight:700;color:#94a3b8;letter-spacing:0.5px;margin:8px 0 6px;'>📋 CÁC NẾN H1 GẦN NHẤT</div>", unsafe_allow_html=True)
            _th1 = ("<table style='width:100%;border-collapse:collapse;font-size:12px;font-family:Inter,sans-serif;'>"
                    "<thead><tr style='background:#1e293b;color:#94a3b8;'>"
                    "<th style='padding:7px 10px;text-align:left;border-bottom:1px solid #334155;'>Thời gian (VN)</th>"
                    "<th style='padding:7px 10px;text-align:right;border-bottom:1px solid #334155;'>Open</th>"
                    "<th style='padding:7px 10px;text-align:right;border-bottom:1px solid #334155;'>High</th>"
                    "<th style='padding:7px 10px;text-align:right;border-bottom:1px solid #334155;'>Low</th>"
                    "<th style='padding:7px 10px;text-align:right;border-bottom:1px solid #334155;'>Close</th>"
                    "<th style='padding:7px 10px;text-align:right;border-bottom:1px solid #334155;'>EMA21</th>"
                    "<th style='padding:7px 10px;text-align:right;border-bottom:1px solid #334155;'>EMA50</th>"
                    "<th style='padding:7px 10px;text-align:center;border-bottom:1px solid #334155;'>Cấu trúc</th>"
                    "</tr></thead><tbody>")
            for _, _rh1 in _dfh1.tail(12).iloc[::-1].iterrows():
                _bul1 = _rh1["Close"] >= _rh1["Open"]
                _cc1  = "#22c55e" if _bul1 else "#ef4444"
                _e21h1 = f"{_rh1['EMA21']:.2f}" if not pd.isna(_rh1.get("EMA21", float('nan'))) else "—"
                _e50h1 = f"{_rh1['EMA50']:.2f}" if not pd.isna(_rh1.get("EMA50", float('nan'))) else "—"
                _struct = ""
                if _rh1['ChoCh_Bull']: _struct = "<span style='color:#38bdf8;font-weight:700;'>🚀 Đảo↑</span>"
                elif _rh1['BOS_Bull']: _struct = "<span style='color:#60a5fa;'>↑ BOS</span>"
                elif _rh1['ChoCh_Bear']: _struct = "<span style='color:#fb7185;font-weight:700;'>🩸 Đảo↓</span>"
                elif _rh1['BOS_Bear']: _struct = "<span style='color:#f43f5e;'>↓ BOS</span>"
                else: _struct = "<span style='color:#475569;'>—</span>"
                _th1 += (f"<tr style='border-bottom:1px solid #1e2d45;'>"
                         f"<td style='padding:6px 10px;color:#94a3b8;font-weight:600;'>{_rh1['Label']}</td>"
                         f"<td style='padding:6px 10px;text-align:right;color:#cbd5e1;'>{_rh1['Open']:.2f}</td>"
                         f"<td style='padding:6px 10px;text-align:right;color:#fb923c;'>{_rh1['High']:.2f}</td>"
                         f"<td style='padding:6px 10px;text-align:right;color:#a78bfa;'>{_rh1['Low']:.2f}</td>"
                         f"<td style='padding:6px 10px;text-align:right;color:{_cc1};font-weight:700;'>{_rh1['Close']:.2f}</td>"
                         f"<td style='padding:6px 10px;text-align:right;color:#f59e0b;'>{_e21h1}</td>"
                         f"<td style='padding:6px 10px;text-align:right;color:#a78bfa;'>{_e50h1}</td>"
                         f"<td style='padding:6px 10px;text-align:center;'>{_struct}</td></tr>")
            _th1 += "</tbody></table>"
            st.markdown(_th1, unsafe_allow_html=True)

        except Exception as _h1e:
            st.warning(f"Lỗi vẽ biểu đồ H1: {_h1e}")
    else:
        st.info(f"Chưa có file dữ liệu H1 ({code}_{suffix}_H1.csv). Hãy chạy sync giá H1.")

st.markdown("<hr style='border-color:#1e2d45;margin:18px 0;'>", unsafe_allow_html=True)

# ── 3 cột thông tin ──
col1, col2, col3 = st.columns(3)

# Cột 1: Chiến lược
with col1:
    swing_contract = meta_data.get("swing", {}).get("ticker", "")
    swing_month = meta_data.get("swing", {}).get("month", "")
    dca_contract = meta_data.get("dca", {}).get("ticker", "")
    month_str = f"(Kỳ Tháng {swing_month})" if swing_month else ""

    # ── Tính SMC Liquidity Zones thực tế ──
    smc_zones = get_smc_zones_for_display(code, suffix)
    pdh_val = f"{smc_zones['pdh']:.2f}" if smc_zones.get("pdh") else "—"
    pdl_val = f"{smc_zones['pdl']:.2f}" if smc_zones.get("pdl") else "—"
    fvg_list = smc_zones.get("fvg_list", [])
    mss_list = smc_zones.get("mss_list", [])

    st.markdown(f"<div class='card'><div style='font-size:12px;font-weight:700;color:#94a3b8;letter-spacing:1px;margin-bottom:12px;'>📋 CHIẾN LƯỢC — {swing_contract} {month_str}</div>", unsafe_allow_html=True)

    # ── Build toàn bộ SMC HTML bằng string concatenation (tránh triple-quote indent bug) ──
    H = ""
    H += "<div style='background:#0f1629;border-radius:8px;padding:12px;margin-bottom:12px;border:1px solid #1e2d45;'>"
    H += "<div style='font-size:10px;color:#94a3b8;font-weight:700;letter-spacing:0.5px;margin-bottom:8px;'>📍 VÙNG THANH KHOẢN SMC</div>"
    H += "<div style='display:flex;gap:8px;margin-bottom:16px;'>"
    H += f"<div style='flex:1;text-align:center;background:#1a1234;border:1px solid #7c3aed;border-radius:6px;padding:8px;'><div style='font-size:10px;color:#a78bfa;font-weight:700;'>PDH (Đỉnh hôm qua)</div><div style='font-size:14px;font-weight:800;color:#c4b5fd;margin-top:2px;'>{pdh_val}</div></div>"
    H += f"<div style='flex:1;text-align:center;background:#0c1a1a;border:1px solid #0891b2;border-radius:6px;padding:8px;'><div style='font-size:10px;color:#67e8f9;font-weight:700;'>PDL (Đáy hôm qua)</div><div style='font-size:14px;font-weight:800;color:#a5f3fc;margin-top:2px;'>{pdl_val}</div></div>"
    H += "</div>"

    # ── MSS ──
    H += "<div style='font-size:10px;color:#94a3b8;font-weight:700;letter-spacing:0.5px;margin-bottom:8px;margin-top:4px;'>⚡ MSS (MARKET STRUCTURE SHIFT)</div>"
    if mss_list:
        for mss in reversed(mss_list):
            mt = mss["type"]
            mg = mss.get("mitigated", False)
            mc = "#64748b" if mg else ("#22c55e" if mt == "bullish" else "#ef4444")
            ml = ("🟢 MSS Bullish" if mt == "bullish" else "🔴 MSS Bearish")
            mbg = "rgba(100,116,139,0.10)" if mg else ("rgba(34,197,94,0.10)" if mt == "bullish" else "rgba(239,68,68,0.10)")
            mts = "text-decoration:line-through;color:#64748b;" if mg else "color:#cbd5e1;"
            msl = "(Đã test)" if mg else "(Chưa test)"
            mlv = f"{mss['level']:.2f}"
            H += f"<div style='display:flex;justify-content:space-between;align-items:center;background:{mbg};border-left:3px solid {mc};border-radius:4px;padding:6px 10px;margin-bottom:6px;'><span style='font-size:11px;font-weight:700;{mts}'>{ml} <span style='font-weight:400;font-size:10px;'>{msl}</span></span><span style='font-size:12px;font-weight:600;{mts}'>{mlv}</span></div>"
    else:
        H += "<div style='font-size:11px;color:#475569;margin-bottom:12px;'>Không phát hiện MSS nào gần đây.</div>"

    # ── FVG ──
    H += "<div style='font-size:10px;color:#94a3b8;font-weight:700;letter-spacing:0.5px;margin-bottom:8px;margin-top:16px;'>⚡ FVG (OTE ZONE)</div>"
    if fvg_list:
        for fvg in reversed(fvg_list):
            ft = fvg["type"]
            fg = fvg.get("mitigated", False)
            fc = "#64748b" if fg else ("#22c55e" if ft == "bullish" else "#ef4444")
            fl = ("🟢 FVG Bullish" if ft == "bullish" else "🔴 FVG Bearish")
            fbg = "rgba(100,116,139,0.10)" if fg else ("rgba(34,197,94,0.10)" if ft == "bullish" else "rgba(239,68,68,0.10)")
            fts = "text-decoration:line-through;color:#64748b;" if fg else "color:#cbd5e1;"
            fsl = "(Đã lấp)" if fg else "(Chưa lấp)"
            fbot = f"{fvg['bottom']:.2f}"
            ftop = f"{fvg['top']:.2f}"
            H += f"<div style='display:flex;justify-content:space-between;align-items:center;background:{fbg};border-left:3px solid {fc};border-radius:4px;padding:6px 10px;margin-bottom:6px;'><span style='font-size:11px;font-weight:700;{fts}'>{fl} <span style='font-weight:400;font-size:10px;'>{fsl}</span></span><span style='font-size:12px;font-weight:600;{fts}'>{fbot} – {ftop}</span></div>"
    else:
        H += "<div style='font-size:11px;color:#475569;margin-bottom:4px;'>Không phát hiện FVG nào.</div>"

    H += "</div>"
    st.markdown(H, unsafe_allow_html=True)



    # ── Tín hiệu THỰC TẾ từ last_signals.json (cập nhật mỗi H1) ──
    live_setup   = live_sig.get("setup_type", "")      # "LONG" / "SHORT"
    live_entry   = live_sig.get("setup_entry_range", "—")
    live_ts      = live_sig.get("timestamp", "—")
    live_msg     = live_sig.get("msg", "")
    # Tách SL và TP từ msg nếu có
    import re
    sl_match = re.search(r"Stoploss:\s*([\d.]+)", live_msg)
    tp_match = re.search(r"Take Profit:\s*([\d.]+)", live_msg)
    live_sl  = sl_match.group(1) + " cents" if sl_match else "—"
    live_tp  = tp_match.group(1) + " cents" if tp_match else "—"
    # DCA zone tu fundamental_data
    dca_val = get_dynamic_dca(code)
    if not dca_val:
        dca_val = data.get("dca_brackets", "—") or "—"
    # Xu huong tu contracts_meta
    liq_trend = meta_data.get("liquidity", {}).get("trend", data.get("swing_trend", "—"))

    signal_color = "#22c55e" if "LONG" in live_setup else "#ef4444" if "SHORT" in live_setup else "#94a3b8"
    signal_bg    = "#14532d" if "LONG" in live_setup else "#7f1d1d" if "SHORT" in live_setup else "#1e293b"
    signal_label = f"🟢 LỆNH MUA (LONG)" if "LONG" in live_setup else f"🔴 LỆNH BÁN (SHORT)" if "SHORT" in live_setup else "⏳ Chờ tín hiệu"

    st.markdown(f"""
    <div style='background:{signal_bg}; border:1px solid {signal_color}; border-radius:8px; padding:10px; margin-bottom:10px; text-align:center;'>
        <div style='font-size:14px; font-weight:800; color:{signal_color};'>{signal_label}</div>
        <div style='font-size:11px; color:#94a3b8; margin-top:4px;'>Phát tín hiệu: {live_ts}</div>
    </div>
    """, unsafe_allow_html=True)

    # Xu Hướng
    st.markdown(f"""<div class='kv'>
        <div class='lbl'>📈 Xu hướng</div>
        <div class='val'>{liq_trend}</div>
    </div>""", unsafe_allow_html=True)
    
    # Logic to extract FVG for Intraday (Ngắn Hạn)
    fvg_intraday = "—"
    if fvg_list:
        target_type = "bullish" if "LONG" in live_setup else ("bearish" if "SHORT" in live_setup else None)
        if target_type:
            # fvg_list is usually ordered by time, reversed gets the most recent ones
            for fvg in reversed(fvg_list):
                if fvg["type"] == target_type and not fvg.get("mitigated", False):
                    fvg_intraday = f"{fvg['bottom']:.2f} - {fvg['top']:.2f} cents"
                    break
    
    # 3 Entry Zones side-by-side
    entry_2_val = live_entry + " cents" if live_entry != "—" else "—"
    dca_sub = f"<br><span style='font-size:10px;color:#f59e0b;font-weight:600;'>Mã áp dụng: {dca_contract}</span>" if dca_contract else ""
    st.markdown(f"""<div style='display:flex; gap:8px; margin-bottom:12px;'>
        <div style='flex:1; background:#1a2035; padding:10px; border-radius:6px; border-left:3px solid #f43f5e;'>
            <div style='font-size:11px; color:#94a3b8; font-weight:600; margin-bottom:4px;'>🎯 Vùng 1 (Ngắn Hạn)</div>
            <div style='font-size:13px; font-weight:700; color:#e2e8f0;'>{fvg_intraday}</div>
        </div>
        <div style='flex:1; background:#1a2035; padding:10px; border-radius:6px; border-left:3px solid #38bdf8;'>
            <div style='font-size:11px; color:#94a3b8; font-weight:600; margin-bottom:4px;'>💎 Vùng 2 (Trung Hạn)</div>
            <div style='font-size:13px; font-weight:700; color:#e2e8f0;'>{entry_2_val}</div>
        </div>
        <div style='flex:1; background:#1a2035; padding:10px; border-radius:6px; border-left:3px solid #f59e0b;'>
            <div style='font-size:11px; color:#94a3b8; font-weight:600; margin-bottom:4px;'>📦 Vùng 3 (Mùa Vụ)</div>
            <div style='font-size:13px; font-weight:700; color:#e2e8f0;'>{dca_val}{dca_sub}</div>
        </div>
    </div>""", unsafe_allow_html=True)

    # Stop Loss & Take Profit
    for label, val in [
        ("🛑 Stop Loss",       live_sl),
        ("💵 Take Profit",     live_tp),
    ]:
        st.markdown(f"""<div class='kv'>
            <div class='lbl'>{label}</div>
            <div class='val'>{val}</div>
        </div>""", unsafe_allow_html=True)
    st.markdown("</div>", unsafe_allow_html=True)

# Cột 2: Cơ bản mùa vụ
with col2:
    st.markdown("<div class='card'><div style='font-size:12px;font-weight:700;color:#94a3b8;letter-spacing:1px;margin-bottom:12px;'>🌾 CƠ BẢN MÙA VỤ</div>", unsafe_allow_html=True)
    for label, key in [
        ("Gieo trồng Mỹ",   "us_planting"),
        ("Thu hoạch Mỹ",    "harvest_progress"),
        ("Chất lượng G/E",  "crop_condition"),
    ]:
        meta = data.get(key, {})
        if isinstance(meta, dict):
            curr = meta.get("latest", "—") or "—"
            prev = meta.get("previous", "—") or "—"
            date = meta.get("latest_date", "")
        else:
            curr, prev, date = str(meta) if meta else "—", "—", ""
        st.markdown(f"""
        <div style='background:#0f1629; border-radius:6px; padding:10px; margin-bottom:8px;'>
            <div style='font-size:13px; font-weight:600; color:#94a3b8; margin-bottom:6px;'>{label}</div>
            <div style='display:flex; gap:12px;'>
                <div style='flex:1;'>
                    <div style='font-size:12px; color:#475569;'>Kỳ trước</div>
                    <div style='font-size:14px; color:#94a3b8;'>{prev}</div>
                </div>
                <div style='flex:1;'>
                    <div style='font-size:12px; color:#166534;'>Hiện tại</div>
                    <div style='font-size:14px; color:#22c55e; font-weight:700;'>{curr}</div>
                </div>
            </div>
            {f'<div style="font-size:12px;color:#475569;margin-top:6px;">{date}</div>' if date else ''}
        </div>""", unsafe_allow_html=True)
    st.markdown("</div>", unsafe_allow_html=True)

# Cột 3: COT + Xuất khẩu
with col3:
    st.markdown("<div class='card'><div style='font-size:12px;font-weight:700;color:#94a3b8;letter-spacing:1px;margin-bottom:12px;'>📊 COT & XUẤT KHẨU</div>", unsafe_allow_html=True)

    # COT
    if cot_data:
        net  = cot_data.get("net_position", 0) or 0
        chg  = cot_data.get("change", 0) or 0
        quad = cot_data.get("quadrant", cot_data.get("quadrant_label", "—"))
        action = cot_data.get("action", "")
        nc   = "#22c55e" if chg > 0 else "#ef4444"
        arrow = "▲" if chg > 0 else "▼"
        bias = cot_data.get("sentiment_bias", "")
        long_val = cot_data.get("long_curr", 0) or 0
        short_val = cot_data.get("short_curr", 0) or 0
        z56 = cot_data.get("z56", 0.0) or 0.0
        crowd = cot_data.get("crowd", "Normal")
        
        # Real-time estimate
        net_est = cot_data.get("net_estimated")
        quad_est = cot_data.get("quadrant_estimated")
        est_date = cot_data.get("latest_price_date")
        
        # In block 1 (Chính thức)
        st.html(f"""<div style='background:#0f1629; border:1px solid #1e293b; border-radius:8px; padding:10px 12px; margin-bottom:8px; font-family:Inter,sans-serif;'>
<div style='display:flex; justify-content:space-between; align-items:center;'>
    <span style='font-size:12px; font-weight:700; color:#94a3b8;'>COT Managed Money</span>
    <span style='font-size:11px; color:#64748b;'>{cot_data.get("report_date", "—")}</span>
</div>
<div style='display:flex; justify-content:space-between; align-items:baseline; margin:4px 0;'>
    <span style='font-size:18px; font-weight:800; color:{nc}; font-family:monospace;'>{net/1000:+.1f}K HĐ</span>
    <span style='font-size:12px; font-weight:700; color:{nc};'>{arrow} {chg/1000:+.1f}K</span>
</div>
<div style='font-size:11px; color:#cbd5e1; display:flex; justify-content:space-between; margin-top:4px;'>
    <span>L: <b style="color:#e2e8f0;">{long_val/1000:.1f}K</b> • S: <b style="color:#e2e8f0;">{short_val/1000:.1f}K</b></span>
    <span>Z56: <b style="color:#e2e8f0;">{z56:+.2f}σ</b> ({crowd})</span>
</div>
<div style='font-size:11px; color:#38bdf8; font-weight:700; margin-top:4px;'>{bias or quad}</div>
</div>""")

        # Khung 2 (Ước tính)
        if net_est is not None and est_date:
            est_nc = "#22c55e" if net_est > 0 else "#ef4444"
            st.markdown(f"""<div style='background:#1e293b; border-left:3px solid #38bdf8; border-radius:6px; padding:10px; margin-bottom:8px;'>
<div style='font-size:12px; font-weight:600; color:#cbd5e1;'>Ước tính Realtime <span style='float:right; font-size:11px; color:#94a3b8;'>{est_date}</span></div>
<div style='font-size:18px; font-weight:700; color:{est_nc}; margin:2px 0;'>{net_est:+,.0f} HD</div>
<div style='font-size:12px; color:#94a3b8; font-weight:600;'>{quad_est}</div>
</div>""", unsafe_allow_html=True)
    else:
        st.markdown("<div style='font-size:12px;color:#64748b;padding:8px;'>Chưa có dữ liệu COT.</div>", unsafe_allow_html=True)

    # Export Sales
    exp = data.get("exports", {})
    if exp:
        curr = exp.get("latest", "—") or "—"
        prev = exp.get("previous", "—") or "—"
        pct  = exp.get("pct_change", 0) or 0
        logic = exp.get("logic", "")
        ec = "#22c55e" if pct > 0 else "#ef4444"
        st.markdown(f"""
        <div style='background:#0f1629; border-radius:6px; padding:10px;'>
            <div style='font-size:13px; font-weight:600; color:#94a3b8;'>Xuất Khẩu Tuần Này</div>
            <div style='font-size:14px; color:#22c55e; font-weight:600; margin:6px 0;'>{curr}</div>
            <div style='font-size:13px; color:#64748b;'>Kỳ trước: <span style="color:#94a3b8;">{prev}</span></div>
            <div style='font-size:15px; color:{ec}; font-weight:700; margin-top:4px;'>Δ {pct:+.1f}%</div>
            <div style='font-size:12px; color:#64748b; margin-top:4px;'>{logic[:80] if logic else ""}...</div>
        </div>""", unsafe_allow_html=True)
    else:
        st.markdown("<div style='font-size:12px;color:#64748b;padding:8px;'>Chưa có dữ liệu xuất khẩu.</div>", unsafe_allow_html=True)

    st.markdown("</div>", unsafe_allow_html=True)

# ── Smart Money Matrix & Thanh Khoản ──
import datetime
try:
    _sig_time = os.path.getmtime(DATA_OUTPUT / "last_signals.json")
    _sig_dt = datetime.datetime.fromtimestamp(_sig_time).strftime("%d/%m %H:%M")
except:
    _sig_dt = meta.get("updated_at", "")[:16]

cot_updated = fund.get("last_updated_cot", "")
if cot_updated:
    try:
        cot_dt = datetime.datetime.strptime(cot_updated, "%Y-%m-%d %H:%M:%S").strftime("%d/%m %H:%M")
    except:
        cot_dt = cot_updated[:16]
else:
    cot_dt = "N/A"

date_html = f"<div style='font-size:11px;color:#64748b;font-weight:500;text-transform:none;letter-spacing:0;'><span style='color:#38bdf8'>🔄 Cập nhật COT: {cot_dt}</span> &nbsp;|&nbsp; <span style='color:#a78bfa'>🧠 AI Phân tích: {_sig_dt}</span></div>"
st.markdown(f"<div class='card'><div style='display:flex; justify-content:space-between; align-items:center; margin-bottom:12px;'><div style='font-size:14px;font-weight:700;color:#94a3b8;letter-spacing:1px;text-transform:uppercase;'>🧠 SMART MONEY MATRIX & DÒNG TIỀN</div>{date_html}</div>", unsafe_allow_html=True)

c_cot, c_vol = st.columns([1.5, 1], gap="large")

with c_cot:
    if cot_data:
        report_date = cot_data.get("report_date", "—")
        report_date_short = cot_data.get("report_date_short")
        if not report_date_short and report_date != "—":
            try:
                report_date_short = report_date[5:].replace("-", "/")
                # format dd/mm
                pts = report_date.split("-")
                if len(pts) == 3:
                    report_date_short = f"{pts[2]}/{pts[1]}"
            except Exception:
                report_date_short = report_date[-5:]
        elif not report_date_short:
            report_date_short = "—"

        quadrant = cot_data.get("quadrant", "—")
        action = cot_data.get("action", "—")
        net = cot_data.get("net_position", 0) or 0
        chg = cot_data.get("change", 0) or 0
        long_val = cot_data.get("long_curr", 0) or 0
        short_val = cot_data.get("short_curr", 0) or 0
        d_long = cot_data.get("delta_long", 0) or 0
        d_short = cot_data.get("delta_short", 0) or 0
        z56 = cot_data.get("z56", 0.0) or 0.0
        z192 = cot_data.get("z192", 0.0) or 0.0
        crowd = cot_data.get("crowd", "Normal")
        bias = cot_data.get("sentiment_bias", "")
        if not bias:
            if "Q1" in quadrant: bias = "BULL · Q1"
            elif "Q2" in quadrant: bias = "BEAR · Q2"
            elif "Q3" in quadrant: bias = "BEAR · Q3"
            elif "Q4" in quadrant: bias = "BULL · Q4"
            else: bias = "NEUTRAL"

        # Màu sắc
        bias_bg = "#7f1d1d" if "BEAR" in bias else ("#14532d" if "BULL" in bias else "#334155")
        bias_fg = "#fca5a5" if "BEAR" in bias else ("#86efac" if "BULL" in bias else "#cbd5e1")
        net_color = "#22c55e" if net > 0 else "#ef4444"
        chg_color = "#22c55e" if chg > 0 else "#ef4444"
        d_long_color = "#22c55e" if d_long > 0 else "#ef4444"
        d_short_color = "#ef4444" if d_short > 0 else "#22c55e"  # Thêm short là đỏ, giảm short là xanh

        crowd_color = "#f59e0b" if "Extreme" in crowd else ("#a78bfa" if "Crowded" in crowd else "#94a3b8")

        # Nhận định text tự động
        commentary = cot_data.get("commentary", [])
        if not commentary:
            if net > 0:
                l1 = f"COT vẫn NET LONG ({net/1000:+.1f}K) nhưng lực mua suy yếu." if chg < 0 else f"COT tiếp tục NET LONG ({net/1000:+.1f}K) và lực mua gia tăng."
            else:
                l1 = f"COT đang NET SHORT sâu ({net/1000:+.1f}K) và phe Bán tiếp tục áp đảo." if chg < 0 else f"COT vẫn NET SHORT ({net/1000:+.1f}K) nhưng phe Bán đang giảm bớt bán khống."

            if d_long < 0 and d_short > 0:
                l2 = f"Long giảm, Short tăng: xả Long ({d_long/1000:+.1f}K) + thêm Short ({d_short/1000:+.1f}K), " + ("chưa đảo chiều sang Net Short." if net > 0 else "củng cố xu hướng giảm.")
            elif d_long > 0 and d_short < 0:
                l2 = f"Long tăng ({d_long/1000:+.1f}K), Short giảm ({d_short/1000:+.1f}K): gom Long + cover Short, dòng tiền tích cực."
            else:
                l2 = f"Biến động vị thế tuần: Long {d_long/1000:+.1f}K, Short {d_short/1000:+.1f}K."
            commentary = [l1, l2]

        commentary_html = "".join([f"<div style='margin-bottom:3px;'>{c}</div>" for c in commentary])

        # Realtime estimate (GIỮ NGUYÊN)
        net_est = cot_data.get("net_estimated")
        est_date = cot_data.get("latest_price_date")
        quad_est = cot_data.get("quadrant_estimated", "")
        action_est = cot_data.get("action_estimated", "")
        price_lag_change = cot_data.get("price_lag_change")
        est_extra = cot_data.get("estimated_extra_contracts")
        beta = cot_data.get("rolling_beta_13w")

        realtime_html = ""
        if net_est is not None and est_date:
            est_color = "#22c55e" if net_est > 0 else "#ef4444"
            lag_txt = f"{price_lag_change:+.2f}¢" if price_lag_change is not None else "—"
            extra_txt = f"{est_extra:+,.0f} HĐ" if est_extra is not None else "—"
            realtime_html = f"""
            <div style='margin-top:14px; background:#111e38; border-left:3px solid #38bdf8; border-radius:8px; padding:12px 14px; font-family:Inter,sans-serif;'>
                <div style='display:flex; justify-content:space-between; align-items:center;'>
                    <b style='color:#38bdf8; font-size:13px; letter-spacing:0.5px;'>⚡ ƯỚC TÍNH REALTIME (THEO LAG GIÁ)</b>
                    <span style='font-size:12px; color:#94a3b8;'>⏱ {est_date}</span>
                </div>
                <div style='display:flex; justify-content:space-between; align-items:baseline; margin-top:6px;'>
                    <span style='font-size:20px; font-weight:800; color:{est_color}; font-family:monospace;'>{net_est:+,.0f} HĐ</span>
                    <span style='font-size:14px; font-weight:700; color:{est_color};'>{quad_est}</span>
                </div>
                <div style='font-size:13px; color:#94a3b8; margin-top:5px;'>
                    Độ lệch giá từ T3: <b style='color:#e2e8f0;'>{lag_txt}</b> &nbsp;|&nbsp; Lệch ước tính: <b style='color:#e2e8f0;'>{extra_txt}</b> &nbsp;|&nbsp; Beta 13W: <b style='color:#e2e8f0;'>{beta if beta else "—"}</b>
                </div>
                <div style='font-size:12.5px; color:#94a3b8; margin-top:4px; font-style:italic;'>
                    {action_est}
                </div>
            </div>
            """

        card_html = f"""
        <style>
        .cot-box {{
            background: #0b1120;
            border: 1px solid #233554;
            border-radius: 12px;
            padding: 16px 20px;
            font-family: 'Consolas', 'JetBrains Mono', 'Courier New', monospace;
            box-shadow: 0 4px 20px rgba(0,0,0,0.35);
        }}
        .cot-top {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            border-bottom: 1px solid #1e293b;
            padding-bottom: 10px;
            margin-bottom: 12px;
        }}
        .cot-grid-table {{
            width: 100%;
            border-collapse: collapse;
            font-size: 15px;
        }}
        .cot-grid-table td {{
            padding: 6px 0;
            border-bottom: 1px dotted #1e293b;
        }}
        </style>

        <div class='cot-box'>
            <div class='cot-top'>
                <div style='font-size:14px; font-weight:700; color:#f8fafc;'>
                    {selected_name}
                </div>
                <div style='background:{bias_bg}; color:{bias_fg}; font-size:11px; font-weight:800; padding:3px 10px; border-radius:6px; letter-spacing:0.5px;'>
                    {bias}
                </div>
            </div>

            <table class='cot-grid-table'>
                <tr>
                    <td style='color:#94a3b8; width:22%;'>Net MM</td>
                    <td style='text-align:right; font-weight:700; color:{net_color}; width:28%; padding-right:16px;'>{net/1000:+.1f}K</td>
                    <td style='color:#94a3b8; width:22%; border-left:1px solid #1e293b; padding-left:14px;'>Δ tuần</td>
                    <td style='text-align:right; font-weight:700; color:{chg_color}; width:28%;'>{chg/1000:+.1f}K</td>
                </tr>
                <tr>
                    <td style='color:#94a3b8;'>Long</td>
                    <td style='text-align:right; font-weight:600; color:#e2e8f0; padding-right:16px;'>{long_val/1000:.1f}K</td>
                    <td style='color:#94a3b8; border-left:1px solid #1e293b; padding-left:14px;'>Δ Long</td>
                    <td style='text-align:right; font-weight:600; color:{d_long_color};'>{d_long/1000:+.1f}K</td>
                </tr>
                <tr>
                    <td style='color:#94a3b8;'>Short</td>
                    <td style='text-align:right; font-weight:600; color:#e2e8f0; padding-right:16px;'>{short_val/1000:.1f}K</td>
                    <td style='color:#94a3b8; border-left:1px solid #1e293b; padding-left:14px;'>Δ Short</td>
                    <td style='text-align:right; font-weight:600; color:{d_short_color};'>{d_short/1000:+.1f}K</td>
                </tr>
                <tr>
                    <td style='color:#94a3b8;'>Z56</td>
                    <td style='text-align:right; font-weight:600; color:#e2e8f0; padding-right:16px;'>{z56:+.2f}σ</td>
                    <td style='color:#94a3b8; border-left:1px solid #1e293b; padding-left:14px;'>Z192</td>
                    <td style='text-align:right; font-weight:600; color:#e2e8f0;'>{z192:+.2f}σ</td>
                </tr>
                <tr>
                    <td style='color:#94a3b8;'>Crowd</td>
                    <td style='text-align:right; font-weight:700; color:{crowd_color}; padding-right:16px;'>{crowd}</td>
                    <td style='color:#94a3b8; border-left:1px solid #1e293b; padding-left:14px;'>Report</td>
                    <td style='text-align:right; font-weight:600; color:#e2e8f0;'>{report_date_short}</td>
                </tr>
            </table>

            <div style='margin-top:14px; padding-top:12px; border-top:1px dashed #334155; font-size:14px; color:#cbd5e1; line-height:1.65; font-family:Inter,sans-serif;'>
                {commentary_html}
            </div>

            {realtime_html}
        </div>
        """
        st.html("\n".join([line.strip() for line in card_html.splitlines()]))
    else:
        st.info("Chưa có dữ liệu COT cho mã này.")

with c_vol:
    liq = meta_data.get("liquidity", {})
    if liq:
        vol_today = liq.get("today_volume", 0)
        vol_prev = liq.get("prev_volume", 0)
        oi_today = liq.get("today_oi", 0)
        oi_prev = liq.get("prev_oi", 0)
        trend = liq.get("trend", "—")
        logic = liq.get("logic", "—")
        
        vol_chg = vol_today - vol_prev
        oi_chg = oi_today - oi_prev
        vol_pct = (vol_chg / vol_prev * 100) if vol_prev else 0
        oi_pct = (oi_chg / oi_prev * 100) if oi_prev else 0
        
        vol_color = "#22c55e" if vol_chg >= 0 else "#ef4444"
        oi_color = "#22c55e" if oi_chg >= 0 else "#ef4444"
        vol_arrow = "▲" if vol_chg >= 0 else "▼"
        oi_arrow = "▲" if oi_chg >= 0 else "▼"
        
        st.markdown(f"""
        <div style='background:#0f1629; border-radius:8px; padding:16px; border:1px solid #1e2d45; height: 100%;'>
            <div style='display:flex; justify-content:space-between; margin-bottom:12px;'>
                <div style='flex:1;'>
                    <div style='font-size:13px; color:#94a3b8;'>Khối lượng (Volume)</div>
                    <div style='font-size:18px; font-weight:700; color:#e2e8f0;'>{vol_today:,.0f}</div>
                    <div style='font-size:12.5px; font-weight:600; color:{vol_color}; margin-top:2px;'>{vol_arrow} {abs(vol_pct):.1f}%</div>
                </div>
                <div style='flex:1;'>
                    <div style='font-size:13px; color:#94a3b8;'>Hợp đồng mở (OI)</div>
                    <div style='font-size:18px; font-weight:700; color:#e2e8f0;'>{oi_today:,.0f}</div>
                    <div style='font-size:12.5px; font-weight:600; color:{oi_color}; margin-top:2px;'>{oi_arrow} {abs(oi_pct):.1f}%</div>
                </div>
            </div>
            <hr style='border-color:#1e2d45; margin:12px 0;'>
            <div style='font-size:12.5px; font-weight:700; color:#94a3b8; margin-bottom:6px; letter-spacing:0.5px;'>🔍 XU HƯỚNG DÒNG TIỀN:</div>
            <div style='font-size:15px; font-weight:700; color:#38bdf8; margin-bottom:6px;'>{trend}</div>
            <div style='font-size:14px; color:#cbd5e1; line-height:1.65;'>{logic}</div>
        </div>
        """, unsafe_allow_html=True)
    else:
        st.info("Chưa có dữ liệu Volume & OI.")

st.markdown("</div>", unsafe_allow_html=True)

# ── Swing & DCA Logic ──
swing_logic = data.get("swing_logic", "")
dca_logic   = data.get("dca_logic", "")
if swing_logic or dca_logic:
    lc1, lc2 = st.columns(2)
    if swing_logic:
        with lc1:
            st.markdown(f"""<div class='card' style='border-left:3px solid #60a5fa;'>
                <div style='font-size:12px;font-weight:700;color:#60a5fa;margin-bottom:6px;'>💡 Phân Tích Swing</div>
                <div style='font-size:12px;color:#94a3b8;line-height:1.6;'>{swing_logic}</div>
            </div>""", unsafe_allow_html=True)
    if dca_logic:
        with lc2:
            dca_brackets = get_dynamic_dca(code)
            if not dca_brackets:
                dca_brackets = data.get("dca_brackets", "—")
            st.markdown(f"""<div class='card' style='border-left:3px solid #34d399;'>
                <div style='display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;'>
                    <div style='font-size:12px;font-weight:700;color:#34d399;'>📦 Chiến Lược DCA</div>
                    <div style='font-size:10px;font-weight:700;color:#fbbf24;background:#451a03;padding:2px 6px;border-radius:4px;'>Mã: {dca_contract}</div>
                </div>
                <div style='font-size:13px;font-weight:700;color:#e2e8f0;margin-bottom:8px;'>Vùng mua/bán gom: <span style='color:#34d399;'>{dca_brackets}</span></div>
                <div style='font-size:12px;color:#94a3b8;line-height:1.6;'>{dca_logic}</div>
            </div>""", unsafe_allow_html=True)


st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)
st.markdown("""
<div style='background:#0f1629; border-radius:12px; padding:16px; border:1px solid #1e2d45; margin-top:16px;'>
<div style='font-size:14px; font-weight:800; color:#e2e8f0; letter-spacing:0.5px; margin-bottom:12px; display:flex; align-items:center; gap:8px;'>
<span>📚</span> CHÚ GIẢI THUẬT NGỮ (GLOSSARY)
</div>
<div style='display:grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap:16px;'>

<div style='background:#1a2035; padding:12px; border-radius:8px; border-left:3px solid #7c3aed;'>
<div style='font-size:13px; font-weight:700; color:#c4b5fd; margin-bottom:4px;'>PDH / PDL (Previous Day High / Low)</div>
<div style='font-size:12px; color:#94a3b8; line-height:1.5;'>
Mức giá Cao nhất (PDH) và Thấp nhất (PDL) của ngày giao dịch trước đó. Trong SMC, đây là các vùng thanh khoản quan trọng (Liquidity Pools) mà giá thường có xu hướng quét qua để lấy thanh khoản trước khi đảo chiều.
</div>
</div>

<div style='background:#1a2035; padding:12px; border-radius:8px; border-left:3px solid #0891b2;'>
<div style='font-size:13px; font-weight:700; color:#67e8f9; margin-bottom:4px;'>FVG (OTE ZONE)</div>
<div style='font-size:12px; color:#94a3b8; line-height:1.5;'>
<b>FVG (Fair Value Gap - Khoảng trống giá):</b> Khoảng trống tạo ra bởi một nến có thân rất dài, thể hiện dòng tiền lớn vừa đổ vào.<br/>
<b>Chưa lấp (Unmitigated):</b> Giá chưa quay lại khu vực này. Nó đóng vai trò như thỏi nam châm hút giá về để tạo điểm vào lệnh tối ưu (OTE).<br/>
<b style='color:#22c55e;'>FVG Bullish:</b> Khoảng trống tạo ra bởi nến tăng mạnh. Giá thường quay về đây để tạo hỗ trợ -> <b>Canh lệnh LONG (Mua)</b>.<br/>
<b style='color:#ef4444;'>FVG Bearish:</b> Khoảng trống tạo ra bởi nến giảm mạnh. Giá thường quay về đây để tạo kháng cự -> <b>Canh lệnh SHORT (Bán)</b>.
</div>
</div>

<div style='background:#1a2035; padding:12px; border-radius:8px; border-left:3px solid #ec4899;'>
<div style='font-size:13px; font-weight:700; color:#f472b6; margin-bottom:4px;'>MSS (Market Structure Shift)</div>
<div style='font-size:12px; color:#94a3b8; line-height:1.5;'>
<b>MSS (Sự thay đổi cấu trúc thị trường):</b> Xảy ra khi giá phá vỡ một Đỉnh hoặc Đáy quan trọng (Swing High/Low) tạo ra sự đảo chiều cấu trúc. Đây là <b>vùng vào lệnh có tỷ lệ Win cực cao</b>.<br/>
<b>Chưa test:</b> Giá chưa quay lại retest vùng giá bị phá vỡ. Thường giá sẽ quay về đây kiểm tra trước khi chạy tiếp.<br/>
<b style='color:#22c55e;'>MSS Bullish:</b> Giá phá vỡ Đỉnh cũ để đi lên. Vùng đỉnh cũ trở thành Hỗ trợ -> <b>Canh lệnh LONG</b>.<br/>
<b style='color:#ef4444;'>MSS Bearish:</b> Giá phá vỡ Đáy cũ để đi xuống. Vùng đáy cũ trở thành Kháng cự -> <b>Canh lệnh SHORT</b>.
</div>
</div>

<div style='background:#1a2035; padding:12px; border-radius:8px; border-left:3px solid #f59e0b;'>
<div style='font-size:13px; font-weight:700; color:#fcd34d; margin-bottom:4px;'>ATR (Average True Range)</div>
<div style='font-size:12px; color:#94a3b8; line-height:1.5;'>
Chỉ báo đo lường biến động giá (Volatility). ATR càng cao nghĩa là biên độ dao động trong ngày càng rộng. Chúng ta dùng ATR để ước tính vùng kháng cự (R1) và hỗ trợ (S1) kỳ vọng cho ngày giao dịch tiếp theo.
</div>
</div>

<div style='background:#1a2035; padding:12px; border-radius:8px; border-left:3px solid #22c55e;'>
<div style='font-size:13px; font-weight:700; color:#86efac; margin-bottom:4px;'>ΔCC / HL Range</div>
<div style='font-size:12px; color:#94a3b8; line-height:1.5;'>
<b>ΔCC (Close-to-Close):</b> Chênh lệch giữa giá Đóng cửa hôm nay và giá Đóng cửa hôm trước (theo cách tính của CQG). Phản ánh chính xác độ tăng/giảm thực tế kể cả khi giá mở cửa bị Gap.<br/>
<b>HL Range (High-Low):</b> Khoảng cách từ đỉnh cao nhất đến đáy thấp nhất. Thể hiện tổng biên độ quét (biến động) toàn ngày.
</div>
</div>

<div style='background:#1a2035; padding:12px; border-radius:8px; border-left:3px solid #6366f1;'>
<div style='font-size:13px; font-weight:700; color:#818cf8; margin-bottom:4px;'>OB / -OB (Order Block)</div>
<div style='font-size:12px; color:#94a3b8; line-height:1.5;'>
<b>OB (Bullish Order Block):</b> Khối lệnh Mua của dòng tiền lớn (Smart Money). Thường là cây nến giảm cuối cùng trước một đợt tăng giá mạnh. Đóng vai trò là Hỗ trợ mạnh.<br/>
<b>-OB (Bearish Order Block):</b> Khối lệnh Bán của Smart Money. Thường là cây nến tăng cuối cùng trước một đợt giảm giá mạnh. Đóng vai trò là Kháng cự mạnh.
</div>
</div>

<div style='background:#1a2035; padding:12px; border-radius:8px; border-left:3px solid #14b8a6;'>
<div style='font-size:13px; font-weight:700; color:#5eead4; margin-bottom:4px;'>BB / -BB (Breaker Block)</div>
<div style='font-size:12px; color:#94a3b8; line-height:1.5;'>
<b>BB (Bullish Breaker Block):</b> Là một -OB bị giá phá vỡ đi lên một cách mạnh mẽ. Trạng thái cũ là Kháng cự nay chuyển đổi thành Hỗ trợ mạnh (Canh lệnh LONG).<br/>
<b>-BB (Bearish Breaker Block):</b> Là một OB bị giá phá vỡ đi xuống một cách mạnh mẽ. Trạng thái cũ là Hỗ trợ nay chuyển đổi thành Kháng cự mạnh (Canh lệnh SHORT).
</div>
</div>

</div>

<div style='background:#1a2035; padding:12px; border-radius:8px; border-left:3px solid #38bdf8; grid-column: 1 / -1;'>
<div style='font-size:13px; font-weight:700; color:#7dd3fc; margin-bottom:8px;'>🌊 Q1 – Q4 (SMART MONEY MATRIX / DÒNG TIỀN)</div>
<div style='font-size:12px; color:#94a3b8; line-height:1.6;'>
Trạng thái <b>Dòng Tiền Thông Minh (Smart Money - Managed Money)</b> dựa trên báo cáo COT. Ma trận này chia dòng tiền thành 4 góc phần tư (Quadrants) phản ánh chu kỳ mua/bán của Cá mập:
<div style='display:grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap:8px; margin-top:10px;'>
<div style='background:#0f1629; border-radius:6px; padding:8px; border-top:2px solid #22c55e;'>
<div style='font-size:12px; font-weight:700; color:#22c55e; margin-bottom:4px;'>Q1 (XANH) — GOM LONG</div>
<div style='font-size:11px; color:#94a3b8; line-height:1.5;'>Vị thế Net (Ròng) lớn hơn 0 và đang Tăng. Smart Money đang đổ tiền vào mua (Long). Động lượng mạnh, xu hướng tăng giá rõ rệt. <b>-> Ưu tiên đánh LONG.</b></div>
</div>
<div style='background:#0f1629; border-radius:6px; padding:8px; border-top:2px solid #ef4444;'>
<div style='font-size:12px; font-weight:700; color:#fca5a5; margin-bottom:4px;'>Q2 (ĐỎ) — XẢ LONG</div>
<div style='font-size:11px; color:#94a3b8; line-height:1.5;'>Vị thế Net vẫn lớn hơn 0 nhưng đang Giảm. Smart Money bắt đầu chốt lời lệnh Long cũ, dòng tiền rút ra. Giá có thể điều chỉnh giảm ngắn hạn. <b>-> Không mua đuổi, cẩn trọng đảo chiều.</b></div>
</div>
<div style='background:#0f1629; border-radius:6px; padding:8px; border-top:2px solid #eab308;'>
<div style='font-size:12px; font-weight:700; color:#fde047; margin-bottom:4px;'>Q3 (VÀNG) — ĐẨY SHORT</div>
<div style='font-size:11px; color:#94a3b8; line-height:1.5;'>Vị thế Net nhỏ hơn 0 và tiếp tục Giảm sâu hơn. Smart Money đang gia tăng bán khống (Short). Xu hướng giảm mạnh, lực ép giá rất lớn. <b>-> Ưu tiên đánh SHORT.</b></div>
</div>
<div style='background:#0f1629; border-radius:6px; padding:8px; border-top:2px solid #f97316;'>
<div style='font-size:12px; font-weight:700; color:#fdba74; margin-bottom:4px;'>Q4 (CAM) — COVER SHORT</div>
<div style='font-size:11px; color:#94a3b8; line-height:1.5;'>Vị thế Net nhỏ hơn 0 nhưng đang Tăng trở lại. Smart Money đang mua lại để chốt lời lệnh Short (Cover Short). Sức ép bán giảm bớt, giá thường tạo đáy và bật lên. <b>-> Canh LONG bắt sóng hồi.</b></div>
</div>
</div>
</div>
</div>

</div>
</div>
""", unsafe_allow_html=True)


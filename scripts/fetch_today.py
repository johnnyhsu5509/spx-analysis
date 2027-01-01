import yfinance as yf
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import yf_compat
import guard
import gap_fix
import wilder
import contextlib
import io
import json
import pandas as pd
import os
import sys
from datetime import datetime, timedelta

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(OUT_DIR)

# ---------------------------------------------------------------------------
# 標的設定。SPX 為預設，行為與參數化前完全相同（回歸測試比對過）。
# NDX 為 2026-08-18 新增，與 SPX 兩套並列不分主從。
# 門檻由 calibrate_ndx*.py 校準，不是沿用 VIX 的 16/20 —— 詳見 backtest_ndx.py。
# ---------------------------------------------------------------------------
SYMBOLS = {
    "spx": {
        "index": "^GSPC", "vol": "^VIX", "vol_key": "vix", "label": "SPX",
        "cuts": (16, 20),
        "cut_labels": ("VIX<16（低波動）", "VIX 16-20（中波動）", "VIX>=20（高波動）"),
        "bucket_keys": ("vix_lt16", "vix_16_20", "vix_ge20"),
        "baseline": "regime_baseline.json",
        "outfile": "today_data.txt",
        "breadth": ("RSP", "SPY"),
        "breadth_note": "RSP(等權)/SPY(市值權重);升=廣度好,降=窄化。與指數方向背離時,指數漲勢品質打折",
        "sector": ("SOXX", "SMH", "XLV", "^TNX", "QQQ"),
        "pullback_txt": "-0.75%",
        "default_c": {"BASE_5D": 61.65,
                      "vix": {"vix_lt16": 49.45, "vix_16_20": 63.08, "vix_ge20": 71.15},
                      "trend": {"above_ma200": 56.95, "below_ma200": 75.68},
                      "ext": {"ma20_over3": 60.58, "ma20_normal": 59.89, "ma20_under3": 77.48}},
    },
    "ndx": {
        "index": "^NDX", "vol": "^VXN", "vol_key": "vxn", "label": "NDX",
        "cuts": (18, 28),
        "cut_labels": ("VXN<18（低波動）", "VXN 18-28（中波動）", "VXN>=28（高波動）"),
        "bucket_keys": ("vxn_lt18", "vxn_18_28", "vxn_ge28"),
        "baseline": "ndx_regime_baseline.json",
        "outfile": "ndx_today_data.txt",
        "breadth": ("QQQE", "QQQ"),
        "breadth_note": "QQQE(等權NDX)/QQQ(市值權重);升=廣度好,降=窄化。科技股權重極集中,窄化時指數強度打折更明顯",
        "sector": ("SOXX", "SMH", "XLV", "^TNX"),
        "vol_fallback": "https://cdn.cboe.com/api/global/us_indices/daily_prices/VXN_History.csv",
        "pullback_txt": "-1.00%",
        "default_c": {"BASE_5D": 57.14,
                      "vxn": {"vxn_lt18": 40.36, "vxn_18_28": 61.47, "vxn_ge28": 72.35},
                      "trend": {"above_ma200": 53.46, "below_ma200": 73.68},
                      "ext": {"ma20_over3": 60.74, "ma20_normal": 53.51, "ma20_under3": 73.31}},
    },
}

_argv = [a for a in sys.argv[1:]]
SYM = "spx"
for i, a in enumerate(_argv):
    if a == "--symbol" and i + 1 < len(_argv):
        SYM = _argv[i + 1].strip().lower()
    elif a.startswith("--symbol="):
        SYM = a.split("=", 1)[1].strip().lower()
if SYM not in SYMBOLS:
    print("UNKNOWN SYMBOL: %s (expected one of: %s)" % (SYM, ", ".join(sorted(SYMBOLS))))
    sys.exit(2)
CFG = SYMBOLS[SYM]
VOL_KEY = CFG["vol_key"]
LO_CUT, HI_CUT = CFG["cuts"]
B_LO, B_MID, B_HI = CFG["bucket_keys"]
OUTFILE = CFG["outfile"]
guard.check_ticker(CFG["label"], CFG["index"])   # 設定被改錯時不准抓


def _use_snapshot():
    """Fetch failed: fall back to the Actions-committed snapshot in data/."""
    snap = os.path.join(REPO, "data", OUTFILE)
    try:
        with open(snap, encoding="utf-8") as f:
            d = json.load(f)
        if not d.get("trade_date"):
            return False
        import shutil
        shutil.copy(snap, os.path.join(OUT_DIR, OUTFILE))
        fa = os.path.join(REPO, "data", "fetched_at.txt")
        ts = open(fa).read().strip() if os.path.exists(fa) else "unknown"
        print("OK trade_date=%s close=%s (SNAPSHOT from data/, fetched_at=%s)"
              % (d["trade_date"], d.get("close"), ts))
        print("NOTE: live fetch failed; using GitHub Actions snapshot. Verify trade_date is the expected close.")
        return True
    except Exception:
        return False


# gap_fix 回補紀錄。非空 = 本次輸出含人工回補的日子，下游必須知道（寫進 data_integrity）。
GAP_NOTES = []


def _tail_close_from_30m(ticker, want_day):
    """rule51 尾端補值：ETF 日線落後時，用當日 30m 末根收盤補最後一筆。
    30m 末根不含收盤撮合，會與官方收盤差 1-3 點，故回傳值一律標為 approx。"""
    try:
        raw = yf_compat.download(ticker, period="5d", interval="30m", progress=False)
        if raw is None or raw.empty:
            return None
        if hasattr(raw.columns, "levels"):
            raw.columns = [c[0] if isinstance(c, tuple) else c for c in raw.columns]
        raw = raw.dropna(subset=["Close"])
        sub = raw[raw.index.strftime("%Y-%m-%d") == want_day]
        if sub.empty:
            return None
        return float(sub["Close"].iloc[-1])
    except Exception:
        return None


def _breadth(index_day=None):
    """等權 vs 市值權重比值 = 廣度代理。
    比值上升 = 中小型股同步參與(廣度好)；下降 = 少數權值撐盤(窄化)。
    抓不到不阻斷主流程,回傳 None。

    rule51（2026-09-03 新增）：舊版只取序列末兩筆算變動，**不檢查末日是否與指數對齊**，
    會把前一日的廣度數字靜默當成當日輸出。

    **真正的機制（由 NDX 系統同日獨立查明，機制描述以其為準）**：
    不是「ETF 日線落後」，而是 **Yahoo 日線最新一列的 Close 為 NaN**——
    OHL 與 Volume 都在，只缺 Close。`dropna(subset=["Close"])` 之後那一列整個消失，
    程式取到的「最後一筆」其實是前一日。**不報錯，只靜默回傳昨天的數字。**
    與 gap_fix 處理的「中間缺日」機制不同：中間缺日會被補，**尾端 NaN 不會**。

    2026-09-02 實例：SPX 側 RSP/SPY、NDX 側 QQQ/QQQE/SOXX 同時發生，
    兩套系統都是「察覺 breadth 三個數字與前一日逐字相同」才發現。

    現在一律比對 index_day：不一致時先用 30m 末根補最後一筆，補不到就標 stale 並照實回報。
    """
    eq_sym, cap_sym = CFG["breadth"]
    try:
        rsp = yf_compat.download(eq_sym, period="3mo", progress=False)
        spy = yf_compat.download(cap_sym, period="3mo", progress=False)
        for df in (rsp, spy):
            if hasattr(df.columns, "levels"):
                df.columns = [c[0] if isinstance(c, tuple) else c for c in df.columns]
        rsp, _n1 = gap_fix.patch_missing_days(rsp, eq_sym, log=print)
        spy, _n2 = gap_fix.patch_missing_days(spy, cap_sym, log=print)
        GAP_NOTES.extend(_n1 + _n2)
        r = rsp["Close"].squeeze().dropna()
        p_ = spy["Close"].squeeze().dropna()
        idx = r.index.intersection(p_.index)
        ratio = (r.loc[idx] / p_.loc[idx]).dropna()
        if len(ratio) < 25:
            return None

        # --- rule51：末日對齊檢查 -------------------------------------------
        stale = None
        approx_tail = False
        if index_day:
            last_day = str(ratio.index[-1].date())
            if last_day < index_day:
                r_tail = _tail_close_from_30m(eq_sym, index_day)
                p_tail = _tail_close_from_30m(cap_sym, index_day)
                if r_tail and p_tail:
                    ratio = pd.concat(
                        [ratio, pd.Series({pd.Timestamp(index_day): r_tail / p_tail})]
                    ).sort_index()
                    approx_tail = True
                    print("[breadth] %s/%s daily lagged at %s; tail filled from 30m for %s"
                          % (eq_sym, cap_sym, last_day, index_day))
                else:
                    stale = last_day
                    print("[breadth] WARNING %s/%s daily last=%s but index=%s; 30m fallback failed"
                          % (eq_sym, cap_sym, last_day, index_day))

        cur = float(ratio.iloc[-1])
        d1 = (cur / float(ratio.iloc[-2]) - 1) * 100
        d5 = (cur / float(ratio.iloc[-6]) - 1) * 100
        ma20 = float(ratio.rolling(20).mean().iloc[-1])
        vs20 = (cur / ma20 - 1) * 100
        if d5 >= 0.5:
            read = "廣度擴張（中小型股同步參與）"
        elif d5 <= -0.5:
            read = "廣度窄化（少數權值撐盤，指數強度打折）"
        else:
            read = "廣度中性"
        out = {
            "%s_%s_ratio" % (eq_sym.lower(), cap_sym.lower()): round(cur, 4),
            "chg_1d_pct": round(d1, 2),
            "chg_5d_pct": round(d5, 2),
            "vs_ma20_pct": round(vs20, 2),
            "read": read,
            "note": CFG["breadth_note"]
        }
        # rule51：資料品質標記。stale 時下游必須在報告標明，不得當成當日數字引用。
        out["as_of"] = str(ratio.index[-1].date())
        if approx_tail:
            out["tail_source"] = "30m_approx"
            out["caveat"] = ("ETF 日線落後，最後一筆由 30m 末根補值（不含收盤撮合，與官方收盤約差 1-3 點）。"
                             "1 日變動為近似值；5 日與 vs_MA20 含此近似值")
        if stale:
            out["stale"] = True
            out["caveat"] = ("⚠廣度序列末日 %s 落後指數 %s，且 30m 補值失敗 → "
                             "本區塊全部是前一日的數字，**不得當成當日引用**" % (stale, index_day))
        return out
    except Exception:
        return None


VOL_NOTES = []


def _dl_vol(start, end):
    """下載波動指數日線。起始日若是美國夏令時間開始日，^VIX 固定回空（2027-01-01 查明，2023～2026 四年皆然；
    ^GSPC、^NDX、^VXN 不受影響），補跑也沒用，所以空的就把起始日提早一天再抓。"""
    for s in (start, start - timedelta(days=1)):
        df = yf_compat.download(CFG["vol"], start=s.strftime("%Y-%m-%d"), end=end.strftime("%Y-%m-%d"), progress=False)
        if df is not None and not df.empty:
            break
    return df


def _vol_fallback(vol, index_day):
    """Yahoo 的波動指數日線沒更新到指數資料日時，用編製單位 Cboe 的官方每日歷史檔補上缺的日子
    （2026-11-26 核准；500 個交易日收盤逐日比對與 Yahoo 完全相同）。
    只在設定有 vol_fallback 的標的（NDX 的 ^VXN）啟用；抓不到或官方檔也沒有該日就原樣返回，
    下游照舊標 stale。"""
    url = CFG.get("vol_fallback")
    try:
        have = vol.dropna(subset=["Close"])
        last = str(have.index[-1].date()) if len(have) else ""
        if not url or not index_day or last >= index_day:
            return vol
        import urllib.request
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        txt = urllib.request.urlopen(req, timeout=25).read().decode("utf-8")
        c = pd.read_csv(io.StringIO(txt))
        c.index = pd.to_datetime(c["DATE"], format="%m/%d/%Y")
        c = c[(c.index.strftime("%Y-%m-%d") > last) & (c.index.strftime("%Y-%m-%d") <= index_day)]
        c = c.dropna(subset=["CLOSE"])
        if c.empty or str(c.index[-1].date()) != index_day:
            return vol
        add = pd.DataFrame({"Open": c["OPEN"], "High": c["HIGH"], "Low": c["LOW"], "Close": c["CLOSE"]},
                           index=c.index).astype(float)
        if getattr(have.index, "tz", None) is not None:
            add.index = add.index.tz_localize(have.index.tz)
        days = [str(d.date()) for d in add.index]
        if not VOL_NOTES:
            VOL_NOTES.extend(days)
            print("[vol] %s daily last=%s on Yahoo; %s filled from Cboe official history"
                  % (CFG["vol"], last, ",".join(days)))
        return pd.concat([have, add]).sort_index()
    except Exception as exc:
        print("[vol] Cboe fallback failed: %r" % (exc,))
        return vol


def _market_state(index_day, close):
    """SPX 自己的市場狀態標籤（2026-11-26；定義同 ndx_aux.regime_shadow，不含影子水位）。失敗回 None，不擋主流程。"""
    try:
        import ndx_aux
        c = ndx_aux.cut(ndx_aux.dl(CFG["index"], '400d'), index_day)['Close']
        if str(c.index[-1].date()) != index_day or abs(float(c.iloc[-1]) - close) > 0.01:
            return None
        return ndx_aux.market_state(c)
    except Exception:
        return None


def _amplitude(index_day, close):
    """隔日振幅預報（Phase 3 V2b，2026-10-15 Johnny 核准）。
    A = c × 波動指數/√252；c 與 50% 區間 = 近 252 個「已知結果」交易日的
    (隔日振幅 ÷ 隱含日波動) 中位數與 25/75 分位。訊號日只用到當日為止已知的比值，不偷看。
    另開一次較長的下載（約 1.2 年），不動主流程的指標序列。抓不到不阻斷主流程，回傳 None。"""
    try:
        a_end = datetime.today() + timedelta(days=1)
        a_start = a_end - timedelta(days=450)
        idx = yf_compat.download(CFG["index"], start=a_start.strftime("%Y-%m-%d"), end=a_end.strftime("%Y-%m-%d"), progress=False)
        vol = _dl_vol(a_start, a_end)
        for df in (idx, vol):
            if hasattr(df.columns, "levels"):
                df.columns = [c[0] if isinstance(c, tuple) else c for c in df.columns]
        idx, _ = gap_fix.patch_missing_days(idx, CFG["index"], log=print)
        vol, _ = gap_fix.patch_missing_days(vol, CFG["vol"], log=print)
        vol = _vol_fallback(vol, index_day)
        idx = idx.dropna(subset=["Close"])
        c_, h_, l_ = idx["Close"].squeeze(), idx["High"].squeeze(), idx["Low"].squeeze()
        v_raw = vol["Close"].squeeze().dropna()
        v_ = v_raw.reindex(c_.index).ffill()
        iv = v_ / (252 ** 0.5)
        ratio = ((h_.shift(-1) - l_.shift(-1)) / c_ * 100 / iv).dropna()
        known = ratio.iloc[-252:]
        cc, lo, hi = float(known.median()), float(known.quantile(0.25)), float(known.quantile(0.75))
        iv_now = float(iv.iloc[-1])
        A = cc * iv_now
        rng_pct = (h_ - l_) / c_.shift() * 100
        tr = pd.concat([h_ - l_, (h_ - c_.shift()).abs(), (l_ - c_.shift()).abs()], axis=1).max(axis=1)
        atr_pct = float(tr.ewm(alpha=1 / 14, adjust=False).mean().iloc[-1] / c_.iloc[-1] * 100)
        v_tail = v_.iloc[-252:]
        out = {
            "as_of": str(c_.index[-1].date()),
            "amp_forecast_pct": round(A, 3),
            "amp_forecast_pts": round(A / 100 * close, 1),
            "band_50_pct": [round(lo * iv_now, 3), round(hi * iv_now, 3)],
            "implied_daily_pct": round(iv_now, 3),
            "c": round(cc, 3),
            "c_window": int(len(known)),
            "realized_vs_implied_63d": round(float(ratio.iloc[-63:].median()), 2),
            "vol_pct_1y": round(float((v_tail <= v_tail.iloc[-1]).mean() * 100), 1),
            "r0_rule27_ref_pct": round((float(rng_pct.iloc[-5:].mean()) + atr_pct) / 2, 3),
            "atr14_pct": round(atr_pct, 3),
            "method": "A = c × %s/√252；c 與 50%% 區間 = 近 252 個已知交易日（隔日振幅÷隱含日波動）的中位數與 25/75 分位（Phase 3 V2b 核准）" % CFG["vol"],
        }
        vol_day = str(v_raw.index[-1].date())
        if out["as_of"] != index_day or vol_day != index_day:
            out["stale"] = True
            out["caveat"] = ("⚠振幅序列末日 %s／%s 末日 %s 與指數 %s 不一致，本區塊不得當成當日引用"
                             % (out["as_of"], CFG["vol"], vol_day, index_day))
        elif len(known) < 252:
            out["caveat"] = "c 只用到 %d 個已知交易日（不足 252），可信度較低" % len(known)
        return out
    except Exception as exc:
        print("[amplitude] WARNING computation failed: %r" % (exc,))
        return None


def _daily_pair(ticker, days):
    try:
        df = yf_compat.download(ticker, period="1mo", progress=False)
        if hasattr(df.columns, "levels"):
            df.columns = [c[0] if isinstance(c, tuple) else c for c in df.columns]
        c = df["Close"].squeeze().dropna()
        c = pd.Series(c.values, index=c.index.strftime("%Y-%m-%d"))
        prev, cur = (float(c[d]) for d in days)
        nd = 3 if ticker == "^TNX" else 2
        return {"close": round(cur, nd), "prev_close": round(prev, nd),
                "change_pct": round((cur - prev) / prev * 100, 2)}
    except Exception:
        return None


def _sector_daily(days):
    """todo2：類股與 10Y 日線收盤，取指數前收日與當日（days）兩筆；任一筆缺 = 該代號 null 並列入 stale，全部缺 = None。"""
    rows = {t: _daily_pair(t, days) for t in CFG["sector"]}
    stale = [t for t, v in rows.items() if v is None]
    if len(stale) == len(rows):
        return None
    out = {"as_of": days[-1], **rows}
    if stale:
        out["stale"] = stale
        out["caveat"] = ("⚠%s 缺 %s 或 %s 的日線收盤（抓不到或未對齊指數），該代號為 null，不得以 0 或中性代入"
                         % ("、".join(stale), days[0], days[1]))
    return out


SEMIS_CHAIN = ("^SOX", "SOXX", "SMH")
SEMIS_PP = 1.0


def _semis_one(ticker, days):
    """單一半導體代號的日線摘要。日線末列 Close 為 NaN 時沿用 rule51：用當日 30m 末根補並標 approx。失敗 → None。
    yf_compat 失敗重試時會 print 一行；這裡吞掉，維持 stdout 與舊版逐字相同（回歸測試要求）。"""
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            df = yf_compat.download(ticker, period="1y", progress=False)
            if df is None or df.empty:
                return None
            if hasattr(df.columns, "levels"):
                df.columns = [c[0] if isinstance(c, tuple) else c for c in df.columns]
            c = df["Close"].squeeze().dropna()
            c = pd.Series([float(x) for x in c.values], index=c.index.strftime("%Y-%m-%d"))
            prev_day, day = days
            c = c[c.index <= day]
            if len(c) < 30 or prev_day not in c.index:
                return None
            approx = False
            if c.index[-1] != day:
                tail = _tail_close_from_30m(ticker, day)
                if tail is None:
                    return None
                c = pd.concat([c, pd.Series({day: float(tail)})])
                approx = True
        cur, prev = float(c[day]), float(c[prev_day])
        n = len(c)
        out = {"close": round(cur, 2), "prev_close": round(prev, 2), "change_pct": round((cur - prev) / prev * 100, 2),
               "chg_5d_pct": round((cur / float(c.iloc[-6]) - 1) * 100, 2) if n >= 6 else None,
               "vs_ma20_pct": round((cur / float(c.iloc[-20:].mean()) - 1) * 100, 2) if n >= 20 else None,
               "vs_ma200_pct": round((cur / float(c.iloc[-200:].mean()) - 1) * 100, 2) if n >= 200 else None}
        if approx:
            out["tail_source"] = "30m_approx"
        return out
    except Exception:
        return None


def _semis_daily(days, idx_chg):
    """依序 ^SOX（指數）、SOXX、SMH；第一個成功的當 basis，其餘列 alt 供交叉核對；全失敗 → None（不得以 0 代入）。只描述強弱，不產生部位指令。"""
    try:
        rows = {t: _semis_one(t, days) for t in SEMIS_CHAIN}
        basis = next((t for t in SEMIS_CHAIN if rows[t]), None)
        if basis is None:
            return None
        b = rows[basis]
        pp = round(b["change_pct"] - idx_chg, 2)
        read = ("半導體領跌（落後指數 ≥1.0pp）" if pp <= -SEMIS_PP else
                "半導體領漲（領先指數 ≥1.0pp）" if pp >= SEMIS_PP else "半導體與指數同步（差距 <1.0pp）")
        out = {"as_of": days[-1], "basis": basis, **b, "vs_index_pp": pp, "read": read,
               "alt": {t: {k: v for k, v in rows[t].items() if k in ("close", "change_pct", "tail_source")}
                       for t in SEMIS_CHAIN if t != basis and rows[t]},
               "missing": [t for t in SEMIS_CHAIN if not rows[t]]}
        if "tail_source" in b:
            out["caveat"] = "%s 日線末列缺 Close，最後一筆由 30m 末根補值（與官方收盤約差 1-3 點）；1 日與 5 日變動為近似值" % basis
        return out
    except Exception:
        return None


end = datetime.today() + timedelta(days=1)
start = end - timedelta(days=300)

try:
    raw_spx = yf_compat.download(CFG["index"], start=start.strftime("%Y-%m-%d"), end=end.strftime("%Y-%m-%d"), progress=False)
    raw_vix = _dl_vol(start, end)
except Exception as exc:
    if _use_snapshot():
        sys.exit(0)
    print("FETCH FAILED (network/yfinance): %r" % (exc,))
    print("today_data.txt left UNCHANGED. Check egress allowlist:")
    print("  query1.finance.yahoo.com / query2.finance.yahoo.com / fc.yahoo.com")
    sys.exit(1)

if raw_spx is None or raw_spx.empty:
    if _use_snapshot():
        sys.exit(0)
    print("FETCH FAILED: empty dataframe for %s (blocked or no data)" % CFG["index"])
    print("today_data.txt left UNCHANGED. Check egress allowlist:")
    print("  query1.finance.yahoo.com / query2.finance.yahoo.com / fc.yahoo.com")
    sys.exit(1)

if hasattr(raw_spx.columns, 'levels'):
    raw_spx.columns = [c[0] if isinstance(c, tuple) else c for c in raw_spx.columns]
if hasattr(raw_vix.columns, 'levels'):
    raw_vix.columns = [c[0] if isinstance(c, tuple) else c for c in raw_vix.columns]

# 缺日回補（2026-09-01 新增）。Yahoo 日線曾整天遺失 2026-08-28，而 30m 完整存在；
# 舊版不會報錯，但 MA/RSI/MACD/BB/KD/ATR 與 prev_close 全部靜默錯位一天。
raw_spx, _gs = gap_fix.patch_missing_days(raw_spx, CFG["index"], log=print)
raw_vix, _gv = gap_fix.patch_missing_days(raw_vix, CFG["vol"], log=print)
GAP_NOTES.extend(_gs + _gv)

# Yahoo 常在最新一列給「未結算」資料：只有 Volume、OHLC 全 NaN。
# 不濾掉的話 close 會是 nan，而舊版完整性檢查只看 trade_date 是否存在，
# 會回報 OK 並把 nan 寫進資料檔，下游全部污染且不報錯。
_before = len(raw_spx)
raw_spx = raw_spx.dropna(subset=["Close"])
_dropped = _before - len(raw_spx)
if _dropped:
    print("[fetch] dropped %d unsettled row(s) with NaN Close (Yahoo partial data)" % _dropped)
if raw_spx.empty:
    if _use_snapshot():
        sys.exit(0)
    print("FETCH FAILED: every row has NaN Close for %s; %s left UNCHANGED"
          % (CFG["index"], OUTFILE))
    sys.exit(1)
raw_vix = raw_vix.dropna(subset=["Close"])
raw_vix = _vol_fallback(raw_vix, str(raw_spx.index[-1].date()))

spx_close = raw_spx["Close"].squeeze()
spx_open = raw_spx["Open"].squeeze()
spx_high = raw_spx["High"].squeeze()
spx_low = raw_spx["Low"].squeeze()
spx_vol = raw_spx["Volume"].squeeze()

result = {}

if not spx_close.empty:
    close = float(spx_close.iloc[-1])
    prev_close = float(spx_close.iloc[-2])
    change_pct = (close - prev_close) / prev_close * 100

    def sma(n):
        return float(spx_close.rolling(n).mean().iloc[-1])

    delta = spx_close.diff()
    gain = delta.clip(lower=0).rolling(14).mean()
    loss = (-delta.clip(upper=0)).rolling(14).mean()
    rsi = float(100 - 100 / (1 + (gain / loss).iloc[-1]))

    ema12 = spx_close.ewm(span=12).mean()
    ema26 = spx_close.ewm(span=26).mean()
    macd_line = ema12 - ema26
    signal_line = macd_line.ewm(span=9).mean()

    bb_mid = spx_close.rolling(20).mean()
    bb_std = spx_close.rolling(20).std()
    bb_upper = float((bb_mid + 2*bb_std).iloc[-1])
    bb_lower = float((bb_mid - 2*bb_std).iloc[-1])
    bb_pct = (close - bb_lower) / (bb_upper - bb_lower) * 100 if (bb_upper - bb_lower) > 0 else 50

    low14 = spx_low.rolling(14).min()
    high14 = spx_high.rolling(14).max()
    rsv = (spx_close - low14) / (high14 - low14) * 100
    k = rsv.ewm(com=2).mean()
    d = k.ewm(com=2).mean()

    recent = []
    n = min(5, len(spx_close))
    for i in range(n):
        idx = -(n - i)
        recent.append({
            "date": str(raw_spx.index[idx].date()),
            "open": round(float(spx_open.iloc[idx]), 2),
            "high": round(float(spx_high.iloc[idx]), 2),
            "low": round(float(spx_low.iloc[idx]), 2),
            "close": round(float(spx_close.iloc[idx]), 2),
            "volume": int(spx_vol.iloc[idx])
        })

    vix_close = raw_vix["Close"].squeeze()
    vix_val = float(vix_close.iloc[-1]) if not vix_close.empty else 0

    # === Regime 分類 ===
    # 歷史拉回率由 backtest.py / backtest_ndx.py 產出並存入 docs/*regime_baseline.json，
    # 此處直接讀取。每季重跑即自動更新，無需手改本檔。缺檔時用內建 fallback。
    # 定義：5日內盤中低點 <= 訊號日收盤 -0.75%(SPX) / -1.00%(NDX)；
    #       超額 = 該 regime 拉回率 - 全體基準率。
    #       NDX 用較寬的門檻是因為其日波動為 SPX 的 1.25-1.37 倍，
    #       沿用 -0.75% 會讓兩套系統的機率不可比。
    DEFAULT_C = CFG["default_c"]
    try:
        with open(os.path.join(REPO, "docs", CFG["baseline"]), encoding="utf-8") as bf:
            C = json.load(bf).get("fetch_today_constants", DEFAULT_C)
    except Exception:
        C = DEFAULT_C

    BASE_5D = C["BASE_5D"]
    ma20_v = sma(20)
    ma200_v = sma(200)
    ma20_ext = (close - ma20_v) / ma20_v * 100

    lab_lo, lab_mid, lab_hi = CFG["cut_labels"]
    if vix_val < LO_CUT:
        vix_reg, vix_rate = lab_lo, C[VOL_KEY][B_LO]
    elif vix_val < HI_CUT:
        vix_reg, vix_rate = lab_mid, C[VOL_KEY][B_MID]
    else:
        vix_reg, vix_rate = lab_hi, C[VOL_KEY][B_HI]

    if close >= ma200_v:
        trend_reg, trend_rate = "%s 在 MA200 之上（多頭結構）" % CFG["label"], C["trend"]["above_ma200"]
    else:
        trend_reg, trend_rate = "%s 在 MA200 之下（空頭結構）" % CFG["label"], C["trend"]["below_ma200"]

    if ma20_ext >= 3:
        ext_reg, ext_rate = "距 MA20 +3% 以上（過度延伸）", C["ext"]["ma20_over3"]
    elif ma20_ext <= -3:
        ext_reg, ext_rate = "距 MA20 -3% 以下（深跌）", C["ext"]["ma20_under3"]
    else:
        ext_reg, ext_rate = "距 MA20 +/-3% 內（正常）", C["ext"]["ma20_normal"]

    regime_avg = round((vix_rate + trend_rate + ext_rate) / 3, 1)
    regime = {
        "base_5d_pullback": BASE_5D,
        VOL_KEY: {"regime": vix_reg, "pullback_5d": vix_rate, "vs_base": round(vix_rate - BASE_5D, 1)},
        "trend": {"regime": trend_reg, "pullback_5d": trend_rate, "vs_base": round(trend_rate - BASE_5D, 1)},
        "ma20_ext": {"regime": ext_reg, "pullback_5d": ext_rate, "vs_base": round(ext_rate - BASE_5D, 1), "ext_pct": round(ma20_ext, 2)},
        "regime_avg_5d": regime_avg,
        "regime_avg_vs_base": round(regime_avg - BASE_5D, 1)
    }

    # === 1D regime（Phase 3 核准，2026-10-15）===
    # 拉回定義同 5D，視野改為「隔日」。常數由 backtest*.py 的 fetch_today_constants_1d 提供；
    # baseline 尚未重算（無 1D 常數）時輸出 None，不用內建值，避免與 5D 混用。
    try:
        with open(os.path.join(REPO, "docs", CFG["baseline"]), encoding="utf-8") as bf:
            C1 = json.load(bf).get("fetch_today_constants_1d")
    except Exception:
        C1 = None
    if C1:
        vb = B_LO if vix_val < LO_CUT else (B_MID if vix_val < HI_CUT else B_HI)
        tb = "above_ma200" if close >= ma200_v else "below_ma200"
        eb = "ma20_over3" if ma20_ext >= 3 else ("ma20_under3" if ma20_ext <= -3 else "ma20_normal")
        r1 = {VOL_KEY: C1[VOL_KEY][vb], "trend": C1["trend"][tb], "ext": C1["ext"][eb]}
        avg1 = round(sum(r1.values()) / 3, 1)
        regime["horizon_1d"] = {
            "base_1d_pullback": C1["BASE_1D"],
            VOL_KEY: {"pullback_1d": r1[VOL_KEY], "vs_base": round(r1[VOL_KEY] - C1["BASE_1D"], 1)},
            "trend": {"pullback_1d": r1["trend"], "vs_base": round(r1["trend"] - C1["BASE_1D"], 1)},
            "ma20_ext": {"pullback_1d": r1["ext"], "vs_base": round(r1["ext"] - C1["BASE_1D"], 1)},
            "regime_avg_1d": avg1,
            "regime_avg_vs_base": round(avg1 - C1["BASE_1D"], 1),
        }
    else:
        regime["horizon_1d"] = None

    result = {
        "trade_date": str(raw_spx.index[-1].date()),
        "close": round(close, 2),
        "open": round(float(spx_open.iloc[-1]), 2),
        "high": round(float(spx_high.iloc[-1]), 2),
        "low": round(float(spx_low.iloc[-1]), 2),
        "volume": int(spx_vol.iloc[-1]),
        "prev_close": round(prev_close, 2),
        "change_pct": round(change_pct, 2),
        VOL_KEY: round(vix_val, 2),
        "ma5": round(sma(5), 2),
        "ma20": round(sma(20), 2),
        "ma50": round(sma(50), 2),
        "ma200": round(sma(200), 2),
        "rsi": round(rsi, 2),
        "macd_hist": round(float((macd_line - signal_line).iloc[-1]), 2),
        "macd_line": round(float(macd_line.iloc[-1]), 2),
        "signal": round(float(signal_line.iloc[-1]), 2),
        "bb_upper": round(bb_upper, 2),
        "bb_lower": round(bb_lower, 2),
        "bb_pct": round(bb_pct, 1),
        "kd_k": round(float(k.iloc[-1]), 2),
        "kd_d": round(float(d.iloc[-1]), 2),
        "breadth": _breadth(str(raw_spx.index[-1].date())),
        "regime": regime,
        "amplitude": _amplitude(str(raw_spx.index[-1].date()), close),
        "recent_5": recent
    }
    # 缺日回補紀錄。有值 = 本份資料含人工回補的交易日，分析時必須在報告標明。
    if GAP_NOTES:
        result["data_integrity"] = {
            "status": "PATCHED",
            "patched_days": GAP_NOTES,
            "note": "Yahoo 日線缺日已由 gap_fix.py 回補（依據：該日 30m 有資料 = 確實有交易）。"
                    "分析報告必須標明本次使用了回補資料。"
        }
    if VOL_NOTES:
        result["vol_fallback"] = {
            "source": "Cboe official daily history (VXN_History.csv)",
            "days": list(VOL_NOTES),
            "note": "Yahoo 的 %s 日線未更新到資料日，%s 的值取自 Cboe 官方每日歷史檔（編製單位）。"
                    "分析報告的資料註記必須寫明。" % (CFG["vol"], "、".join(VOL_NOTES)),
        }
    if SYM == "spx":
        ms = _market_state(str(raw_spx.index[-1].date()), close)
        if ms:
            result["market_state"] = ms
    # 每份輸出都蓋上 symbol，供下游 guard.require_symbol 驗證來源（兩套皆蓋）
    guard.stamp(result, CFG["label"])
    # todo3：Wilder RSI 與 Cutler（rsi 欄位）背離旗標，一律附加在既有欄位之後
    wilder_s = wilder.rsi(spx_close)
    w_last = float(wilder_s.iloc[-1])
    result["wilder_rsi"] = round(w_last, 2) if w_last == w_last else None
    result["rsi_method_divergence"] = wilder.divergence(100 - 100 / (1 + gain / loss), wilder_s)
    result["sector_daily"] = _sector_daily([str(d.date()) for d in raw_spx.index[-2:]])
    result["semis_daily"] = _semis_daily([str(d.date()) for d in raw_spx.index[-2:]], change_pct)
    # 最近幾個交易日（最多 15，視抓到的歷史長度，通常約 7）的收盤與 MA200：漏跑日補判水位用（2026-12-23，mech_lib.missed_report）；只供提醒，不改今日水位判定
    _m200 = spx_close.rolling(200).mean()
    result["gate_levels"] = [{"date": str(d.date()), "close": round(float(spx_close[d]), 2), "ma200": round(float(_m200[d]), 2)}
                             for d in raw_spx.index[-15:] if _m200[d] == _m200[d]]

if not result or not result.get("trade_date"):
    print("FETCH FAILED: no trade_date computed; %s left UNCHANGED" % OUTFILE)
    sys.exit(1)

# 完整性把關：close 為 NaN 代表抓到未結算/殘缺資料，寫出去會靜默污染下游。
# 舊版只檢查 trade_date，NaN 會一路寫進檔案並回報 OK（2026-08-18 實際發生）。
_bad = [k for k in ("close", "open", "high", "low", "prev_close", "ma5", "ma20")
        if result.get(k) is None or result.get(k) != result.get(k)]
if _bad:
    print("FETCH FAILED: NaN/missing in %s for %s; %s left UNCHANGED"
          % (",".join(_bad), CFG["label"], OUTFILE))
    print("CAUSE: Yahoo returned unsettled rows. Retry later, or use the data/ snapshot.")
    sys.exit(1)

# 波動指數抓不到時舊版會寫成 0 並回報 OK，低波動分類跟著判錯（2027-01-01 實際發生）。
if not result.get(VOL_KEY, 0) > 0:
    print("FETCH FAILED: %s missing (0/NaN) for %s; %s left UNCHANGED" % (CFG["vol"], CFG["label"], OUTFILE))
    sys.exit(1)

with open(os.path.join(OUT_DIR, OUTFILE), "w", encoding="utf-8") as f:
    json.dump(result, f, ensure_ascii=False, indent=2)

# 寫完立刻交叉檢查：兩套的資料檔不可有相同收盤（相同＝互相覆寫）
guard.cross_check(OUT_DIR)

print("OK symbol=%s trade_date=%s close=%s"
      % (CFG["label"], result.get("trade_date"), result.get("close")))

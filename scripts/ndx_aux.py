"""NDX 每日輔助數據：一支帶參數的腳本，取代每天複製一份的 _ndx_aux_MMDD.py。

  python3 scripts/ndx_aux.py [--today scripts/ndx_today_data.txt] [--spx-last docs/last_analysis.json] [--out scripts/ndx_aux.json]

輸出直接當 daily_run.py 的 --aux：volatility_scale／breadth／sector／macro 四塊（原樣搬進 ndx_last_analysis），外加
  facts    模型原本手算的數字：跳空、收盤位置、量比、均線斜率與交叉、連續天數、費波回撤、60 日新高低、宏觀前值、30 分 K
  futures  NQ／ES 最新價對資料日結算的漲跌，並換算成幾個 A（隱含開盤距前收 ÷ A）
  spx_news SPX 同一資料日已做過的新聞檢索（rule49 共用；SPX 還沒跑或基準日不同就是 null）
每一條序列都截到資料日為止（週日晚間期貨盤的新列不會被當成資料日的值）；截完最後一列不是資料日的，列進 facts.stale。
指標（RSI／MACD／布林／KD）不在這裡重算（rule33），一律讀 ndx_today_data.txt。不 print 中文。
"""
import argparse
import io
import json
import os
import urllib.request

import pandas as pd
import yfinance as yf

HERE = os.path.dirname(os.path.abspath(__file__))
FIB = (0.236, 0.382, 0.5, 0.618)
CBOE_VXN = 'https://cdn.cboe.com/api/global/us_indices/daily_prices/VXN_History.csv'
MACRO = (('tnx', '^TNX'), ('vix', '^VIX'), ('vxn', '^VXN'), ('dxy', 'DX-Y.NYB'), ('wti', 'CL=F'), ('brent', 'BZ=F'))


def dl(t, period='60d', interval='1d'):
    d = yf.download(t, period=period, interval=interval, progress=False, auto_adjust=False)
    if isinstance(d.columns, pd.MultiIndex):
        d.columns = d.columns.get_level_values(0)
    return d.dropna(subset=['Close'])


def vxn_close(period, day, src):
    """^VXN 收盤序列（截到資料日）。Yahoo 沒更新到資料日時，缺的日子用 Cboe 官方每日歷史檔補上（與 fetch_today.py 同一來源），補了哪幾天記進 src。"""
    x = cut(dl('^VXN', period), day)['Close']
    last = str(x.index[-1].date())
    if last >= day:
        return x
    try:
        req = urllib.request.Request(CBOE_VXN, headers={'User-Agent': 'Mozilla/5.0'})
        c = pd.read_csv(io.StringIO(urllib.request.urlopen(req, timeout=25).read().decode('utf-8')))
        c.index = pd.to_datetime(c['DATE'], format='%m/%d/%Y')
        k = c.index.strftime('%Y-%m-%d')
        add = c[(k > last) & (k <= day)]['CLOSE'].dropna().astype(float)
        if add.empty or str(add.index[-1].date()) != day:
            return x
        if x.index.tz is not None:
            add.index = add.index.tz_localize(x.index.tz)
        src[:] = [str(d.date()) for d in add.index]
        return pd.concat([x, add]).sort_index()
    except Exception:
        return x


def cut(d, day):
    return d[d.index.strftime('%Y-%m-%d') <= day]


def streak(flags):
    n = 0
    for f in reversed(list(flags)):
        if not f:
            break
        n += 1
    return n


def fib(h, l, day):
    """近 60 個交易日的最高點與其後最低點（下跌段）；最高點就在資料日時改取其前最低點（上漲段）。回撤位從波段終點往回算。"""
    w = h.tail(60)
    hi_d = w.idxmax()
    if str(hi_d.date()) < day:
        seg = l[l.index >= hi_d]
        lo_d, kind = seg.idxmin(), 'down'
        hi, lo = float(w.max()), float(seg.min())
        lv = {f'r{int(f * 1000)}': round(lo + f * (hi - lo)) for f in FIB}
    else:
        seg = l.tail(60)
        lo_d, kind = seg.idxmin(), 'up'
        hi, lo = float(w.max()), float(seg.min())
        lv = {f'r{int(f * 1000)}': round(hi - f * (hi - lo)) for f in FIB}
    return {'kind': kind, 'high': round(hi, 2), 'high_date': str(hi_d.date()), 'low': round(lo, 2), 'low_date': str(lo_d.date()), **lv}


BUF = 0.02


def regime_shadow(c, ma50, ma200):
    """市場狀態標籤＋影子水位（2026-11-26 核准「加進報告當影子記錄」；回測見 100_Todo/projects/ndx_regime_staged_backtest_20261126）。
    只讀價格、從頭重播，不存狀態、不寫帳本；不取代 prc-014 的現行水位。
    影子水位：收盤 < MA200×0.98 → 50%，收盤 > MA200×1.02 → 100%，中間維持前一日；50% 期間若收盤在 MA200 下且
    （MA200 低於 20 日前 或 MA50 < MA200）→ 25%。
    狀態：熊市＝收盤在 MA200 下且（MA200 低於 20 日前 或 距一年高 ≤ −20%）；多頭＝收盤 > MA200×1.02 且距一年高 > −8%；其餘為修正。"""
    hi = c.rolling(252, min_periods=60).max()
    dd = (c / hi - 1) * 100
    half, state, rows = None, None, []
    for i in range(len(c)):
        m, x = ma200.iloc[i], float(c.iloc[i])
        if m != m:
            continue
        m = float(m)
        down = m < float(ma200.iloc[i - 20]) if ma200.iloc[i - 20] == ma200.iloc[i - 20] else False
        death = float(ma50.iloc[i]) < m
        if half is None:
            half, state = x < m, ('修正' if x < m or dd.iloc[i] <= -10 else '多頭')
        if x < m * (1 - BUF):
            half = True
        elif x > m * (1 + BUF):
            half = False
        pct = 25 if (half and x < m and (down or death)) else 50 if half else 100
        if x < m and (down or dd.iloc[i] <= -20):
            state = '熊市'
        elif x > m * (1 + BUF) and dd.iloc[i] > -8:
            state = '多頭'
        elif x < m or dd.iloc[i] <= -10 or state == '熊市':
            state = '修正'
        rows.append((str(c.index[i].date()), state, pct, down, death))
    day, state, pct, down, death = rows[-1]
    since = next(r[0] for k, r in enumerate(rows) if all(q[1] == state for q in rows[k:]))
    psince = next(r[0] for k, r in enumerate(rows) if all(q[2] == pct for q in rows[k:]))
    x, m, h = float(c.iloc[-1]), float(ma200.iloc[-1]), float(hi.iloc[-1])
    slope = (m / float(ma200.iloc[-21]) - 1) * 100
    gap = (float(ma50.iloc[-1]) / m - 1) * 100
    f = lambda v: f'{v:,.0f}'
    md = lambda d: f'{int(d[5:7])}/{int(d[8:10])}'
    line = (f"市場狀態：{state}（自 {md(since)}）｜距一年高點 {dd.iloc[-1]:+.1f}%、距 200 日線 {(x / m - 1) * 100:+.1f}%、"
            f"200 日線{'下彎' if down else '仍上升'}（20 日 {slope:+.1f}%）、50 日線{'已跌破' if death else '高於'} 200 日線（{gap:+.1f}%）")
    line2 = (f"影子水位（往下一段＋2% 緩衝，只記錄、不是現行規則）：{pct}%（自 {md(psince)}）｜"
             f"減到 25%：收盤在 200 日線下且 200 日線下彎或 50 日線跌破 200 日線｜加回 100%：收盤 > {f(m * (1 + BUF))}｜"
             f"狀態轉熊市：收盤 ≤ {f(h * 0.8)}（距高點 −20%）或 200 日線下彎")
    ma60 = c.rolling(60).mean()
    q, up = float(ma60.iloc[-1]), (c > ma60)
    k = len(up) - 1
    while k > 0 and ma60.iloc[k - 1] == ma60.iloc[k - 1] and bool(up.iloc[k - 1]) == bool(up.iloc[-1]):
        k -= 1
    qsince, above = str(c.index[k].date()), bool(up.iloc[-1])
    cross = ('reclaim' if above else 'lost') if (qsince == day and k > 0) else None
    line3 = ((f"⚠️ 今日{'站回' if above else '跌破'}季線｜" if cross else '')
             + f"季線（60 日線）{f(q)}｜收盤在{'上方' if above else '下方'} {(x / q - 1) * 100:+.1f}%（自 {md(qsince)}）｜"
             f"季線近 5 日 {(q / float(ma60.iloc[-6]) - 1) * 100:+.1f}%｜" + (f"跌破：收盤 < {f(q)}" if above else f"站回：收盤 > {f(q)}"))
    return {'as_of': day, 'state': state, 'state_since': since, 'shadow_target_pct': pct, 'shadow_since': psince,
            'ma60': round(q, 2), 'above_ma60': above, 'ma60_side_since': qsince, 'ma60_cross': cross, 'line_ma60': line3,
            'dd_from_1y_high_pct': round(float(dd.iloc[-1]), 2), 'high_1y': round(h, 2), 'ma200': round(m, 2),
            'ma200_20d_chg_pct': round(slope, 2), 'ma200_falling': bool(down), 'ma50_vs_ma200_pct': round(gap, 2), 'death_cross': bool(death),
            'levels': {'bear_if_close_le': round(h * 0.8), 'shadow_100_if_close_gt': round(m * (1 + BUF)), 'shadow_50_if_close_lt': round(m * (1 - BUF))},
            'line': line, 'line_shadow': line2,
            'note': '固定定義、由價格重播得出；狀態描述風險環境，不預測方向（歷史上熊市狀態之後 60 日上漲仍占 61%，但最差一成為 −24.5%）。影子水位不取代現行部位水位（prc-014）',
            'legend': ['狀態三種：多頭＝站穩 200 日線上方、離高點不到 8%；熊市＝在 200 日線下方，而且 200 日線開始往下或已從高點跌 20%；修正＝介於兩者之間（跌了一段，但長期趨勢還沒轉壞）',
                       '200 日線＝過去約十個月的平均價，代表長期趨勢；50 日線＝過去約兩個半月的平均價，代表中期趨勢',
                       '影子水位＝一條試跑中的規則算出的持股比例，只記錄、不執行；實際照的仍是報告最後的「部位水位」',
                       '怎麼讀價位：收盤跌到「轉熊市」價以下，狀態改叫熊市；收盤漲過「加回 100%」價，影子水位回到滿倉；影子 25% 要等長期趨勢真的轉弱（200 日線往下，或 50 日線跌破 200 日線）才出現',
                       '狀態不預測明天漲跌，只說明現在的風險環境：熊市狀態下壞情況會深很多']}


SPLIT = '2026-11-25'
CMP_START = '2020-01-01'   # 比較用歷史的固定起點：不能用 400d 這種滑動視窗，約 2027/9 起會涵蓋不到 SPLIT 前的 MA200


def rule_compare(c, ma50, ma200, who='NDX', since=SPLIT):
    """現行水位（prc-014）vs 影子水位：自 11/26 報告開始記錄影子起（以 11/25 收盤為起點）的累計報酬。
    2026-12-19 Johnny 要求加進每日簡報；只是比較，不改任何規則。判定式照 position_level 與 regime_shadow 重播；
    t 日收盤訊號、t+1 日收盤執行；空出的部位不計利息，不含股息與交易成本。
    歷史不夠長（起點前兩個交易日還沒有 MA200）或起點之後沒有資料就丟 ValueError，不給錯的數字。"""
    keep = c.index.strftime('%Y-%m-%d') > since
    first = int(keep.argmax()) if keep.any() else -1
    if first < 2:
        raise ValueError('no data around split date')
    if ma200.iloc[first - 2] != ma200.iloc[first - 2]:
        raise ValueError('history too short for MA200 at split date')
    cur, sh, half = [], [], None
    for i in range(len(c)):
        m, x = ma200.iloc[i], float(c.iloc[i])
        if m != m:
            cur.append(1.0)
            sh.append(1.0)
            continue
        m = float(m)
        down = m < float(ma200.iloc[i - 20]) if ma200.iloc[i - 20] == ma200.iloc[i - 20] else False
        death = float(ma50.iloc[i]) < m
        if half is None:
            half = x < m
        if x < m * (1 - BUF):
            half = True
        elif x > m * (1 + BUF):
            half = False
        cur.append(1.0 if x > m else .5)
        sh.append(.25 if (half and x < m and (down or death)) else .5 if half else 1.0)
    r = c.pct_change()
    cum = lambda e: (float((1 + r[keep] * pd.Series(e, index=c.index).shift(2)[keep]).prod()) - 1) * 100
    a, b = round(cum(cur), 1) + 0.0, round(cum(sh), 1) + 0.0
    pa, pb = round(cur[-1] * 100), round(sh[-1] * 100)
    line = (f"兩套水位比較（{who} 自己的價格；自 11/26 影子開始記錄起累計，t+1 收盤執行、空出現金不計息）："
            f"現行 {a:+.1f}%｜影子 {b:+.1f}%｜影子{'領先' if b >= a else '落後'} {abs(b - a):.1f} 個百分點｜目前 現行 {pa}%／影子 {pb}%")
    return {'since': since, 'as_of': str(c.index[-1].date()), 'days': int(keep.sum()), 'current_pct': round(a, 2), 'shadow_pct': round(b, 2),
            'diff_pp': round(b - a, 2), 'current_now': pa, 'shadow_now': pb, 'line': line}


def compare_block(ticker, c, who):
    """抓固定起點的長歷史算 rule_compare；長歷史抓不到或最後一筆和 c 對不上，就退回 c（仍要過歷史長度檢查）。
    都不行時 line 寫明今日無法計算，不默默消失、也不給錯的數字。"""
    day, err = str(c.index[-1].date()), None
    def far():
        d = yf.download(ticker, start=CMP_START, interval='1d', progress=False, auto_adjust=False)
        if isinstance(d.columns, pd.MultiIndex):
            d.columns = d.columns.get_level_values(0)
        x = cut(d.dropna(subset=['Close']), day)['Close']
        if str(x.index[-1].date()) != day or abs(float(x.iloc[-1]) - float(c.iloc[-1])) > 0.01:
            raise ValueError('long history does not end on the same close')
        if len(c) >= 200 and abs(float(x.iloc[-200:].mean()) - float(c.iloc[-200:].mean())) > 0.01:
            raise ValueError('long history has a different MA200 (missing or revised rows)')
        return x
    for get in (far, lambda: c):
        try:
            x = get()
            return rule_compare(x, x.rolling(50).mean(), x.rolling(200).mean(), who)
        except Exception as ex:
            err = err or f'{type(ex).__name__}: {ex}'
    return {'since': SPLIT, 'as_of': day, 'error': err, 'line': f'兩套水位比較（{who}）：今日無法計算（歷史資料不足或抓取失敗），明天會再重算'}


def market_state(c):
    """只有狀態標籤、不含影子水位（SPX 報告用，2026-11-26）。定義同 regime_shadow；歷史統計只在 NDX 上驗證過。"""
    r = regime_shadow(c, c.rolling(50).mean(), c.rolling(200).mean())
    lg = r['legend']
    for k in ('shadow_target_pct', 'shadow_since', 'line_shadow'):
        r.pop(k)
    bear, bull = round(r['high_1y'] * 0.8), round(max(r['ma200'] * (1 + BUF), r['high_1y'] * 0.92))
    r['levels'] = {'bear_if_close_le': bear, 'bull_if_close_gt': bull}
    r['line_levels'] = f"狀態轉熊市：收盤 ≤ {bear:,}（距高點 −20%）或 200 日線下彎｜狀態回多頭：收盤 > {bull:,}（站上 200 日線 2% 以上且距高點不到 8%）"
    r['rule_compare'] = compare_block('^GSPC', c, 'SPX')
    r['line_compare'] = r['rule_compare']['line']
    r['note'] = '定義與 NDX 報告相同，由 SPX 自己的價格重播得出；狀態描述風險環境，不預測方向。歷史統計只在 NDX 上驗證過，SPX 尚未回測'
    r['legend'] = [lg[0], lg[1], lg[4], '和 NDX 報告的狀態並排看：兩邊都轉弱＝整個大盤在跌；只有 NDX 轉弱＝主要是科技股在跌']
    return r


def build(td, spx=None):
    if td.get('symbol') != 'NDX':
        raise SystemExit('today_data 不是 NDX')
    day, C, am = td['trade_date'], td['close'], td['amplitude']
    stale = []
    n = cut(dl('^NDX', '400d'), day)
    if str(n.index[-1].date()) != day or abs(float(n['Close'].iloc[-1]) - C) > 0.01:
        raise SystemExit(f'^NDX 日線最後一列 {n.index[-1].date()} 與 today_data {day}／收盤對不上')
    o, h, l, c, v = (n[k] for k in ('Open', 'High', 'Low', 'Close', 'Volume'))
    ma = {k: c.rolling(k).mean() for k in (5, 20, 50, 200)}
    if abs(float(ma[200].iloc[-1]) - td['ma200']) > 0.01:
        raise SystemExit('MA200 與 today_data 不一致')
    vol20 = float(v.iloc[-21:-1].mean())
    px, p0 = float(c.iloc[-1]), float(c.iloc[-2])
    facts = {
        'gap_pct': round((float(o.iloc[-1]) - p0) / p0 * 100, 3),
        'close_pos_pct': round((px - float(l.iloc[-1])) / (float(h.iloc[-1]) - float(l.iloc[-1])) * 100, 1),
        'range_pct': round((float(h.iloc[-1]) - float(l.iloc[-1])) / p0 * 100, 3),
        'ndx_vol_ratio_pct': round(float(v.iloc[-1]) / vol20 * 100, 1),
        'ma_slope_pts': {f'ma{k}': round(float(ma[k].diff().iloc[-1]), 1) for k in ma},
        'streak_days': {'close_below_ma200': streak(c < ma[200]), 'close_above_ma200': streak(c > ma[200]),
                        'ma20_below_ma50': streak(ma[20] < ma[50]), 'ma20_below_ma200': streak(ma[20] < ma[200])},
        'low_60d': bool(l.iloc[-1] <= l.tail(60).min()), 'high_60d': bool(h.iloc[-1] >= h.tail(60).max()),
        'prev_day': {'date': str(n.index[-2].date()), 'high': round(float(h.iloc[-2]), 2), 'low': round(float(l.iloc[-2]), 2)},
        'fib': fib(h, l, day),
    }
    facts['rule36_triggered'] = facts['ndx_vol_ratio_pct'] < 30
    try:
        q = cut(dl('QQQ'), day)
        if str(q.index[-1].date()) == day:
            facts['qqq'] = {'chg_pct': round(float(q['Close'].pct_change().iloc[-1] * 100), 2),
                            'vol_ratio_pct': round(float(q['Volume'].iloc[-1]) / float(q['Volume'].iloc[-21:-1].mean()) * 100, 1)}
        else:
            stale.append(f'QQQ@{q.index[-1].date()}')
        e = cut(dl('QQQE'), day)
        if str(e.index[-1].date()) == day:
            facts['qqqe_chg_pct'] = round(float(e['Close'].pct_change().iloc[-1] * 100), 2)
        else:
            stale.append(f'QQQE@{e.index[-1].date()}')
    except Exception as ex:
        stale.append(f'QQQ/QQQE:{type(ex).__name__}')
    macro, moves, vsrc = {}, {}, []
    for k, t in MACRO:
        try:
            x = vxn_close('20d', day, vsrc) if t == '^VXN' else cut(dl(t, '20d'), day)['Close']
            if str(x.index[-1].date()) != day:
                stale.append(f'{k}@{x.index[-1].date()}')
            macro[k] = round(float(x.iloc[-1]), 3)
            moves[k] = {'prev': round(float(x.iloc[-2]), 3), 'last': macro[k], 'chg_pct': round(float((x.iloc[-1] / x.iloc[-2] - 1) * 100), 2)}
        except Exception as ex:
            macro[k] = None
            stale.append(f'{k}:{type(ex).__name__}')
    facts['macro_moves'] = moves
    try:
        vx = vxn_close('60d', day, vsrc)
        facts['streak_days']['vxn_ge28'] = streak(vx >= 28)
    except Exception:
        pass
    try:
        m = dl('^NDX', '7d', '30m')
        idx = m.index.tz_convert('America/New_York')
        facts['bars30'] = [[str(i)[11:16], round(float(r.Open), 1), round(float(r.High), 1), round(float(r.Low), 1), round(float(r.Close), 1)]
                           for i, r in zip(idx, m.itertuples()) if str(i.date()) == day]
    except Exception as ex:
        facts['bars30'] = []
        stale.append(f'bars30:{type(ex).__name__}')
    futures = {}
    for k, t in (('nq', 'NQ=F'), ('es', 'ES=F')):
        try:
            x = dl(t, '10d')['Close']
            base = cut(x.to_frame(), day)['Close']
            if str(base.index[-1].date()) != day:
                futures[k] = None
                continue
            pct = (float(x.iloc[-1]) / float(base.iloc[-1]) - 1) * 100
            new = str(x.index[-1].date()) > day
            futures[k] = {'settle': round(float(base.iloc[-1]), 2), 'last': round(float(x.iloc[-1]), 2), 'last_date': str(x.index[-1].date()),
                          'chg_pct': round(pct, 2) if new else None}
        except Exception:
            futures[k] = None
    nq = futures.get('nq')
    if nq and nq['chg_pct'] is not None:
        futures['implied_open_in_A'] = round(nq['chg_pct'] / am['amp_forecast_pct'], 2)
        futures['implied_open_approx'] = round(C * (1 + nq['chg_pct'] / 100), 1)
        futures['method'] = 'NQ 最新日線列 ÷ 資料日結算（近似；結算在 17:00 ET，現貨收盤在 16:00 ET）'
    else:
        futures['implied_open_in_A'] = None
    facts['stale'] = stale
    try:
        shadow = regime_shadow(c, ma[50], ma[200])
        shadow['rule_compare'] = compare_block('^NDX', c, 'NDX')
        shadow['line_compare'] = shadow['rule_compare']['line']
        if 'error' in shadow['rule_compare']:
            stale.append('rule_compare')
    except Exception as ex:
        shadow = None
        stale.append(f'regime_shadow:{type(ex).__name__}')
    if vsrc:
        facts['vxn_source'] = {'source': 'Cboe official daily history (VXN_History.csv)', 'days': vsrc}
    br, sm, sd = td.get('breadth') or {}, td.get('semis_daily') or {}, td.get('sector_daily') or {}
    news = None
    if spx and spx.get('data_basis', '').startswith(day):
        news = {'catalysts': spx.get('catalysts'), 'news_check': spx.get('news_check'), 'event_day': spx.get('event_day')}
    return {
        'trade_date': day,
        'volatility_scale': {'atr14_pct': am['atr14_pct'], 'range5_pct': round(float(((h - l) / c * 100).tail(5).mean()), 3)},
        'breadth': {**{k: br.get(k) for k in ('qqqe_qqq_ratio', 'chg_1d_pct', 'chg_5d_pct', 'vs_ma20_pct')},
                    'tail_source': 'daily' if br.get('as_of') == day else f"stale:{br.get('as_of')}"},
        'sector': {'sox_close': sm.get('close'), 'sox_chg_pct': sm.get('change_pct'), 'sox_5d_pct': sm.get('chg_5d_pct'),
                   'soxx_chg_pct': (sd.get('SOXX') or {}).get('change_pct'), 'smh_chg_pct': (sd.get('SMH') or {}).get('change_pct')},
        'macro': macro, 'facts': facts, 'futures': futures, 'spx_news': news, 'regime_shadow': shadow,
    }


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument('--today', default=os.path.join(HERE, 'ndx_today_data.txt'))
    p.add_argument('--spx-last', default=os.path.join(os.path.dirname(HERE), 'docs', 'last_analysis.json'))
    p.add_argument('--out', default=os.path.join(HERE, 'ndx_aux.json'))
    a = p.parse_args(argv)
    with open(a.today, encoding='utf-8') as f:
        td = json.load(f)
    spx = None
    if os.path.exists(a.spx_last):
        with open(a.spx_last, encoding='utf-8') as f:
            spx = json.load(f)
    with open(a.out, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(build(td, spx), f, ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()

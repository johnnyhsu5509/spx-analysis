"""NDX 每日 HTML 報告：數字與段落由已更新的帳本與 ndx_last_analysis 產生；三句白話來自 plain_news，html 區塊選填。

  python scripts/render_ndx_html.py --docs <已更新帳本的資料夾> --today scripts/ndx_today_data.txt --narrative narrative_MMDD.json \\
      --head-from docs/ndx-analysis-<前一份>.html --out docs/ndx-analysis-YYYYMMDD.html

顯示用的取整一律 ROUND_HALF_UP（浮點格式遇 .5 不一定進位）。版型沿用 --head-from 那份報告。
"""
import argparse
import html
import os

from mech_lib import banner_html, hu, ld, md
from plain_card import event_note, fold, head_icons
from render_spx_html import head_from

FILES = ('ndx_last_analysis.json', 'ndx_track_record.json', 'ndx_pnl_ledger.json')


def sg(x, nd=3, unit=''):
    if x is None:
        return '—'
    return (f'{hu(x, nd):+.{nd}f}' + unit).replace('-', '−')


def k(l, v, vc, n):
    return f'  <div class="k"><div class="l">{l}</div><div class="v {vc}">{v}</div><div class="n">{n}</div></div>'


def futures_line(fu):
    """期貨那一行：報告產出時的讀數換算成幾個 A；沒有新讀數就照實寫。"""
    x = fu.get('implied_open_in_A')
    if x is None:
        return '期貨：資料日之後還沒有新的 NQ 讀數'
    nq = fu['nq']
    return (f"期貨：報告產出時 NQ {sg(nq['chg_pct'], 2, '%')}（{nq['last_date']} 讀數），換算開盤約 {fu['implied_open_approx']:,.0f}，等於 {sg(x, 2, 'A')}"
            + ('，開盤就用掉一整天的預估振幅' if abs(x) >= 1 else '') + '。只描述波動，不是方向')


def render(ledgers, td, nar, head):
    """瘦身版（2026-12-23 Johnny 核准，和 SPX 同一套）：頁首卡片＝動作、200 日線位置、三句白話、今天的變化、會動多大；下面只留由帳本產生的成績、
    候選試跑、市場狀態、市場筆記速記與部位水位，都收合。七維分析、支撐壓力、掛單幾何、波浪不再寫（回測和隨機差不多）；帳本照記，不受影響。
    html 區塊全部選填：data_note、notes_catalyst、notes_watch。"""
    la, trk, pl = (ledgers[f] for f in FILES)
    H = nar.get('html') or {}
    rep, day = la['trade_date'], td['trade_date']
    C, chg, am, pos = td['close'], td['change_pct'], la['amplitude'], la['position_level']
    A, Ap = am['A_pct'], am['A_pts']
    ae, at = trk['amp_track']['entries'][-1], trk['amp_track']['summary']
    s, b, ps, ents, ss = trk['summary'], trk['summary']['brier'], pl['summary'], pl['shadow_ledger']['entries'], pl['shadow_ledger']['summary']
    base, cum = s['always_neutral_baseline_pct'], sum(x['pnl_A'] for x in ents if x['filled'])
    n_side = {x: sum(e['side'] == x for e in ents) for x in ('long', 'short')}
    top = [banner_html(la)] if la.get('summary_line') and la.get('amp_hit_rate') else []
    out = [f'<h2>成績單：預報準不準（到 {md(ae["eval_date"])} 為止）</h2>',
           '<div class="kpi">\n' + '\n'.join([
               k(f'{md(ae["eval_date"])} 實際動了', f"{hu(ae['actual_range_pct'], 2):.2f}%", 'up' if ae['in_band'] else 'dn',
                 f"預報 {hu(ae['A_pct'], 2):.2f}%（範圍 {hu(ae['band_lo'], 2):.2f}–{hu(ae['band_hi'], 2):.2f}%）→ <b>{'範圍內' if ae['in_band'] else '範圍外'}</b>"),
               k('會動多大：平均誤差', f"{at['mean_log_err']:.3f}", 'up' if at['mean_log_err'] < at['mean_r0_log_err'] else 'dn',
                 f"舊算法 {at['mean_r0_log_err']:.3f}，越小越好｜{at['graded']} 筆，{at['band_coverage_pct']}% 落在範圍內（理想 45–55%）"),
               k('猜漲跌', f"{s['rolling_direction_score_pct']}%", 'nu', f"什麼都不猜也有 {base}%，所以不猜｜{s['graded']} 筆"),
               k('紙上掛單', sg(cum, 2, 'A'), 'dn' if cum < 0 else 'up', f"{ss['days']} 天，單位是「一天的預估振幅」｜只記錄，不下單")]) + '\n</div>',
           f"<div class=\"box\">並列：系統 {s['rolling_direction_score_pct']}% vs 每天報中性 {base}%；Brier {b['mean_brier']:.4f} vs 0.25（{b['included']} 筆，平盤 {b['excluded_flat']} 筆排除）。"
           f"P&amp;L 主帳累積 {ps['cumulative_weighted_bp']}bp（{ps['days_evaluated']} 日，預設不掛實單）。"
           f"影子單每筆平均：多 {sg(ss['mean_pnl_A_long'], 3, 'A')}（{ss['filled_long']}／{n_side['long']} 成交）、空 {sg(ss['mean_pnl_A_short'], 3, 'A')}（{ss['filled_short']}／{n_side['short']} 成交），"
           f"同期每天收盤買、隔日收盤賣平均 {sg(ss['drift_bench_mean_A'], 3, 'A')}。</div>"]
    a2 = at.get('a2_shadow')
    if a2 and 'a2_pct' in am:
        fw = a2['forward']
        stat = (f"目前 {fw['n']} 筆：平均誤差 候選 {fw['mean_log_err_A2']:.3f}、正式 {fw['mean_log_err_A']:.3f}；落在範圍內 候選 {fw['coverage_A2_pct']}%、正式 {fw['coverage_A_pct']}%。"
                if fw['n'] else '還沒有成績，登記日之後的預報才計分。')
        out += ['<h2>試跑中：會動多大的新算法</h2>',
                f"<div class=\"box\">把正式預報（看 VXN）和最近實際動了多少折衷（候選 A2）。{md(rep)} 新算法說 <b>{am['a2_pct'] * C / 100:,.0f} 點</b>（{hu(am['a2_pct'], 2):.2f}%），"
                f"正式預報是 {Ap:,.0f} 點（{hu(A, 2):.2f}%）。只記錄，不採用。<br>{stat}<br>滿 60 筆（{md(a2['registered'])} 起算）給你看結果，由你決定換不換。</div>"]
    rs, cc = la.get('regime_shadow') or {}, la['spx_cross_check']
    lines = [rs[x] for x in ('line', 'line_shadow', 'line_compare', 'line_ma60', 'note') if rs.get(x)]
    lines.append(f"和 SPX 比：NDX 的預估振幅是 SPX 的 {cc['A_ratio']:.2f} 倍（平常 1.25–1.37 倍）")
    if 'implied_open_in_A' in (la.get('futures') or {}):
        lines.append(futures_line(la['futures']))
    legend = ('\n  <p style="font-size:.9em;opacity:.8;margin:.6em 0 .2em">白話小抄</p>\n  <ul style="font-size:.9em;opacity:.8">\n' + '\n'.join(f'<li>{x}</li>' for x in rs['legend']) + '\n  </ul>'
              if rs.get('legend') else '')
    out += ['<h2>市場狀態與兩套規則</h2>', '<div class="box info">\n  <h4>影子規則只記錄，不是現行規則</h4>\n  <ul>\n' + '\n'.join(f'<li>{x}</li>' for x in lines) + f'\n  </ul>{legend}\n</div>']
    news = la.get('plain_news') or {}
    why = H.get('notes_catalyst') or '；'.join(x.rstrip('。') for x in news.get('items', [])[:3] if news.get('date') == day) or '原因還沒查到'
    ev = la.get('event_day') or {}
    watch = H.get('notes_watch') or event_note(ev) or ('沒有已知的重大數據' if ev.get('is_event_day') is False else '有沒有重大數據，這次沒查到')
    line = f"{pos['ma200']:,.0f}（收盤在{'上面' if pos['pct'] > 0 else '下面'} {abs(pos['pct']):.1f}%）"
    esc = lambda x: html.escape(x, quote=False)  # noqa: E731
    # 第一行要以「📋 市場筆記速記」開頭：Finance Tracker 用這幾個字找到這一段
    out += ['<h2>市場筆記速記</h2>',
            f"<pre style=\"font-family:inherit;white-space:pre-wrap\">📋 市場筆記速記（NDX）\n\n日期：{rep}\n收盤：{C:,.0f}（{chg:+.2f}%）\nVXN：{td['vxn']}\n拉回機率：50%（方向無 edge）\n"
            f"隔日振幅：{hu(A, 2):.2f}%（約 {Ap:,.0f} 點，50% 區間 {hu(am['band_lo'], 2):.2f}–{hu(am['band_hi'], 2):.2f}%）\n200 日線：{line}\n"
            f"\n今日催化劑：{esc(why)}\n明日觀察：{esc(watch)}\n\n📌 回測參照（下次勿刪）：\n拉回機率 50%｜隔日振幅 {hu(A, 2):.2f}%（{Ap:,.0f} 點）｜200 日線 {pos['ma200']:,.0f}</pre>"]
    if H.get('data_note'):
        out += ['<h2>資料註記</h2>', f'<div class="box warn">\n  {H["data_note"]}\n</div>']
    out.append('<h2>部位水位（部位層，不是分析）</h2>')
    out.append(f"<div class=\"box good\">\n<ul>\n<li>訊號：NDX 收盤 {pos['close']:,.2f} vs MA200 {pos['ma200']:,.2f}（{pos['pct']:+.1f}%）→ 在 MA200 {'之上' if pos['pct'] > 0 else '之下'}</li>\n"
               f"<li>水位：<b>{pos['state']}</b>（基準部位 {'100' if pos['state'] == '正常' else '50'}%）</li>\n"
               + (f"<li>狀態：⚠️ 今日切換：{'半倉 → 正常' if pos['state'] == '正常' else '正常 → 半倉'}（t+1 美股收盤執行）</li>\n" if pos['switched_today']
                  else f"<li>狀態：自 {pos['since']} 起維持；今日未切換</li>\n")
               + (f"<li>距切換線：收盤需再跌 {pos['dist_to_switch_pct']:.1f}% 才轉為半倉</li>\n" if pos['state'] == '正常' else
                  f"<li>距切換線：收盤需再漲 {pos.get('rise_to_reclaim_pct', hu((pos['ma200'] / pos['close'] - 1) * 100, 2)):.1f}% 站回 MA200 才恢復正常</li>\n")
               + "<li>依據：prc-014（預先登記、樣本外 4/4 通過）。本段不改變上方的振幅與方向輸出。</li>\n</ul>\n</div>")
    out.append(f'<footer>\n  NDX 分析系統｜與 SPX 並列、帳本分離｜{rep}<br>\n'
               '  <a href="https://johnnyhsu5509.github.io/spx-analysis/ndx/" style="color:#a78bfa">NDX</a> · <a href="https://johnnyhsu5509.github.io/spx-analysis/spx/" style="color:#22d3ee">SPX</a><br><br>\n'
               '  <b>本分析僅供學習參考，不構成投資建議。</b>\n</footer>')
    hd = f'<header>\n  <h1>NASDAQ-100 日線分析 — {rep}</h1>\n  <div class="sub">{day} 美股收盤 {C:,.2f}（{chg:+.2f}%）。下面是成績和記錄，要查再點開。</div>\n</header>'
    return head_icons(head, 'ndx') + '<body>\n<div class="wrap">\n\n' + '\n\n'.join(top + [hd] + fold(out, '', keep_position=False)) + '\n\n</div>\n</body>\n</html>\n'


def main(argv=None):
    p = argparse.ArgumentParser()
    for x in ('--docs', '--today', '--narrative', '--head-from', '--out'):
        p.add_argument(x, required=True)
    a = p.parse_args(argv)
    ledgers = {f: ld(os.path.join(a.docs, f)) for f in FILES}
    page = render(ledgers, ld(a.today), ld(a.narrative), head_from(a.head_from, ledgers['ndx_last_analysis.json']['trade_date']))
    with open(a.out, 'w', encoding='utf-8', newline='\n') as f:
        f.write(page)


if __name__ == '__main__':
    main()

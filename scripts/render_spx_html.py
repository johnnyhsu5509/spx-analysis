"""SPX 每日 HTML 報告：數字與段落由已更新的三本帳產生；三句白話來自 last_analysis.plain_news，html 區塊選填。

  python scripts/render_spx_html.py --docs <已更新帳本的資料夾> --today scripts/today_data.txt --narrative narrative_MMDD.json \\
      --head-from docs/spx-analysis-<前一份>.html --out docs/spx-analysis-YYYYMMDD.html

版型（<head> 的 CSS）沿用 --head-from 那份報告，只換 <title> 的日期。
"""
import argparse
import html
import os
import re

from mech_lib import banner_html, hu, ld, md, position_html
from plain_card import event_note, fold, head_icons

FILES = ('track_record.json', 'pnl_ledger.json', 'last_analysis.json')


def kpi(lb, vl, cls, nt):
    return f'  <div class="kpi"><div class="lb">{lb}</div><div class="vl {cls}">{vl}</div><div class="nt">{nt}</div></div>'


def grid(items):
    return '<div class="grid g4">\n' + '\n'.join(items) + '\n</div>'


def head_from(path, date):
    with open(path, encoding='utf-8') as f:
        head = f.read().split('<body>', 1)[0]
    return re.sub(r'(<title>[^<]*?)\d{4}-\d{2}-\d{2}', lambda m: m.group(1) + date, head, count=1)


def render(ledgers, td, nar, head):
    """瘦身版（2026-12-23 Johnny 核准）：頁首卡片＝動作、200 日線位置、三句白話、今天的變化、會動多大；下面只留由帳本產生的成績、候選試跑、
    市場狀態、市場筆記速記與部位水位，都收合。支撐壓力、掛單、葛蘭威爾、纏論、波浪不再寫（回測和隨機差不多）；帳本照記，不受影響。
    html 區塊全部選填：notes_catalyst、notes_watch、footer_note。"""
    tr, pl, la = (ledgers[f] for f in FILES)
    H = nar.get('html') or {}
    rep, day = la['trade_date'], td['trade_date']
    C, chg, am, pos = td['close'], td['change_pct'], la['amplitude'], la.get('position_level')
    A, Ap = am['A_pct'], am['A_pts']
    ae, at = tr['amp_track']['entries'][-1], tr['amp_track']['summary']
    s, b, ps, ss = tr['summary'], tr['summary']['brier'], pl['summary'], pl['shadow_ledger']['summary']
    base = la['backtest_prev']['always_neutral_baseline_pct']
    top = [banner_html(la)] if la.get('summary_line') and la.get('amp_hit_rate') else []
    out = [f'<h2>成績單：預報準不準（到 {md(ae["eval_date"])} 為止）</h2>',
           grid([kpi(f'{md(ae["eval_date"])} 實際動了', f"{hu(ae['actual_range_pct'], 2):.2f}%", 'up' if ae['in_band'] else 'dn',
                     f"預報 {hu(ae['A_pct'], 2):.2f}%（範圍 {hu(ae['band_lo'], 2):.2f}–{hu(ae['band_hi'], 2):.2f}%）→ <b>{'範圍內' if ae['in_band'] else '範圍外'}</b>"),
                 kpi('會動多大：平均誤差', f"{at['mean_log_err']:.3f}", 'up' if at['mean_log_err'] < at['mean_r0_log_err'] else 'dn',
                     f"舊算法 {at['mean_r0_log_err']:.3f}，越小越好｜{at['graded']} 筆，{at['band_coverage_pct']}% 落在範圍內（理想 45–55%）"),
                 kpi('猜漲跌', f"{s['rolling_direction_score_pct']}%", 'nu', f"什麼都不猜也有 {base}%，所以不猜｜{s['graded']} 筆"),
                 kpi('紙上掛單', f"{ss['cum_pnl_A']}A", 'dn' if ss['cum_pnl_A'] < 0 else 'up', f"{ss['evaluated_days']} 天，單位是「一天的預估振幅」｜只記錄，不下單")]),
           f"<div class=\"note\">依 rule17 並列：系統 {s['rolling_direction_score_pct']}% vs 每天報中性 {base}%；Brier {b['mean_brier']} vs 0.25（{b['included']} 筆，flat {b['excluded_flat']} 筆排除）。"
           f"P&amp;L 主帳累積 {ps['cumulative_weighted_bp']}bp（{ps['days_evaluated']} 日，預設不掛實單）。</div>"]
    bt = at.get('blend_trial')
    if bt and 'blend_pct' in am:
        stat = (f"目前 {bt['n']} 筆：平均誤差 候選 {bt['mean_log_err_blend']:.3f}、正式 {bt['mean_log_err_A']:.3f}；落在範圍內 候選 {bt['coverage_blend_pct']}%、正式 {bt['coverage_A_pct']}%。"
                if bt['n'] else '還沒有成績，登記日之後的預報才計分。')
        out += ['<h2>試跑中：會動多大的新算法</h2>',
                f"<div class=\"note\">除了 VIX，再多看最近 5 天實際動了多少（平均 {hu(am['range5_pct'], 2):.2f}%）。{md(rep)} 新算法說 <b>{am['blend_pct'] * C / 100:,.0f} 點</b>（{hu(am['blend_pct'], 2):.2f}%），"
                f"正式預報是 {Ap:,.0f} 點（{hu(A, 2):.2f}%）。只記錄，不採用。<br>{stat}<br>滿 60 筆（{md(bt['registered'])} 起算）給你看結果，由你決定換不換。"
                '60 筆還不夠證明新算法比較準，主要用來檢查有沒有異常。</div>']
    ms = la.get('market_state')
    if ms:
        out += ['<h2>市場狀態與兩套規則</h2>', '<div class="box info">\n  <h4>SPX 自己的價格；只是標籤，不是規則</h4>\n  <ul>\n' + '\n'.join(f'<li>{ms[k]}</li>' for k in ('line', 'line_levels', 'line_compare', 'line_ma60', 'note') if ms.get(k))
                + '\n  </ul>\n  <p style="font-size:.85em;opacity:.8;margin:.6em 0 .2em">白話小抄</p>\n  <ul style="font-size:.85em;opacity:.8">\n' + '\n'.join(f'<li>{x}</li>' for x in ms['legend']) + '\n  </ul>\n</div>']
    news = la.get('plain_news') or {}
    why = H.get('notes_catalyst') or '；'.join(x.rstrip('。') for x in news.get('items', [])[:3] if news.get('date') == day) or '原因還沒查到'
    ev = la.get('event_day') or {}
    watch = H.get('notes_watch') or event_note(ev) or ('沒有已知的重大數據' if ev.get('is_event_day') is False else '有沒有重大數據，這次沒查到')
    line = f"{pos['ma200']:,.0f}（收盤在{'上面' if pos['pct'] > 0 else '下面'} {abs(pos['pct']):.1f}%）" if pos else ''
    esc = lambda x: html.escape(x, quote=False)  # noqa: E731
    out += ['<h2>市場筆記速記</h2>',
            f"<pre style=\"font-family:inherit\">📋 市場筆記速記（可直接貼入 App）\n\n日期：{rep}\n收盤：{C:,.0f}（{chg:+.2f}%）\nVIX：{td['vix']}\n拉回機率：50%（方向無 edge）\n"
            f"隔日振幅：{hu(A, 2):.2f}%（約 {Ap:,.0f} 點，50% 區間 {hu(am['band_lo'], 2):.2f}–{hu(am['band_hi'], 2):.2f}%）\n" + (f'200 日線：{line}\n' if line else '')
            + f"\n今日催化劑：{esc(why)}\n明日觀察：{esc(watch)}\n\n📌 回測參照（下次勿刪）：\n拉回機率 50%｜隔日振幅 {hu(A, 2):.2f}%（{Ap:,.0f} 點）" + (f"｜200 日線 {pos['ma200']:,.0f}" if pos else '') + '</pre>']
    if H.get('footer_note'):
        out.append(f'<div class="note">{H["footer_note"]}</div>')
    if pos:
        out.append(position_html('SPX', pos))
    out.append(f'<footer>本分析僅供學習參考，不構成投資建議｜SPX 系統 · Phase 3 · {rep} · <a href="https://johnnyhsu5509.github.io/spx-analysis/spx/" style="color:var(--cyan)">固定入口</a></footer>')
    hd = f'<header>\n  <h1>S&amp;P 500 <span>日線分析</span> — {rep}</h1>\n  <div class="sub" style="font-family:inherit">{day} 美股收盤 {C:,.2f}（{chg:+.2f}%）。下面是成績和記錄，要查再點開。</div>\n</header>'
    return head_icons(head, 'spx') + '<body>\n<div class="wrap">\n\n' + '\n\n'.join(top + [hd] + fold(out, '', keep_position=False)) + '\n</div>\n</body>\n</html>\n'


def main(argv=None):
    p = argparse.ArgumentParser()
    for k in ('--docs', '--today', '--narrative', '--head-from', '--out'):
        p.add_argument(k, required=True)
    a = p.parse_args(argv)
    ledgers = {f: ld(os.path.join(a.docs, f)) for f in FILES}
    page = render(ledgers, ld(a.today), ld(a.narrative), head_from(a.head_from, ledgers['last_analysis.json']['trade_date']))
    with open(a.out, 'w', encoding='utf-8', newline='\n') as f:
        f.write(page)


if __name__ == '__main__':
    main()

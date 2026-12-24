"""報告頁首的白話卡片與章節收合（2026-12-23，Johnny：版面好看一點、要有白話解釋、字太多）。

只改呈現：數字全部取自 last_analysis 既有欄位，不重算、不寫帳本；原本的技術摘要原文收進「技術版摘要」，章節收進可點開的區塊，內容不刪。
缺欄位就少一列，不猜。plain_news＝{"date": 資料日, "items": [最多 3 句白話]}，由敘事 JSON 的 last_analysis 提供；日期不是這次的資料日就不顯示。
"""
import html
import re
from urllib.parse import quote

STYLE = """<style>
.pl{--pl-ac:#e9b872;--pl-tx:#eceae6;--pl-dm:#9a9fa6;--pl-ln:#2b2f35;color:var(--pl-tx);background:#15181c;border:1px solid var(--pl-ln);border-radius:14px;
padding:30px 30px 14px;margin:0 0 28px;font-family:"Noto Sans TC","PingFang TC","Microsoft JhengHei",system-ui,sans-serif;line-height:1.75;font-variant-numeric:tabular-nums}
.pl p,.pl h2,.pl ul,.pl li,.pl dl,.pl dt,.pl dd{margin:0;padding:0;border:0;color:inherit;font-size:inherit}
.pl .pl-id{display:flex;align-items:center;gap:14px;margin-bottom:20px}
.pl .pl-id svg{width:46px;height:46px;flex:none}
.pl .pl-id b{display:block;font-size:20px;line-height:1.3}
.pl .pl-id span{color:var(--pl-dm);font-size:14px}
.pl .pl-act{font-size:30px;font-weight:800;line-height:1.35;margin:4px 0 8px;letter-spacing:.01em}
.pl .pl-act b{color:var(--pl-ac)}
.pl .pl-why{font-size:17px;max-width:44em}
.pl .pl-miss{margin-top:16px;padding:12px 16px;border-radius:8px;background:#33260f;color:#ffd08a;font-size:15px}
.pl #pl-age{margin:0 0 18px}
.pl .pl-g{margin:26px 0 8px}
.pl .pl-gt{color:var(--pl-dm);font-size:14px;margin-bottom:34px}
.pl .pl-bar{position:relative;height:10px;border-radius:5px;background:linear-gradient(90deg,#4a4030 0 50%,#2f4a45 50% 100%)}
.pl .pl-bar i{position:absolute;left:50%;top:-7px;width:2px;height:24px;background:var(--pl-tx)}
.pl .pl-bar u{position:absolute;top:-5px;width:20px;height:20px;margin-left:-10px;border-radius:50%;background:var(--pl-ac);border:4px solid #15181c}
.pl .pl-bar em{position:absolute;top:-31px;transform:translateX(-50%);font-style:normal;font-size:14px;font-weight:700;color:var(--pl-ac);white-space:nowrap}
.pl .pl-ends{display:flex;justify-content:space-between;gap:8px;color:var(--pl-dm);font-size:14px;margin-top:12px}
.pl .pl-ends b{color:var(--pl-tx);font-weight:600}
.pl dl{margin-top:22px}
.pl dl>div{display:grid;grid-template-columns:9.5em 1fr;gap:4px 20px;padding:15px 0;border-top:1px solid var(--pl-ln)}
.pl dt{color:var(--pl-dm);font-size:15px;line-height:1.9}
.pl dd{font-size:17px}
.pl dd small{display:block;color:var(--pl-dm);font-size:14px;line-height:1.7}
.pl dd li{list-style:none;margin:0 0 4px;font-size:17px}
.pl .pl-two{display:grid;grid-template-columns:5.5em 5em 1fr;gap:2px 12px;align-items:center}
.pl .pl-two s{text-decoration:none;height:8px;border-radius:4px;background:var(--pl-ac);min-width:2px}
.pl .pl-two s.b{background:#6f8fa8}
.pl details{border-top:1px solid var(--pl-ln)}
.pl summary{cursor:pointer;padding:14px 0;font-size:15px;color:var(--pl-dm)}
.pl summary:hover{color:var(--pl-tx)}
.pl .pl-words{padding-bottom:16px}
.pl .pl-words li{list-style:none;font-size:15px;margin-bottom:8px}
.pl .pl-tech{padding-bottom:16px;color:#c3c7cc;font-size:14px}
.pl .pl-tech p{margin-bottom:10px}
details.fold{border-top:1px solid #2b2f35}
details.fold>summary{cursor:pointer;padding:15px 4px;font-size:17px;font-weight:700;list-style-position:outside;margin-left:20px}
details.fold>summary:hover{color:#e9b872}
details.fold[open]{padding-bottom:22px}
.fold-all{font:inherit;font-size:14px;color:#c3c7cc;background:none;border:1px solid #3a3f46;border-radius:8px;padding:8px 16px;margin:6px 0 16px;cursor:pointer}
.pl summary:focus-visible,details.fold>summary:focus-visible,.fold-all:focus-visible{outline:2px solid #e9b872;outline-offset:3px}
.wrap{font-family:"Noto Sans TC","PingFang TC","Microsoft JhengHei",system-ui,sans-serif}
.pl~header{margin-bottom:14px}
.pl~header h1{font-size:19px;line-height:1.5}
@media(max-width:640px){.pl{padding:22px 18px 10px}.pl .pl-act{font-size:25px}.pl dl>div{grid-template-columns:1fr}.pl .pl-two{grid-template-columns:5.5em 4.5em 1fr}}
</style>"""

# 兩套報告的標誌：形狀、顏色、字母都不同，縮到分頁大小也分得出來（2026-12-23）。N＝折線走勢、S＝曲線走勢；自己畫的，不是指數公司的商標
LOGO = {'ndx': ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="15" fill="#7a5af0"/>'
                '<path d="M14 47 25 18 39 46 50 17" fill="none" stroke="#fff" stroke-width="8" stroke-linecap="round" stroke-linejoin="round"/></svg>'),
        'spx': ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><circle cx="32" cy="32" r="32" fill="#0a93ad"/>'
                '<path d="M45 22C41 13 20 13 20 24 20 35 44 29 44 41 44 52 22 51 18 42" fill="none" stroke="#fff" stroke-width="8" stroke-linecap="round" stroke-linejoin="round"/></svg>')}
SITE = 'https://johnnyhsu5509.github.io/spx-analysis/'

# 過期提醒（2026-12-24）：只在「最新一期」頁（spx/、ndx/）顯示；檔名帶日期的歷史報告不顯示。
# 台北時間平日中午還沒有新報告就算少一份。trade_date 是預報的美股交易日，已跳過休市日（mech_lib.next_bday），所以休市不會誤報。
# 同一套算法在 docs/index.html 也有一份，要改就兩邊一起改。
AGE_JS = """<script>
(function(){var p=document.getElementById('pl-age');if(!p||/-\\d{8}(\\.html)?$/.test(location.pathname))return;
var DAY=864e5,d=Date.parse(p.dataset.day+'T00:00:00Z'),e=Math.floor((Date.now()-4*36e5)/DAY)*DAY,n=0;
for(var t=d+DAY;t<=e;t+=DAY){var w=new Date(t).getUTCDay();if(w&&w<6)n++}
if(n){p.textContent='這是 '+p.dataset.md+' 的報告，'+(n>1?'之後 '+n+' 個平日都沒有新報告，內容可能過時。':'下一份還沒出來，內容可能不是最新的。');p.hidden=false}})();
</script>"""


GATE = re.compile(r'NDX 收盤 ([\d,.]+)、MA200 ([\d,.]+)')
WHEN = re.compile(r'於 (\S+) 美股收盤執行')
WORDS = (('科技股這一籃', '科技、NDX、QQQ、半導體這一類持股。「一半」指這一籃平常部位的 50%，不是整個帳戶的 50%。'),
         ('200 日線（MA200）', '過去約十個月收盤價的平均，用來看長期趨勢。收在線上持滿，收在線下減半，這就是現行規則。'),
         ('振幅（A）', '一天之內最高價和最低價差多少。只說會動多大，不說往哪邊動。'),
         ('影子規則', '試跑中的另一套減碼規則，只記錄成績、不執行。要不要換由你決定。'))


def head_icons(head, sym):
    """在 <head> 放分頁圖示與手機桌面圖示；已經有就換成目前的版本（<head> 每天沿用前一份報告）。"""
    head = re.sub(r'<link rel="(?:icon|apple-touch-icon)"[^>]*>\n?', '', head)
    links = (f'<link rel="icon" type="image/svg+xml" href="data:image/svg+xml,{quote(LOGO[sym])}">\n'
             f'<link rel="apple-touch-icon" href="{SITE}{sym}/icon-180.png">\n')
    return head.replace('<title>', links + '<title>', 1)


def _e(s):
    return html.escape(str(s), quote=False)


def _pct(x, nd=2):
    return f'{abs(x):.{nd}f}'.rstrip('0').rstrip('.') if nd else f'{abs(x):.0f}'


def _action(ha):
    """（標題 HTML、說明）。動作與數字都由 holding_action 現成的文字拆出來，不另外判定。"""
    act, tgt, g, w = ha['action'], ha['target_pct'], GATE.search(ha['text']), WHEN.search(ha['text'])
    word = {('維持', 50): '維持<b>一半</b>', ('維持', 100): '維持<b>全滿</b>', ('加碼', 100): '從一半<b>加回全滿</b>', ('減碼', 50): '從全滿<b>減到一半</b>'}.get((act, tgt), f'{act}到 <b>{tgt}%</b>')
    head = f'科技股這一籃：{word}'
    if not g:
        return head, ''
    c, m = (float(x.replace(',', '')) for x in g.groups())
    if act != '維持':
        return head, (f"NDX 收在 200 日線（{m:,.0f}）{'上面' if tgt == 100 else '下面'}，規則切換" + (f'，{w.group(1)} 美股收盤執行。' if w else '。') + ('只是減半，不是出清。' if tgt == 50 else ''))
    return head, (f'和前一份報告一樣，不用動作。NDX 要再漲 {(m / c - 1) * 100:.1f}%、收盤站上 {m:,.0f}，才加回全滿。' if tgt == 50 else
                  f'和前一份報告一樣，不用動作。NDX 收盤跌破 {m:,.0f}（再跌 {(1 - m / c) * 100:.1f}%）才減到一半。')


def _gauge(name, pos, own):
    x = 50 + max(-10, min(10, pos['pct'])) * 4.6
    side = '上面' if pos['pct'] > 0 else '下面'
    title = f"{name} 現在的位置：在 200 日線{side} {_pct(pos['pct'])}%" + ('' if own else '（只供參考，這一籃的倉位看 NDX）')
    left, right = ('線下：持有一半', '線上：持滿') if own else ('線下：偏弱', '線上：偏強')
    return (f'<div class="pl-g"><p class="pl-gt">{title}</p>\n<div class="pl-bar"><i></i><u style="left:{x:.1f}%"></u><em style="left:{max(14, min(86, x)):.1f}%">收盤 {pos["close"]:,.0f}</em></div>\n'
            f'<div class="pl-ends"><span>{left}</span><b>200 日線 {pos["ma200"]:,.0f}</b><span>{right}</span></div></div>')


def event_note(ev):
    """事件日說明去掉規則編號與查證備註，只留是什麼事件；不是事件日回傳空字串。"""
    if not ev or not ev.get('is_event_day'):
        return ''
    note = re.sub(r'（[^（）]*(?:rule|檢索|查證|沿用)[^（）]*）', '', ev.get('note') or '')
    return '；'.join(x for x in note.split('；') if '可能超出區間' not in x)


def _event(ev):
    if not ev or not ev.get('is_event_day'):
        return ''
    note = event_note(ev)
    return f'<small>這天有重大數據，可能動得比平常大：{_e(note)}</small>'


def _compare(cmp, name):
    if 'current_pct' not in cmp:
        return _e(cmp['line'])
    a, b = cmp['current_pct'], cmp['shadow_pct']
    top = max(abs(a), abs(b), 0.1)
    bar = lambda v, c: f'<s class="{c}" style="width:{abs(v) / top * 60:.0f}%;{"opacity:.45" if v < 0 else ""}"></s>'
    lead = '目前打平' if a == b else f"{'現行' if a > b else '影子'}領先 {abs(a - b):.1f} 個百分點"
    return (f'<div class="pl-two"><span>現行規則</span><span>{a:+.1f}%</span>{bar(a, "a")}<span>影子規則</span><span>{b:+.1f}%</span>{bar(b, "b")}</div>'
            f'<small>從 11/26 起 {cmp["days"]} 個交易日，用 {name} 自己的價格算。{lead}；天數還少，先記錄，不急著下結論。</small>')


def card_html(la, tech, hu, md):
    """tech＝原本頁首的技術段落（HTML），原文收進「技術版摘要」。"""
    ndx = la.get('symbol') == 'NDX'
    name = 'NDX' if ndx else 'S&amp;P 500'
    ha, pos, am, h, basis = la.get('holding_action'), la.get('position_level'), la.get('amplitude') or {}, la.get('amp_hit_rate') or {}, (la.get('data_basis') or '')[:10]
    day = f'<span>{md(la["trade_date"])} 報告，看的是 {md(basis)} 美股收盤</span>' if basis and la.get('trade_date') else ''
    o = [STYLE, f'<div class="pl-id">{LOGO["ndx" if ndx else "spx"]}<div><b>{"NDX 那斯達克 100" if ndx else "SPX 標普 500"}</b>{day}</div></div>']
    if la.get('trade_date'):
        o.append(f'<p class="pl-miss" id="pl-age" data-day="{_e(la["trade_date"])}" data-md="{md(la["trade_date"])}" hidden></p>\n{AGE_JS}')
    if ha:
        head, why = _action(ha)
        o.append(f'<p class="pl-act">{head}</p>\n<p class="pl-why">{why}</p>')
        if '⚠' in ha['text']:
            o.append(f'<p class="pl-miss">{_e(ha["text"][ha["text"].index("⚠"):])}</p>')
    if la.get('missed_days'):
        o.append(f'<p class="pl-miss">{_e(la["missed_days"]["text"])}</p>')
    if pos and pos.get('pct') is not None:
        o.append(_gauge(name, pos, ndx))
    rows, chg, news = [], la.get('change_pct'), la.get('plain_news') or {}
    if la.get('close') and chg is not None:
        items = ''.join(f'<li>{_e(x)}</li>' for x in news.get('items', [])[:3]) if news.get('date') == basis else ''
        rows.append((f'{md(basis)} 怎麼了' if basis else '前一天', f"{name} {'漲' if chg > 0 else '跌' if chg < 0 else '平盤'}{' ' + _pct(chg) + '%' if chg else ''}，收 {la['close']:,.0f}。" + (f'<ul>{items}</ul>' if items else '')))
    ch = la.get('changes')
    if ch and ch.get('items'):
        rows.append((f"和 {md(ch['vs'])} 比" if ch.get('vs') else '今天的變化', '<ul>' + ''.join(f'<li>{_e(x)}</li>' for x in ch['items']) + '</ul>'))
    if am.get('A_pts'):
        c = la.get('close') or 0
        hit = (f"<small>這個預報到目前 {h['n']} 天裡有 {h['hits']} 天落在範圍內（{h['rate_pct']:.0f}%，理想是一半左右）{'；還不到 60 天，先參考就好' if h['n'] < 60 else ''}。</small>" if h.get('n') else '')
        rows.append(('隔天會動多大', f"一天的高低差大約 {am['A_pts']:,.0f} 點（{hu(am['A_pct'], 2):.2f}%），預估有一半的機會落在 {am['band_lo'] * c / 100:,.0f} 到 {am['band_hi'] * c / 100:,.0f} 點之間。{_event(la.get('event_day'))}{hit}"))
    if (la.get('direction') or {}).get('prob') == 50:
        rows.append(('會漲還是會跌', '不猜。回測過，這套方法猜不準隔天漲跌，所以固定寫 50，也不掛單。'))
    cmp = (la.get('regime_shadow') or la.get('market_state') or {}).get('rule_compare')
    if cmp:
        rows.append(('兩套規則誰領先', _compare(cmp, name)))
    if rows:
        o.append('<dl>\n' + '\n'.join(f'<div><dt>{a}</dt><dd>{b}</dd></div>' for a, b in rows) + '\n</dl>')
    o.append('<details><summary>這些詞是什麼意思</summary><ul class="pl-words">' + ''.join(f'<li><b>{a}</b>：{b}</li>' for a, b in WORDS) + '</ul></details>')
    o.append(f'<details><summary>技術版摘要（原本頁首的完整文字）</summary><div class="pl-tech">\n{tech}\n</div></details>')
    return '\n'.join(x for x in o if x)


def fold(blocks, lead, keep_position=True):
    """blocks＝頁首卡片與 <header> 之後的 HTML 片段。每個 <h2> 章節收成一個可點開的區塊；第一個 <h2> 之前的片段收進 lead。
    「部位水位」（keep_position=False 時照樣收合）與頁尾維持展開。內容原文照放、順序不變。"""
    out, cur, title = ['<button class="fold-all" type="button" onclick="var d=document.querySelectorAll(\'details.fold\'),o=!d[0].open;d.forEach(function(x){x.open=o});this.textContent=o?\'全部收合\':\'全部展開\'">全部展開</button>'], [], lead

    def flush():
        if cur:
            out.append(f'<details class="fold"><summary>{title}</summary>\n' + '\n\n'.join(cur) + '\n</details>')
            cur.clear()
    is_open = False
    for b in blocks:
        m = re.match(r'((?:<!--[^>]*-->\s*)?)<h2>(.*?)</h2>\s*', b, re.S)   # 開頭的標記（phase3:position）要留著，之後才能原地取代
        if ('<h2>部位水位' in b[:80] and keep_position) or b.startswith('<footer'):
            flush()
            is_open = True
        elif m:
            flush()
            title, is_open = m.group(2), False
            b = m.group(1) + b[m.end():]
            if not b:
                continue
        out.append(b) if is_open else cur.append(b)
    flush()
    return out

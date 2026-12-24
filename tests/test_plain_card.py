"""頁首白話卡片與章節收合（plain_card）：文字由既有欄位產生、不掉內容、過期新聞不顯示。不連網、不寫 docs。"""
import copy
import json
import os
import re
import sys
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, 'scripts'))
from mech_lib import banner_html, holding_action, position_state  # noqa: E402
from plain_card import LOGO, fold, head_icons  # noqa: E402


def la(sym='ndx', **kw):
    with open(os.path.join(REPO, 'docs', 'last_analysis.json' if sym == 'spx' else 'ndx_last_analysis.json'), encoding='utf-8') as f:
        return {**json.load(f), **kw}


class CardTest(unittest.TestCase):
    def test_four_actions(self):
        for old, close, head, why in (('正常', 101.0, '維持<b>全滿</b>', '才減到一半'), ('正常', 99.0, '從全滿<b>減到一半</b>', '只是減半，不是出清'),
                                      ('半倉', 99.0, '維持<b>一半</b>', '才加回全滿'), ('半倉', 101.0, '從一半<b>加回全滿</b>', '上面，規則切換')):
            pl = position_state({'state': old, 'since': 'x'}, close, 100.0, '2026-12-22')
            h = banner_html(la(holding_action=holding_action(pl, '2026-12-23'), position_level=pl))
            self.assertIn(head, h)
            self.assertIn(why, h)
            self.assertEqual('12/23 美股收盤執行' in h.split('技術版摘要')[0], pl['switched_today'])

    def test_original_text_is_kept(self):
        for sym in ('ndx', 'spx'):
            a = la(sym)
            h = banner_html(a)
            for t in (a['holding_action']['text'], a['holding_action']['new_long'], a['holding_action']['semis_ref'], a['summary_line']):
                self.assertIn(t, h)
            self.assertEqual(h.count('phase3-summary'), 1)

    def test_spx_gauge_is_reference_only(self):
        self.assertIn('只供參考，這一籃的倉位看 NDX', banner_html(la('spx')))
        self.assertNotIn('線下：持有一半', banner_html(la('spx')))

    def test_news_only_for_same_day_and_escaped(self):
        n = {'date': '2026-12-22', 'items': ['a<b', '2', '3', 'FOURTH']}
        h = banner_html(la(data_basis='2026-12-22 US close', plain_news=n))
        self.assertIn('a&lt;b', h)
        self.assertNotIn('FOURTH', h)
        self.assertNotIn('a&lt;b', banner_html(la(data_basis='2026-12-23 US close', plain_news=n)))   # 昨天的新聞不沿用

    def test_data_warning_and_compare_failure_are_visible(self):
        a = copy.deepcopy(la())
        a['holding_action']['text'] += ' ⚠NDX 閘門資料日為 X'
        a['regime_shadow']['rule_compare'] = {'error': 'x', 'line': '今日無法計算'}
        top = banner_html(a).split('技術版摘要')[0]
        self.assertIn('⚠NDX 閘門資料日為 X', top)
        self.assertIn('今日無法計算', top)

    def test_logo_matches_symbol_and_head_is_idempotent(self):
        for sym, other in (('ndx', 'spx'), ('spx', 'ndx')):
            h = banner_html(la(sym))
            self.assertIn(LOGO[sym], h)
            self.assertNotIn(LOGO[other], h)
            once = head_icons('<head>\n<title>T</title>\n</head>\n', sym)
            self.assertEqual(head_icons(once, sym), once)                     # <head> 每天沿用前一份，不能越疊越多
            self.assertEqual(head_icons(once, other).count('rel="icon"'), 1)
            self.assertTrue(os.path.exists(os.path.join(REPO, 'docs', sym, 'icon-180.png')))

    def test_age_notice_carries_report_date_and_starts_hidden(self):
        for sym in ('ndx', 'spx'):
            h = banner_html(la(sym, trade_date='2026-12-23'))
            self.assertIn('id="pl-age" data-day="2026-12-23" data-md="12/23" hidden></p>', h)
            self.assertEqual(h.count('<script>'), 1)

    def test_fold_keeps_everything_in_order(self):
        b = ['<div>A</div>', '<h2>一</h2>', '<p>B</p>', '<h2>二</h2>\n<p>C</p>', '<h2>部位水位（部位層，不是分析）</h2>', '<div>D</div>', '<footer>E</footer>']
        out = '\n'.join(fold(b, '開頭'))
        self.assertEqual(re.sub(r'\s|<button.*?</button>|<[^>]+>', '', out), '開頭A一B二C部位水位（部位層，不是分析）DE')
        self.assertEqual((out.count('<details'), out.count('</details>')), (3, 3))
        self.assertGreater(out.index('<h2>部位水位'), out.rindex('</details>'))


if __name__ == '__main__':
    unittest.main()

"""漏跑日提醒 missed_report／apply_missed 與兩套水位比較 rule_compare／compare_block（2026-12-23）。不連網、不寫 docs。"""
import os
import sys
import unittest
from unittest import mock

import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'scripts'))
import ndx_aux as A  # noqa: E402
from mech_lib import apply_missed, banner_html, holding_action, missed_report, position_state, sessions_between  # noqa: E402

# 真實案例：11/13 收盤沒出報告，11/16 收盤才偵測到跌破 MA200
LV = [{'date': '2026-11-12', 'close': 28289.19, 'ma200': 28029.04}, {'date': '2026-11-13', 'close': 27943.74, 'ma200': 28039.34},
      {'date': '2026-11-16', 'close': 27197.15, 'ma200': 28047.57}]
OLD = {'state': '正常', 'since': '2026-11-11', 'basis_date': '2026-11-12'}


def lv(*rows):
    return [{'date': d, 'close': 101.0 if up else 99.0, 'ma200': 100.0} for d, up in rows]


class MissedTest(unittest.TestCase):
    def test_sessions_between_skips_weekend_and_holiday(self):
        self.assertEqual(sessions_between('2026-11-12', '2026-11-16'), ['2026-11-13'])
        self.assertEqual(sessions_between('2026-11-25', '2026-11-27'), [])   # 感恩節
        self.assertEqual(sessions_between('2026-12-22', '2026-12-23'), [])

    def test_real_case_1113(self):
        pl = position_state(OLD, 27197.15, 28047.57, '2026-11-16')
        m = missed_report(OLD, pl, LV, 'NDX')
        self.assertEqual((m['late_sessions'], [r['date'] for r in m['days']]), (1, ['2026-11-13']))
        for w in ('11/13 收盤沒有產生 NDX 報告', '跌破 MA200 28,039.34', '原應於 11/16 收盤減到 50%', '改於 11/17 收盤執行', '晚了 1 個交易日'):
            self.assertIn(w, m['text'])
        self.assertEqual((pl['since'], pl['switched_today']), ('2026-11-16', True))   # 水位判定不受影響

    def test_spx_text_is_not_a_basket_action(self):
        t = missed_report(OLD, position_state(OLD, 27197.15, 28047.57, '2026-11-16'), LV, 'SPX')['text']
        self.assertNotIn('減到 50%', t)
        self.assertIn('科技籃倉位跟 NDX', t)

    def test_no_gap_is_silent(self):
        old = dict(OLD, basis_date='2026-11-13')
        self.assertIsNone(missed_report(old, position_state(old, 1, 2, '2026-11-16'), LV, 'NDX'))
        self.assertIsNone(missed_report(None, position_state(None, 1, 2, '2026-11-16'), LV, 'NDX'))

    def test_other_paths(self):
        d = ('2026-12-15', '2026-12-16')
        old = {'state': '正常', 'since': 'x', 'basis_date': '2026-12-14'}
        run = lambda c, *f: missed_report(old, position_state(old, c, 100.0, '2026-12-17'), lv(*zip(d, f)), 'NDX')
        self.assertIn('動作不受影響', run(101, True, True)['text'])
        self.assertIn('沒有延誤', run(99, True, True)['text'])
        self.assertIn('今天不用動作', run(101, False, True)['text'])
        self.assertIn('今天又回到正常', run(101, True, False)['text'])
        self.assertEqual(run(99, False, False)['late_sessions'], 2)
        self.assertEqual(run(99, True, False)['late_sessions'], 1)

    def test_missing_price_is_said_out_loud(self):
        for levels in (None, [], LV[:1]):
            m = missed_report(OLD, position_state(OLD, 27197.15, 28047.57, '2026-11-16'), levels, 'NDX')
            self.assertIsNone(m['late_sessions'])
            self.assertIn('無法補判水位', m['text'])

    def test_apply_clears_old_and_survives_rerun(self):
        la = {'position_level': position_state(OLD, 27197.15, 28047.57, '2026-11-16')}
        first = apply_missed(la, OLD, LV, 'NDX')
        self.assertEqual(apply_missed(la, la['position_level'], LV, 'NDX'), first)      # 同日重跑保留
        prev = la['position_level']
        la['position_level'] = position_state(prev, 27001.78, 28053.88, '2026-11-17')
        self.assertIsNone(apply_missed(la, prev, LV, 'NDX'))                            # 隔天正常就消失
        self.assertNotIn('missed_days', la)

    def test_banner_order(self):
        pl = position_state(OLD, 27197.15, 28047.57, '2026-11-16')
        la = {'position_level': pl, 'summary_line': 'SUMMARY', 'amp_hit_rate': {'n': 0, 'note': ''}, 'holding_action': holding_action(pl, '2026-11-17')}
        self.assertNotIn('漏跑提醒', banner_html(la))
        apply_missed(la, OLD, LV, 'NDX')
        h = banner_html(la)
        self.assertLess(h.index('從全滿<b>減到一半</b>'), h.index('漏跑提醒'))      # 先講動作，再講漏跑，技術摘要在最後
        self.assertLess(h.index('漏跑提醒'), h.index('對現有科技'))
        self.assertLess(h.index('對現有科技'), h.index('SUMMARY'))


def series(n, end='2026-12-22'):
    """有漲有跌、會多次穿越 MA200 的合成收盤。"""
    import math
    ix = pd.bdate_range(end=end, periods=n)
    return pd.Series([1000 + 150 * math.sin(i / 60) + 20 * math.sin(i / 7) for i in range(n)], index=ix)


def cmp(c, since=A.SPLIT):
    return A.rule_compare(c, c.rolling(50).mean(), c.rolling(200).mean(), 'T', since)


class CompareTest(unittest.TestCase):
    def test_short_history_refused_not_wrong(self):
        c = series(1500)
        since = str(c.index[-215].date())
        long = cmp(c, since)
        self.assertEqual(long['days'], 214)
        with self.assertRaises(ValueError):
            cmp(c.iloc[-400:], since)
        near = str(c.index[-150].date())
        self.assertEqual(cmp(c.iloc[-400:], near)['current_pct'], cmp(c, near)['current_pct'])

    def test_levels_agree_with_report_rules(self):
        c = series(1500)
        for cut in range(1200, 1500, 7):
            x = c.iloc[:cut]
            m50, m200 = x.rolling(50).mean(), x.rolling(200).mean()
            r = A.rule_compare(x, m50, m200, 'T', str(x.index[-30].date()))
            st = position_state(None, float(x.iloc[-1]), float(m200.iloc[-1]), 'd')['state']
            self.assertEqual(r['current_now'], 100 if st == '正常' else 50)
            self.assertEqual(r['shadow_now'], A.regime_shadow(x, m50, m200)['shadow_target_pct'])

    def test_block_uses_long_history_then_falls_back_then_says_so(self):
        c = series(1500)
        with mock.patch.object(A.yf, 'download', return_value=pd.DataFrame({'Close': c})) as d:
            got = A.compare_block('^NDX', c.iloc[-150:], 'NDX')      # 短序列本身算不了，要靠長歷史
            self.assertEqual(got, A.rule_compare(c, c.rolling(50).mean(), c.rolling(200).mean(), 'NDX'))
            self.assertEqual(d.call_args.kwargs['start'], A.CMP_START)
        with mock.patch.object(A.yf, 'download', side_effect=ConnectionError('x')):
            self.assertNotIn('error', A.compare_block('^NDX', c.iloc[-400:], 'NDX'))
            bad = A.compare_block('^NDX', c.iloc[-150:], 'NDX')
        self.assertIn('今日無法計算', bad['line'])
        self.assertIn('error', bad)
        self.assertNotIn('current_pct', bad)
        hole = c.drop(c.index[-20:-10])                              # 中間缺列 → 改用原本的序列，不用缺日的長歷史
        with mock.patch.object(A.yf, 'download', return_value=pd.DataFrame({'Close': hole})):
            x = c.iloc[-400:]
            self.assertEqual(A.compare_block('^NDX', x, 'NDX'), A.rule_compare(x, x.rolling(50).mean(), x.rolling(200).mean(), 'NDX'))
        with mock.patch.object(A.yf, 'download', return_value=pd.DataFrame({'Close': c * 1.01})):   # 最後收盤對不上 → 不採用
            self.assertIn('今日無法計算', A.compare_block('^NDX', c.iloc[-150:], 'NDX')['line'])


if __name__ == '__main__':
    unittest.main()

"""SPX 瘦身與振幅候選（2026-12-23）：候選公式、計分、今天的變化、舊敘事不殘留。只用假資料，不連網。"""
import math
import os
import sys
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, 'scripts'))
import mech_lib as ml  # noqa: E402
import plain_card  # noqa: E402
import spx_daily_mech as m  # noqa: E402

AMP = {'amp_forecast_pct': 0.848, 'band_50_pct': [0.618, 1.108], 'r0_rule27_ref_pct': 1.543, 'atr14_pct': 1.725}


class BlendTest(unittest.TestCase):
    def test_formula_and_band_scale(self):
        f = ml.blend_forecast(AMP)
        self.assertAlmostEqual(f['range5_pct'], 1.361, 3)
        x = math.exp(-0.0038 + 0.7940 * math.log(0.848) + 0.3623 * math.log(1.361))
        self.assertAlmostEqual(f['blend_pct'], x, 3)
        self.assertAlmostEqual(f['blend_band_hi'] / f['blend_pct'], 1.108 / 0.848, 2)

    def test_missing_inputs_give_nothing(self):
        for k in ('amp_forecast_pct', 'r0_rule27_ref_pct', 'atr14_pct'):
            self.assertEqual(ml.blend_forecast({**AMP, k: None}), {})
        self.assertEqual(ml.blend_forecast({**AMP, 'atr14_pct': 9}), {})

    def test_grade_and_summary_only_count_registered_days(self):
        self.assertEqual(ml.blend_grade({'A_pct': 1}, 1.0), {})
        g = ml.blend_grade(ml.blend_forecast(AMP), 1.0)
        self.assertTrue(g['blend_in_band'])
        old = {'log_err': 0.9, 'in_band': False}
        self.assertEqual(ml.blend_summary([old])['n'], 0)
        t = ml.blend_summary([old, {'log_err': 0.2, 'in_band': True, **g}])
        self.assertEqual((t['n'], t['mean_log_err_A'], t['coverage_A_pct']), (1, 0.2, 100.0))
        self.assertIn('由他決定', t['verdict_rule'])


class ChangesTest(unittest.TestCase):
    OLD = {'close': 7349.16, 'vix': 16.96, 'data_basis': '2026-12-21 US close', 'position_level': {'pct': -0.45}, 'amplitude': {'A_pts': 61.1},
           'technicals': {'ma20': 7200.0, 'ma50': 7340.0}, 'market_state': {'state': '修正'}}
    TD = {'close': 7318.07, 'vix': 17.35, 'ma20': 7220.0, 'ma50': 7335.0, 'market_state': {'state': '熊市'}}
    EV = {'date': '2026-12-22', 'actual_pts': 45.2, 'A_pts': 61.1, 'pos': 'low'}

    def pl(self, pct, sw=False):
        return {'pct': pct, 'switched_today': sw, 'ma200': 7385.07}

    def test_plain_items(self):
        c = m.changes(self.OLD, self.TD, self.pl(-0.91), 62.1, self.EV)
        t = '\n'.join(c['items'])
        for x in ('比預估的範圍小', '下面 0.5% → 下面 0.9%，拉遠了', '收盤跌破 50 日線（7,335）', '61 點 → 62 點，差不多', '17.0 → 17.4，差不多', '修正 → 熊市'):
            self.assertIn(x, t)
        self.assertNotIn('20 日線', t)
        self.assertEqual(c['vs'], '2026-12-21')

    def test_switch_and_first_run_without_history(self):
        self.assertIn('收盤站上 200 日線（7,385）', '\n'.join(m.changes(self.OLD, self.TD, self.pl(0.3, True), 62.1, self.EV)['items']))
        self.assertEqual(len(m.changes({}, self.TD, self.pl(-0.9), 62.1, self.EV)['items']), 1)

    def test_card_shows_changes_for_both(self):
        base = {'trade_date': '2026-12-23', 'data_basis': '2026-12-22 US close', 'close': 7318.07, 'change_pct': -0.42, 'changes': {'vs': '2026-12-21', 'items': ['變化<甲>']}}
        for sym in ('SPX', 'NDX'):
            self.assertIn('變化&lt;甲&gt;', plain_card.card_html({**base, 'symbol': sym}, '', ml.hu, ml.md))

    def test_ndx_reads_vxn_shadow_state_and_60_day_low(self):
        old = {**self.OLD, 'vxn': 22.7, 'regime_shadow': {'state': '修正'}}
        td = {**self.TD, 'vxn': 23.72, 'low': 7290.4, 'high': 7330.0}
        t = '\n'.join(ml.changes(old, td, self.pl(-0.91), 62.1, self.EV, fear='vxn', state='regime_shadow', now={'state': '熊市'}, facts={'low_60d': True, 'high_60d': False})['items'])
        for x in ('市場緊張程度（VXN）：22.7 → 23.7，升高', '市場狀態：修正 → 熊市', '最近 60 天的最低點（7,290）'):
            self.assertIn(x, t)
        self.assertNotIn('VIX', t)
        self.assertNotIn('最高點', t)


class RegimeTest(unittest.TestCase):
    def test_copied_not_judged(self):
        d = {'regime': 'x', 'pullback_1d': 1.0}
        td = {'regime': {'regime_avg_5d': 66.6, 'base_5d_pullback': 61.81, 'regime_avg_vs_base': 4.8, **{k: {'regime': k, 'pullback_5d': 5.0} for k in ('vix', 'trend', 'ma20_ext')},
                         'horizon_1d': {'regime_avg_1d': 38.3, 'base_1d_pullback': 32.75, 'regime_avg_vs_base': 5.5, 'vix': d, 'trend': d, 'ma20_ext': d}}}
        self.assertEqual(m.regime_check(td)['h1d']['vs_base'], 5.5)   # NDX 報告的 SPX 對照讀這一欄
        self.assertIsNone(m.regime_check({'regime': {'horizon_1d': None}}))
        self.assertIsNone(m.regime_check({}))


class FoldTest(unittest.TestCase):
    def test_position_can_fold_and_marker_survives(self):
        b = ['<h2>一</h2>', '<p>A</p>', ml.P3_POS[0] + '\n<h2>部位水位（x）</h2>\n<p>P</p>\n' + ml.P3_POS[1], '<footer>F</footer>']
        out = '\n'.join(plain_card.fold(b, '', keep_position=False))
        self.assertEqual((out.count('<details'), out.count('</details>')), (2, 2))
        self.assertIn('<summary>部位水位（x）</summary>', out)
        self.assertEqual((out.count(ml.P3_POS[0]), out.count(ml.P3_POS[1])), (1, 1))
        self.assertIn('NEW', ml.inject_position(out, ml.P3_POS[0] + 'NEW' + ml.P3_POS[1]))


if __name__ == '__main__':
    unittest.main()

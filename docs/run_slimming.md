# 排程瘦身：記帳腳本與影子模式

每天的排程原本要手寫一支一次性記帳腳本（`spx_update_MMDD.py`、`ndx_ledger_MMDD.py`、`ndx_last_MMDD.py` 等），再手寫整份 HTML。
現在把固定公式收成 `scripts/` 下的參數化腳本，模型只需要寫當天的敘事 JSON。

**目前狀態：排程照舊，還沒接上。** 先跑 5 個交易日的影子模式，確認腳本和手寫記帳的數值一致，再改 SKILL。

## 腳本

| 腳本 | 做什麼 | 寫檔 |
|---|---|---|
| `scripts/spx_daily_mech.py` | SPX 三本帳（track_record／pnl_ledger 含 shadow_ledger／last_analysis 數值欄位） | 只有加 `--out` 才寫帳本 |
| `scripts/ndx_daily_mech.py` | NDX 兩本帳（ndx_track_record／ndx_pnl_ledger 含 shadow_ledger） | 只有加 `--out` 才寫帳本 |
| `scripts/ndx_last_mech.py` | `ndx_last_analysis.json`（SPX 的 A、VIX、regime 直接讀 SPX 當天的 last_analysis） | 只有加 `--out` 才寫 |
| `scripts/render_spx_html.py`／`render_ndx_html.py` | 兩份 HTML 報告，數字與表格由帳本產生，版型沿用前一份報告的 `<head>` | 寫 `--out` 指定的檔 |
| `scripts/daily_run.py` | 上面幾支串起來：記帳 → 渲染；加 `--out` 時同時寫 `spx/`、`ndx/` 的 `index.html`，從不碰 `docs/index.html` | 只有加 `--out` 才寫 |
| `scripts/shadow_check.py` | 影子比對：從 git 取分析 commit 前後的帳本，重算後逐欄比對 | 只寫比對報告，不寫帳本 |
| `scripts/mech_lib.py` | 共用函式（讀寫、判定 session、影子單成交、比對） | — |

只用 Python 標準庫，所有檔案讀寫都是 UTF-8（Windows 預設 cp950 也能跑）。報告預設寫在 `scripts/*.txt`，已被 `.gitignore` 排除。

## 影子模式（排程照舊，另跑腳本比對 5 個交易日）

不用寫敘事 JSON：`shadow_check.py` 直接拿實跑寫進帳本的敘事文字，只重算公式。每天排程 commit／push 完之後，在本機 repo 執行：

```bash
git pull
```

```bash
python scripts/shadow_check.py --symbol spx --since 2026-11-04 --all --report scripts/shadow_check_spx.txt
```

```bash
python scripts/shadow_check.py --symbol ndx --since 2026-11-04 --all --report scripts/shadow_check_ndx.txt
```

`--since` 填影子期第一天的報告日，之後每天重跑會把影子期內每次實跑一起重算（報告覆寫）。也可以直接給 commit：`python scripts/shadow_check.py --symbol spx <sha>`。

### 怎麼讀報告

每次實跑一段：`## spx <commit>（報告日 …，判定 …）：數值差異 N、字串差異 M、欄位有無 K`。

- **數值差異必須是 0。** 唯一的已知例外是 SPX `track_record.json:summary.brier.excluded_flat`（腳本 30、實跑 29）：實跑 10/28 判定 flat 時漏加這個欄位，之後每天照抄，帳本修正前每天都會出現。
- **字串差異**只會出在腳本產生的模板句（`note_latest`、`backtest_prev.shadow`、`rule66`、NDX 的 rule57／58／59 與 `backtest_prev.predicted`／`amp`、漂移基準說明）：實跑每天措辭不同，不影響帳。
- **輸入修正**：git 裡的 `data/` 快照（GitHub Actions 抓的）和本機實跑抓到的數據不同的欄位，以帳本記下的為準。這是說明，不算差異。當天的快照還沒進 git 時，會改用本機的 `scripts/today_data.txt`／`ndx_today_data.txt`（trade_date 要對得上）。
- 有數值差異時結束碼是 1。

每天把「數值差異」那一行記進 handoff_log。連續 5 個交易日除了上面那個已知例外都是 0，就可以進入上線步驟。有新的數值差異時，先判斷是手寫記帳錯、還是腳本錯，再決定修哪邊。

### 也可以跑單元測試

```bash
python -m unittest discover -s tests -p "test_run_slimming.py"
```

測試會從 git 重建 2026-10-20 起每一次 SPX／NDX 實跑，把每日差異表印到 stderr。影子期新增的實跑會自動納入；出現未說明的差異（例如新的數值差異）測試就會失敗。

## 上線後模型每天還要寫的部分

模型每天只寫一份敘事 JSON（加上 NDX 的 aux 數據），交給 `daily_run.py`：

```bash
python scripts/daily_run.py --symbol spx --docs docs --today scripts/today_data.txt --narrative narrative_MMDD.json --out docs
```

```bash
python scripts/daily_run.py --symbol ndx --docs docs --today scripts/ndx_today_data.txt --aux ndx_aux.json --narrative narrative_MMDD.json --out docs
```

敘事 JSON 的區塊（沒寫的欄位用預設模板；頂層區塊整段取代，`amplitude`、`predictions`、`backtest_prev`、`rule_status` 等只覆蓋給到的子鍵）：

- **SPX**
  - `track`：`grade_note`、`bias`、`amp_note`，gap day 另給 `gap_note`（接在原文後面）
  - `pnl`：`day_note`、`honest_read`、`shadow_note_long`／`short`，30 分 K 看到的 `shadow_fill_time_et`／`shadow_stop_time_et`（只影響說明）
  - `last_analysis`：`plain_news`、`event_day`（`{is_event_day, note}`，沒給＝「未標註」）、`news_check`、`rating`、`amplitude.note`、`backtest_prev.summary`（gap day 另給 `gap_day`）、`rule_status` 裡 rule63／64／65／66／16／17 以外的規則
  - `rule_candidates_append`：只寫要接在原文後面的字
  - `html`（全部選填）：`notes_catalyst`、`notes_watch`、`footer_note`
  - 2026-12-23 起停寫（見最後一節）：支撐壓力、費波、纏論、波浪、葛蘭威爾、監控清單、廣度與均線判讀、盤前宏觀層
- **NDX**
  - `track`：`note`、`sample_caveat`、`brier_honest_read`、`amp_note`、gap day 的 `gap_note`
  - `pnl`：`day_note`、`honest_read`、`fill_type_long`／`short`、`exit_type_long`／`short`、gap day 的 `gap_note`
  - `last_analysis`：`plain_news`、`event_day`（`{is_event_day, note}`，沒給＝「未標註」）、`news_check_rule49`、`rating`、`data_quality`、`candidate_updates`、`amplitude.note`、`backtest_prev.actual`／`shadow`（含 30 分 K 的時間）
  - `system_rules_notes_extra`：rule55～59 以外的規則註記
  - `html`（全部選填）：`notes_catalyst`、`notes_watch`、`data_note`
  - 2026-12-24 報告起停寫（見最後一節）：七維分析、支撐壓力、費波、纏論、波浪、情景、觀察點、新聞長文、SPX 對照長文
  - `--aux`（當天另外量的數據，原樣搬進對應區塊）：`{"volatility_scale": {"atr14_pct", "range5_pct", …}, "breadth": {"qqqe_qqq_ratio", "chg_1d_pct", …}, "sector": {"soxx_close", …}, "macro": {"tnx", "vix", "vxn", "dxy", …}}`

**數字不要寫進敘事。** 收盤、A、區間、成交價、停損、勝率、Brier、累積 bp 都由腳本從帳本算。

## 腳本會擋下、要人工處理的情況

- 同一份收盤已分析過（等同 `check_duplicate.py` 的 DUPLICATE）
- amplitude 缺、`stale` 或 `as_of` 不是當天（照 SKILL 寫「振幅資料缺」）
- 有實單（SPX `trades_pending`、NDX `trades_pending.trades`），或方向偏離 50：腳本只涵蓋 Phase 3 休眠期
- 待判定預測的目標日不在 today_data 的 `recent_5` 裡（連續漏跑超過 3 個交易日）
- NDX 部位水位（rule59）切換或處於半倉
- SPX 部位水位切換或處於半倉（2026-11-04 起與 NDX 同一段判定，`mech_lib.position_level`）
- NDX 跑的時候 SPX 當天還沒跑完

gap day（例如 10/26：前一個收盤沒做分析）會自動處理：待判定預測照常用目標日的 OHLC（取自 `recent_5`）判定，gap day 寫進各 `summary.gap_days`。
美股假日不會自動跳過（`next_bday` 只跳週末），假日前一天要加 `--report-date`。

## 上線步驟（都不在這次的改動裡）

1. 影子模式 5 個交易日：排程照舊，每天跑 `shadow_check.py`，結果記進 handoff_log。
2. 沒有新的數值差異 → 改 SPX／NDX SKILL 的 Step 2／5／6：寫敘事 JSON → 跑 `daily_run.py --out docs` → 讀報告確認 → commit／push。
3. 依慣例交 Codex 做隔離驗收。

另外兩件可以順手處理、但這次沒動：帳本 `excluded_flat` 的修正（要改 `docs/`），以及 `track_record.summary` 每天新增一個 `always_neutral_baseline_YYYYMMDD` 鍵（改成單一鍵每天覆寫，屬帳本格式變更）。


## Phase 3 修正欄位（2026-11-04）

兩邊的 `last_analysis`／`ndx_last_analysis` 與 HTML 多了：

- `position_level`（SPX 新增；NDX 原本就有，改為共用 `mech_lib.position_level`）：close > MA200 → 正常，否則半倉；起算日在 `track_record.json` 的 `position_gate.events`。
- `amp_hit_rate`：A 的 50% 區間命中率，逐筆用 `band_lo`／`band_hi` 與 `actual_range_pct` 重判，NDX 與 SPX 各用自己的 `amp_track`。
- `event_day`：`{is_event_day, note}`，敘事給值；沒給顯示「未標註」，不猜。
- `summary_line` 與 HTML 頁面頂端摘要區塊：資料日、方向、A、關鍵價位／MA200、預報日是否事件日。
- `holding_action`（方案 G，2026-11-10）：報告第一句＝對現有持股的動作，只有 維持／加碼／減碼（含目標百分比）。分母是「科技／NDX／QQQ／半導體」這一籃＝100%，不是帳戶總曝險；兩邊都看 NDX 閘門（prc-014，判定式未改）；「新增多單」另起一行（固定不新增，rule57）；出清不是可執行動作，只寫「另案討論」。附 `semis_ref`（來自 today_data 的 `semis_daily`，僅供參考、不改水位）。HTML 頁首順序：動作句 → 新增多單 → 半導體參考 → 摘要行。

模型手寫報告時用 `scripts/phase3_fields.py` 產生並注入（可重複執行；SPX 可加 `--ndx-today` 指定 NDX 資料檔）；`daily_run.py` 已內建全部五項（`holding_action` 於 2026-11-10 接上）：第一句寫進 last_analysis 的 `holding_action` 與 `rating` 開頭、HTML 頁首；SPX 的 NDX 閘門依序取 `--docs` 的 ndx_last_analysis.json（基準日相符）→ `--ndx-today` 檔（預設 scripts／data 的 ndx_today_data.txt）→ 沿用前一日並註明資料落後。記帳腳本改用 `mech_lib.position_state`（判定式與 `position_level` 相同），切換／半倉不再停下，切換日由 `daily_run.py` 補記 `position_gate.events`。

## 頁首白話卡片與章節收合（2026-12-23）

`scripts/plain_card.py`：頁首改成白話卡片，原本的動作句、摘要行、命中率原文收進「技術版摘要」；各章節收成可點開的區塊，內容與順序不變，「部位水位」維持展開。只改呈現，不重算、不寫帳本。

敘事 JSON 可在 `last_analysis` 加 `plain_news`＝`{"date": 資料日, "items": [最多 3 句白話]}`，顯示在「怎麼了」那一列；沒有或日期不是這次的資料日就不顯示。

## SPX 報告瘦身與振幅候選（2026-12-23，Johnny 核准）

- **頁面**：頁首卡片多一列「和前一份比」（`last_analysis.changes`，由 `mech_lib.changes` 產生的白話）；下面只留成績單、試跑中的新算法、市場狀態與兩套規則、市場筆記速記、部位水位，全部收合。敘事 JSON 的 `html` 區塊改為選填。NDX 頁面隨後照同一套改（見下）。
- **資料**：`regime_check`、`breadth`、`technicals` 由腳本直接搬 today_data（NDX 的 SPX 對照要讀前兩個）。每天重寫的敘事欄位這次沒給就移除，不留前一天的舊文字。
- **帳本與規則沒有改**：用新腳本加瘦身敘事連續重播 12/4～12/23 的 14 次實跑，`track_record`、`pnl_ledger` 的數值與實跑完全相同。
- **振幅候選**（`mech_lib.BLEND_*`，2026-12-24 登記）：`amplitude.blend_pct` 是預報，隔天在 `amp_track.entries[].blend_*` 計分，累計在 `amp_track.summary.blend_trial`。只記錄，正式預報仍是 A。滿 60 筆回報 Johnny，由他決定；60 筆不足以單獨證明候選比較好（2013～2026 任取 60 天，候選贏 A 的比例約 70%）。

### NDX 瘦身（2026-12-24 報告起）

- 版面和 SPX 同一套：頁首卡片＋收合的成績單、試跑中（A2）、市場狀態與兩套規則、市場筆記速記、部位水位。
- 停寫的原因：2010 年至今，最近支撐守住 51.9%（隨機 53.3%）、最近壓力 44.0%（隨機 44.7%）；過去 76 份報告自己畫的價位也和隨機沒有差別。
- 「今天的變化」改成白話，兩套共用 `mech_lib.changes`。
- 帳本與規則不變；`ndx_last_analysis.json` 的 `regime_check`、`spx_cross_check`、`volatility_scale`、`technicals`、影子單等由腳本產生的欄位照舊。

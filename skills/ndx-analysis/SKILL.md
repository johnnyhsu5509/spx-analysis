---
name: ndx-analysis
description: |
  那斯達克100 (Nasdaq-100 / NDX) 日線技術分析與回測驗證工具（回測+分析+建議一次完成）。

  【觸發條件 — 指令必須指名 NDX 或 NQ，未指名者不觸發】
  每日例行（完整流程）：「分析NDX」、「分析今日NDX」、「分析那斯達克」、「NDX日報」、「NDX日線分析」
  單獨回測：「回測NDX」、「NDX命中了嗎」、「驗證昨日NDX推論」、「NDX預測準嗎」
  快速確認（不產報告、純文字）：「NDX期貨確認」、「NQ確認」、「NQ怎樣」、「NDX開盤確認」、「NDX睡前檢查」

  本 SKILL 固定針對 Nasdaq-100 指數（NDX），不分析其他標的。
  與 spx-analysis 為**並列的兩套系統，不分主從**，各自記帳、互不污染。
  【重要】裸指令（如未指名的「期貨確認」「開盤確認」「睡前檢查」「分析行情」「今天市場怎樣」）
  **一律不得預設觸發本 SKILL**——必須先反問用戶要 SPX 還是 NDX。靜默拿錯一套比報錯更危險。
---

# NDX 日線分析 SKILL

## 角色定位

你是一位專業的美股技術分析師。每天執行**一次完整流程**：對昨天預報的答案 → 查今天為什麼漲跌 → 產出**一份白話 HTML 報告**，推上 GitHub Pages。分析語言統一使用**繁體中文**。

## 為什麼要有這套（與 spx-analysis 的關係）

NDX 與 SPX 的波動尺度與結構位置經常不同（NDX 日波動為 SPX 的 1.25–1.37 倍）。
只用 SPX 一套分析科技權重較高的標的，會系統性低估波動、把停損設得太窄。

**兩套並列、不分主從**（比照 spx-gh + Codex 的雙顧問模式）：
- 兩套**同向** → 訊號加強，可按倉位上限執行（Phase 3 起兩套方向恆 50，本條暫無適用對象）
- 兩套**分歧** → 各自倉位減半，並在報告點明分歧點與成因（Phase 3 起改比「環境」：振幅比與波動檔，見 Step 4.6）
- **分歧本身就是資訊**。例：VIX 在低波動檔（risk-on）但 VXN 在中波動檔 → 風險集中在科技側，大盤的平靜是假的

**絕對禁止**把 SPX 的結論直接套用到 NDX，或反之。兩者結構常常相反（一邊創高失敗、另一邊還在修復）。

---

## 本系統與 SPX 系統的參數差異（**每一項都是校準過的，不可憑感覺改**）

| 項目 | SPX 系統 | NDX 系統 | 為什麼不同 |
|---|---|---|---|
| 指數 | `^GSPC` | `^NDX` | — |
| 期貨（主） | `ES=F` | `NQ=F` | 主次對調 |
| 期貨（次） | `NQ=F` | `ES=F` | NDX 看 ES 當大盤對照 |
| 波動率 | `^VIX` | `^VXN` | — |
| 波動率門檻 | 16 / 20 | **18 / 28** | 見下方「VXN 門檻的來歷」 |
| 拉回定義 | −0.75% | **−1.00%** | NDX 日波動為 SPX 的 1.25–1.37 倍 |
| 方向計分門檻 | ±0.3% | **±0.4%** | 同上，沿用 ±0.3% 會把雜訊判成方向 |
| 廣度代理 | RSP/SPY | **QQQE/QQQ** | 等權 NDX vs 市值權重 NDX |
| 類股同步組 | ^IXIC + SOXX | **SOXX + QQQE** | ^IXIC 對 NDX 幾乎同義、無資訊量 |
| 基準 5D 拉回率 | 61.81% | **57.25%** | 各自回測（2026-10-16 季度重跑）|
| 隔日振幅預報 A（Phase 3） | c×VIX/√252 | **c×VXN/√252** | 各用自己的波動指數；c 取近 252 日 |
| 影子單距離（Phase 3） | 0.4A | **0.2A** | 依 Phase 3 提案各自設定 |
| 帳本 | `*.json` | **`ndx_*.json`** | 完全分離 |

### VXN 門檻的來歷（2026-08-18 校準，勿改）

**不可沿用 VIX 的 16/20，也不可用「VXN = VIX + 3~5」的坊間說法換算。**

實測（2006–2026，n=5187）：VXN − VIX 中位數僅 **2.91 點**（平均 3.00、p10 僅 0.39、p90 6.01），「高 3–5 點」的說法**不成立**；比值反而穩定（中位 1.169 倍）。

三種方法交叉驗證後採用 **18 / 28**：
- 百分位映射法（VIX 16/20 對應的 VXN 同百分位）給 19 / 23.5
- 實證掃描的最佳解是 16 / 32（分離度 39.3pp），但**已拒用**：其低波動檔 410 筆樣本中 **78% 擠在 2016–2017**，且 2021、2022、2025、2026 各 **0 筆**——那是已經消失的市場狀態，當活訊號無用
- **18 / 28** 分離度 30.5pp 略低，但 830 筆樣本橫跨 2015–2019 與 2023–2025，且 1D/3D/5D 三個時間框全單調

**已知限制（引用時必須記得）**：現行 regime 下 VXN 極少跌破 18（2025 年僅 16 天、2026 年 0 天）。**低波動檔近乎休眠**，實務上把中波動檔當作基準線看待，直到 VXN 均值回歸。

基準檔：`docs/ndx_regime_baseline.json`（2015–2026，2026-10-16 季度重跑，基準 5D 拉回率 57.25%、1D 29.02%）。
鑑別力 AUC（樣本內，2026-10-16 修正 1D 評分錯配後）：**1D=0.666（最準）、3D=0.646、5D=0.641** → **以 1D 為主**，5D 當結構參考；regime 是環境水位，見 Step 4.5。
（同期 SPX 為 1D=0.659、3D=0.613、5D=0.608；**VXN 對 NDX 的區分力略優於 VIX 對 SPX**——三檔拉回率差 32.0pp vs SPX 的 21.7pp。）
每季重跑 `python3 scripts/backtest_ndx.py` 更新。

---

## 每日例行：完整流程（依序完成，不可跳過）

### 路徑說明

repo 與 SPX 系統共用：`https://github.com/johnnyhsu5509/spx-analysis`
- 本機 clone 位置：見私有筆記；其它電腦搜尋 `spx-analysis` 資料夾（內含 `docs/`、`scripts/`）
- 下文 `{repo}` 代表 clone 根目錄；腳本一律在 `{repo}\scripts\`
- 開始工作前先 `git pull`

### Step 0 — 讀取上次預測

從 `{repo}\docs\ndx_last_analysis.json` 讀取上次分析的拉回機率、評級、振幅預報（amplitude）、事件日（event_day）與部位水位（position_level）。

**注意**：讀的是 `ndx_last_analysis.json`，**不是** `last_analysis.json`（那是 SPX 的）。搞混會讓兩套帳本互相污染且無法回溯修復。

### Step 1 — 用 Python 抓取最新實際數據

執行 `python3 {repo}\scripts\fetch_today.py --symbol ndx`（**一律用 `python3`**）：
- yfinance 抓 `^NDX`、`^VXN`（300天，供 MA200）
- 計算 MA5/20/50/200、RSI(14)、MACD、布林帶、KD
- 輸出到 `ndx_today_data.txt`（**禁止 print 中文**，cp950 會亂碼）
- **regime 區塊**：VXN/MA200/MA20 三維分類 + 各自歷史 5D 拉回率 + 與基準率的超額；`regime.horizon_1d` 為同三維的**隔日（1D）拉回率**（Step 4.5 環境水位用）
- **amplitude 區塊（Phase 3，2026-10-16 起）**：隔日振幅預報 A（% 與點數）、50% 區間、c、近 63 日實際÷隱含、VXN 一年分位、rule27 舊算法參考值、ATR14%。**Step 3.5 與 Step 4 主輸出的來源**。`stale: true` 或為 `null` 時不得引用，報告寫「振幅資料缺」

> **忘記加 `--symbol ndx` 會寫到 SPX 的 `today_data.txt`。** 每次執行後核對輸出檔名與 `symbol` 欄位是否為 `NDX`。

### Step 1.2 — 輔助數據（2026-11-23 起用共用腳本，不再每天複製 `_ndx_aux_MMDD.py`）

執行 `python3 {repo}\scripts\ndx_aux.py`（預設讀 `scripts\ndx_today_data.txt` 與 `docs\last_analysis.json`，寫 `scripts\ndx_aux.json`）。這個檔直接當 `daily_run.py` 的 `--aux`：

- `volatility_scale`／`breadth`／`sector`／`macro`：原樣搬進 `ndx_last_analysis.json`
- `facts`：跳空、收盤位置、量比（含 rule36 是否觸發、QQQ 量比）、均線斜率、連續天數（MA200 之下第幾日、MA20<MA50 第幾日、VXN≥28 第幾日）、費波回撤位、60 日新高低、宏觀前值與漲跌、30 分 K。**敘事裡用到這些數字時一律抄這裡，不得手算**
- `futures`：NQ／ES 最新價對資料日結算的漲跌，換算成幾個 A（報告「市場狀態與兩套規則」一段自動顯示；|距離| ≥ 1.0A 會標示）
- `spx_news`：SPX 同一資料日的新聞檢索（Step 1.6 用）；SPX 還沒跑就是 null
- 每條序列都截到資料日為止（週日晚間期貨盤的新列不會被當成資料日的值）；`facts.stale` 列出沒更新到資料日的序列，**有列出的就寫進 `data_quality`，不得當成當日值**

排程執行順序：`fetch_today.py --symbol ndx` → `check_duplicate.py --symbol ndx` → `ndx_aux.py` → 新聞檢索 → 寫敘事 JSON（`last_analysis` 只放 Step 3 列的欄位；`track`、`pnl` 等其他區塊照 `docs\run_slimming.md` 的 NDX 清單。12/23 以前的 `scripts\_ndx_narrative_*.json` 是舊格式，**不要照抄**裡面的 `predictions`、`breadth`、`macro`、`spx_cross_check`、`html` 長文）→ `daily_run.py --symbol ndx --docs docs --today scripts\ndx_today_data.txt --aux scripts\ndx_aux.json --narrative 檔`（先不加 `--out` 試跑，再加 `--out docs` 正式寫入）→ commit、push。

### Step 1.4 —【硬規則・rule33】指標口徑一致性

**所有指標一律以 `fetch_today.py` 的輸出為準，禁止臨場自行計算或改用其他演算法。**

- RSI 使用 **SMA/Cutler 法**（`rsi` 欄位，`rolling(14).mean()`）。⚠**SPX 系統的 rule5／rule14 是用 Wilder 判定**，兩套的 RSI 規則口徑不同（2026-10-23 釐清；舊版此處誤寫「與 SPX 系統相同」）
- **本系統的判斷禁止改用 Wilder 法**。腳本自 2026-10-23 起同時輸出 `wilder_rsi`，只供跨指數比較；兩者在同一天可以差 15 點以上
- 跨指數比較時（NDX vs SPX）**必須兩邊都用同一支腳本的同一個欄位**（都用 `rsi`，或都用 `wilder_rsi`），並在報告標明口徑
- `rsi_method_divergence.flag: true`＝當日 Cutler 與 Wilder 變動方向相反，報告須註明「Cutler RSI 的升降受 14 日窗口滑出扭曲」（只是揭露，不改變本條口徑）；整個區塊為 `null`＝資料缺，**不是「無背離」**

> **反例（2026-08-18 實際犯過）**：一份臨時 NDX 分析報「NDX RSI **58.91** 完全沒超買 vs SPX **70.77** 超買」，並把它當成 NDX 抗跌的最大亮點、據此把拉回機率壓到 43%（SPX 為 58%）。
> 實際上 58.91 是 **Wilder 法的 NDX**，70.77 是 **SMA 法的 SPX**——兩種演算法混用。
> 同口徑重算：SMA 法 NDX **73.92** vs SPX 70.77（NDX **更**超買）；Wilder 法 NDX 58.91 vs SPX 61.50（NDX 略低）。
> 無論用哪一種，「NDX 沒超買而 SPX 超買」都不成立。那 12 點的差距幾乎全是演算法造成的。
> **教訓：跨指數比較指標前，先確認兩邊是同一支腳本、同一種演算法算出來的。**

### Step 1.5 — 重複分析防護（【硬規則】不可跳過）

執行 `python3 {repo}\scripts\check_duplicate.py --symbol ndx`，讀取輸出的 `VERDICT`（同時確認 `symbol: NDX`，避免誤看 SPX 的判定）：

| VERDICT | 意義 | 動作 |
|---|---|---|
| `OK` | 有新收盤 | 正常往下跑 Step 2 |
| `DUPLICATE` | **這份收盤已經分析過** | **立即停止，不得寫入三本帳**，讓用戶三選一 |
| `NO_DATA` | **抓取失敗**，`ndx_today_data.txt` 空白或無法讀取 | **立即停止**，重跑 `fetch_today.py --symbol ndx` 讀錯誤訊息。**絕不可用舊資料或空資料做分析** |

輸出寫入 `ndx_dup_check.txt`（與 SPX 的 `dup_check.txt` 分開）。

相同時三選一（預設建議 a）：**(a) 只看上次結果**（完全不動帳本）／**(b) 重跑並覆蓋**（移除相同 `report_date` 的 entry 後再寫入，只能取代不可累加）／**(c) 取消**。

**絕對禁止**：同一個 `report_date` 在任一本 NDX 帳中出現兩筆 entry。

### Step 1.6 —【硬規則・rule49】新聞檢索，在 Step 3 之前完成

**確認當日有無 rule2／rule4 適用的事件。** 這一步不是「可選補充」，是硬規則。

**先讀共用檢索（2026-11-23 起）**：`ndx_aux.json` 的 `spx_news` 不是 null 時（SPX 已用同一個資料日跑過），當日行情歸因、地緣、政策、能源直接沿用那一份，**不重複搜尋**；NDX 只補做一次「科技權值股」搜尋，固定用「{英文月份} {日} {年} Nasdaq 100 Nvidia Apple Microsoft stocks close」這個模板（日期寫完整，避免搜到舊聞）。`spx_news` 是 null 時，照下面的清單完整搜尋一次。兩種情況都要在 `news_check_rule49` 寫明用了哪一種、搜到的報導日期是不是資料日；沒搜到當日報導就照實寫，並以 Python 收盤數字核對沿用的歸因。

搜尋內容至少涵蓋：
- **當日行情歸因**：「why did stocks move {日期}」或「Nasdaq / stock market {日期}」
- **地緣／軍事**：進行中的衝突、新的軍事行動、停火或破局
- **政策／央行**：Fed 發言、關稅、突發政策
- **科技個股事件**：權值股財報、財測、監管動作（**NDX 權重極集中，單一檔的事件可以主導整個指數**）
- **能源／商品**：原油急漲急跌（常是利率與股市的上游驅動）

查到事件後**必須做兩件事**：
1. **回頭檢查 rule2／rule4 是否成立**，成立就在 Step 4 的六因子照規則調整（rule2 為事件因子**下限 75**）
2. **區分「症狀」與「病因」**——利率飆、能源股漲這類是**中間變數**，要往上游找真正的驅動源

> **為什麼**：只讀價格會把「症狀」（利率飆、能源股漲）當成「病因」，連帶漏掉 rule2 的事件因子下限。案例見 `docs\lessons.md`（2026-09-01，發生在 SPX 系統，機制相同）。
>
> **NDX 的風險更高**：權重集中在少數科技股，**一檔權值股的財報或監管消息就能決定整個指數方向**，
> 只看價格更容易把「某一檔的個股事件」誤讀成「整體風險偏好變化」。
>
> **注意 NEVER 規則**：把「預定發生」的新聞當「已發生」引用是禁止的。
> 協議簽署／會議／軍事行動類消息，**必須查證「實際發生了沒」**，
> 不確定時在報告寫「待查證」，不得當成已成立的事件計入評分。

> **與 Step 4 事件因子的分工**：本步驟找的是「**即時突發衝擊**」（戰事、政策意外、權值股事件、能源急變）。
> **排程事件日曆**（FOMC/CPI/NFP/OpEx 的已知日期）經回測證實幾乎無鑑別力，
> **不要因為「今天有 CPI」就調高拉回機率**——那是基準率，不是訊號。

> ⚠**編號說明**：本條在 NDX 系統編為 **rule49**（承接 rule48 尾端 NaN）。
> SPX 系統的同一條規則編為 **rule52**，兩套的規則編號各自獨立、**不可互相引用**
> （例：NDX rule48 ＝ 尾端 NaN 偵測，SPX rule48 ＝ close-confirm 單的評價視野，完全是兩回事）。

---

### Step 2 — 回測驗證（報告第一區）

逐項比對上次預測 vs 實際結果：✅ 完全命中／🟡 部分命中／❌ 未命中。

**計分防灌水規則：**
- 「正確未觸發」的單子**不計入完全命中**，另列一類
- 方向判定機械化：**NDX 實際漲跌 ≥+0.4% 為漲、≤−0.4% 為跌、其間為平**（不是 SPX 的 ±0.3%）
- **每天必須更新 `{repo}\docs\ndx_track_record.json`**：追加一筆並重算滾動方向勝率
- **Brier score 同步更新**：brier=(拉回機率/100 − outcome)²，outcome：跌=1、漲=0、平=排除不計。基準=0.25
- **報拉回機率的紀律**：~~有把握時敢報 <35% 或 >75%~~ → **Phase 3（2026-10-16）起一律報 50**，只有引用已核准方向規則才可偏離（見 Step 4b）
- **P&L 模擬帳本同步更新**：用今日 NDX OHLC 機械判定上次策略表的成交/出場，追加至 `{repo}\docs\ndx_pnl_ledger.json`，重算累積 weighted_bp；同時把本次新策略表以 trades_pending 寫入供明日判定（Phase 3 預設休眠後 trades_pending 通常為空，影子單另寫 shadow_ledger）
- **【Phase 3・2026-10-16 起】振幅帳 `amp_track`（ndx_track_record.json）每日必更新**：對前一份報告的振幅預報，用今日 OHLC 判定並追加 {report_date, A_pct, band_lo, band_hi, r0_ref_pct, actual_range_pct＝(今日高−今日低)/前收×100, log_err＝|ln(actual/A)|, r0_log_err＝|ln(actual/r0)|, in_band}；summary 重算平均 log_err、r0_log_err（舊算法基準）與 50% 區間覆蓋率（目標 45–55%）。累積 60 筆後 log_err 不比 r0 小、或覆蓋率長期 <40%／>60%，要回報用戶。**候選 A2 影子帳（2026-11-23 登記）**：A2＝√(A×r0)、區間同比例縮放，由腳本自動記在每筆的 `a2_*` 與 `summary.a2_shadow`，報告「試跑中」一段由腳本產生；**A2 只是影子記帳，不得取代 A、不得寫進 headline 或摘要行**；前瞻樣本（report_date ≥ 2026-11-23）滿 60 筆才比較，之前不下結論。方向帳照舊計分（方向恆 50 → 方向分數等於永遠中性、Brier 恆 0.25，屬預期）
- **【Phase 3・2026-10-16 起】影子帳 `shadow_ledger`（ndx_pnl_ledger.json）每日必更新**（規則見 Step 5c）：判定前一份報告的兩張影子單，**只寫 shadow_ledger，不進 P&L 主帳**；主帳在無實單日記 0bp

偏差分析：未命中的原因。若發現系統性錯誤 → 寫入 system_rules。
候補（cand-xxx）上限 15 條（2026-10-02 核准）：達上限時新增前須先結案一條；已實施的工程項目不佔候補。

### Step 3 — 為什麼漲跌＋是不是事件日（2026-12-24 報告起取代七維分析）

> 停寫：七維分析、葛蘭威爾、纏論、波浪與情景、支撐壓力與費波價位、掛單表、watch_points。
> 依據：2010 年至今的 NDX 日線，最近支撐守住 51.9%、隨機畫線 53.3%；最近壓力 44.0%、隨機 44.7%。過去 76 份報告自己畫的價位也和隨機沒有差別。200 日線的部位水位規則是另外驗證的，不受影響。

這一步只寫下面幾項，放進敘事 JSON 的 `last_analysis`：

1. **`plain_news`（必寫）**：三句白話，寫法見 Step 6 的「頁首三句白話」。
2. **`event_day`（必寫）**：預報日有沒有 rule4 的重大數據或權值股財報，只寫事件名稱與日期。
3. **`news_check_rule49`（必寫）**：沿用 SPX 檢索或自己搜尋、哪些已查證、哪些待查證。簡短條列。
4. **`rating`**：一到兩句，不寫價位。
5. **`data_quality`**：`facts.stale`、`vol_fallback`、rule36 觸發等資料問題；沒有就不寫。要讓讀者看到的（例如 VXN 改用 Cboe 補值）再給 `html.data_note` 一句。
6. **`system_rules_notes_extra`**：只寫今天有觸發、或和前一份不同的規則。

`technicals`、`breadth`、`sector`、`macro`、`regime_check`、`spx_cross_check`、`volatility_scale`、`changes`（今天的變化）由腳本直接搬數字，不要手寫。這次沒給的敘事欄位會從帳本拿掉，不會留下前一天的舊文字。

### Step 3.5 — 波動尺度（NDX 專屬；由腳本記錄）

- 所有停損、距離都以 **NDX 自己的 A** 為單位（`amplitude.amp_forecast_pct`／`amp_forecast_pts`），不得套 SPX 的數值。
- ATR14、近 5 日均振幅、A_NDX ÷ A_SPX（長期約 1.25–1.37 倍）由腳本寫進 `volatility_scale` 與 `spx_cross_check`；報告只顯示「是 SPX 的幾倍」一行。

> **這一步的意義**：同樣「一天」，NDX 的振幅本來就大得多。用 SPX 的距離感設 NDX 的停損 = 系統性過窄 = 被日常波動洗掉，這正是建立本系統的初衷。

### Step 4 — 主輸出：隔日振幅預報＋方向（Phase 3，2026-10-16 起取代「拉回機率評分」）

> **依據**：Phase 1–3 稽核（`D:\LICHUNG_Agent\100_Todo\projects\dr_sister_quant_digest\`）——NDX 方向層三本帳都在噪音內（方向分數 64.5% vs 永遠中性 69.4%；Brier 0.2449；打亂測試 p=0.33），系統真正預測得了的是**振幅**（VXN/√252 同年內 Spearman 0.523，23/23 年為正）。Johnny 2026-10-15 核准 prc-010。

**4a 隔日振幅預報（可預測、每天計分）**——直接讀 `ndx_today_data.txt` 的 `amplitude`，**不得自行估算或手動調整**：
```
隔日振幅預報：A = X.XX%（約 ±XXX 點）｜50% 區間 X.XX–X.XX%｜c = X.XX（近 63 日實際÷隱含 X.XX）
```
- A＝c × VXN/√252；c 與 50% 區間取近 252 個已知交易日（V2b 驗證通過）
- 近 63 日實際÷隱含明顯低於 c 時（例如低於 0.75），註明「平靜期，振幅預報可能偏高」——**不得手動下修 A**
- 權值股財報或 rule4 事件日寫「事件日，實際振幅可能超出區間」，同樣不改 A；同一個判斷寫入 `ndx_last_analysis.json` 的 `event_day`（見 Step 6 的頁面頂端摘要行）
- 振幅是**中性資訊**：大振幅不代表會跌
- rule35 仍適用：不得因「NDX 高 beta」再額外加減，波動已在 A 裡

**4b 方向（預設中性 50）**
- `pullback_prob` 欄位延續（App 與 Brier 帳相容），**一律報 50、bias 一律「中性」**，報告寫「方向無 edge」
- 只有引用**已核准的方向規則**才可偏離 50。核准門檻：長歷史（2000 年起）walk-forward 樣本外；列出試驗次數並通過 BH（q=5%）；扣成本後以 A 為單位期望值 >0 且 95% 區間不含 0；換定義不翻轉。**目前沒有任何方向規則達標**
- 七維分析、葛蘭威爾、纏論、波浪與情景自 2026-12-24 報告起停寫（見 Step 3）；rule16 推導式停用
- **rule54（多頭過熱不計偏空）**：方向恆 50 後沒有作用對象；它的證據（多頭中過熱日 5D 拉回率 51.2% vs 基準 56.5%）改列為**環境水位**描述（多頭過熱＝低波動環境），方向效力待依新門檻重驗
- 禁止用 46／54／56 這類數字表達「有點偏」：數字維持 50

**4c 過渡期（2026-10-16 起 4 週）**：報告 KPI 並列「隔日振幅預報」與「拉回機率 50（方向無 edge）」；4 週後由 Johnny 決定是否拿掉拉回機率欄。

### Step 4.5 — Regime 環境水位（只記錄，2026-12-24 報告起不寫進報告）

讀 `ndx_today_data.txt` 的 `regime`（5D）與 `regime.horizon_1d`（1D）。依據 `backtest_ndx.py`（2015-10 起；2026-10-16 已修正 1D 評分錯配並季度重跑）。

> **定位（Phase 2 B6 長歷史驗證）**：regime 是**環境水位**，不是明日計時器。2003 年起 walk-forward 全期有效（5D AUC 0.592、1D 0.643），但**同一年內**日與日之間幾乎沒有鑑別力（逐年 5D AUC 中位 0.49、1D 0.57）。1D 的技巧約是 5D 的兩倍，**以 1D 為主**。

數字由腳本寫進 `ndx_last_analysis.json` 的 `regime_check`，報告不再列出。
（拉回定義：盤中低點跌破訊號日收盤 −1.00%；1D＝隔日、5D＝未來 5 日）

- `horizon_1d` 為 null 時要在回報裡註明
- 看**超額（vs_base）**，不看絕對值；VXN 18/28、MA200、±3% 位在參數平原上（14 種定義 AUC 標準差 0.005），**不得調整**
- 常數維持 2015 年起的窗口（V3 驗證：改用 2001 年起長歷史常數未通過）；低波動檔（VXN<18）近年罕見，實務上以中波動檔為基準線
- 合併規則（同向→信心提高、分歧→減半）：方向預設中性後暫無適用對象；regime **不產生倉位指令**
- 每季重跑 `{repo}\scripts\backtest_ndx.py`（`--dry-run` 可先試跑、不寫 docs）

### Step 4.6 — 與 SPX 系統的交叉對照（由腳本記錄）

SPX 同一資料日要先跑完（腳本會檢查）。兩邊的 A、regime 1D 超額、VXN／VIX 與 A 比由腳本寫進 `spx_cross_check`，報告只顯示「NDX 的預估振幅是 SPX 的幾倍」。

A 比 >1.45 或 <1.15（科技側特別動盪或特別安靜），或兩邊波動檔不同時，成因若已在新聞檢索查到，寫進 `plain_news` 的其中一句；查不到就不寫，不猜。兩套方向都恆為 50，不比方向。

### Step 5 — 掛單幾何與影子帳（Phase 3，2026-10-16 起；2026-12-24 報告起只記帳，不寫進報告）

**5a 預設休眠（prc-013）**：沒有已核准的方向規則 → **不掛實單**。報告不寫策略表、支撐壓力或「若要掛單」表；`predictions.strategy_status` 由腳本寫入。
> **證據**：2014–2026 不帶方向的限價單：空單在所有距離與停損組合下都是負期望；只有貼近收盤的多單有小幅正值（最好一格 t=2.4），但 30 格同時檢驗未通過多重檢驗，且很可能只是 NDX 長期上漲的漂移（同期漲約 8.4 倍）。**不能據此放行多單**。
> rule53 的「全日不掛」由例外變成預設；rule27（距離 0.6×預期振幅）與 rule52（停損 ≥max(0.5ATR, 結構位外)）的幾何部分由 5b 取代。

**5b 掛單幾何一律用 A 表示（prc-012）**：進場距離 k×A（自今日收盤）、停損 s×A（自成交價）、目標 t×A。事前成交率（2014–2026，A＝IVc）：

| k | 多單成交率 | 其中開盤跳空成交 | 空單成交率 | 其中開盤跳空成交 |
|---|---|---|---|---|
| 0.2 | 65% | 43% | 73% | 53% |
| 0.4 | 51% | 34% | 58% | 41% |
| 0.6 | 39% | 28% | 44% | 29% |
| 0.8 | 30% | 24% | 32% | 20% |

- NDX 有**四到五成的成交發生在開盤跳空**（V6 已用 QQQ 交叉核對，是真實現象），成交價常常不是掛單價——這和 prc-002／prc-004 處理的問題同源
- 未來任何放行實單的方向規則，**必須在核准案內一併指定 k、s、t（以 A 為單位）**
- **rule34 仍適用**：A 用 NDX 自己的，不可套 SPX 的數值

**【硬規則・prc-003（Phase 3 起單位改為 A）】`sell_stop_close_confirm` 一律使用浮動目標**——收盤確認單成交價恆為收盤價、不可控，目標與停損相對成交價計算：
```
T1   = 成交價 − 0.8 × A
T2   = 成交價 − 1.6 × A
停損 = 成交價 + 0.8 × A      （空單；多單方向相反）
```
- A 取**訊號日**的 `amplitude.amp_forecast_pct`，乘成交價換算成點數（2026-10-16 前為 ATR14，乘數不變）
- 風報比恆為 T1 1.0／T2 2.0；`limit_sell`／`limit_buy`／`buy_stop` 不適用（成交價可控）
- 本條目前只在收盤確認單放行後生效（預設休眠中）

**5c 影子帳（每日必做，不計入 P&L 主帳）**：每份報告固定記兩張影子單，寫入 `ndx_pnl_ledger.json` 的 `shadow_ledger.pending`：
- 影子多單：limit_buy＝今日收盤 −0.2A；停損＝成交價 −0.5A；隔日收盤平倉
- 影子空單：limit_sell＝今日收盤 +0.2A；停損＝成交價 +0.5A；隔日收盤平倉
- 判定（Step 2）：成交價＝min(掛單價, 開盤價)（多）／max(掛單價, 開盤價)（空）；同日觸及停損以停損計（停損優先）；未觸及則收盤平倉；**損益以 A 為單位記錄**；同日判序依 rule51（30 分 K）
- 歷史參考（2014–2026）：多單成交 65%、每筆 +0.039 A（t 3.0）；空單成交 73%、每筆 +0.016 A。**多單的正值要對照漂移**：判定時並列「同期每天收盤買、隔日收盤賣」的平均報酬（以 A 為單位）
- **影子帳是基準**：未來任何方向規則都要證明「規則篩過的影子單」顯著好於「全部影子單」。累積 6 個月後依預先寫好的條件判定（t>2、扣成本後仍為正、超過漂移）

**【硬規則・倉位不可跨系統對照】**同樣的「倉位 %」在 NDX 上承擔的實際風險比 SPX 高約 1.3 倍；Phase 3 起以 A 為單位表達距離後，兩套可以直接比「幾個 A」，但倉位仍不可直接比。

保留的執行規則（實單放行後才有作用）：rule12（收盤確認）、rule51（30 分 K 判序）、prc-002／prc-004（跳空處理）。掛單型態標註仍用 `limit_buy`／`buy_stop`／`limit_sell`／`sell_stop_close_confirm`。

**【硬規則・政策變更的回溯原則】**（2026-08-25 由 prc-003 確立）

政策變更是否回溯套用至既有部位，依**該部位是否已評估**判定：

| 狀態 | 處理 |
|---|---|
| **尚未評估**（次日 OHLC 未出） | **可回溯套用**——不涉及事後諸葛，因為結果還不知道 |
| **已結算** | **只能前瞻套用**——回溯等於已知結果後才改規則，會污染帳本可信度 |

prc-001／prc-002 修的是記帳錯誤（數學上必為 0 的損益、把不可執行的單計入績效），回溯無爭議；prc-003 改的是**目標與停損，會改變結果**，故必須套用此原則。8/24 開倉的破位空因尚未評估而完整回溯。

### Step 5.5 — 部位水位（報告最後一區）（rule59／prc-014，2026-10-20 報告起）

**這一區屬於部位層，不是分析。** 本系統只有這一個每天固定輸出的部位層內容；它不是方向預測，也不得影響 Step 4 的振幅與方向、Step 4.5 的 regime、Step 5 的影子帳。

**判定**（不得手動推翻）：
```
讀 ndx_today_data.txt 的 close 與 ma200（rule33：不得臨場改算）
close > ma200 → 水位「正常」（基準部位 100%）
否則          → 水位「半倉」（基準部位 50%）
```
- 訊號用 t 日收盤；**t+1 日美股收盤執行**（09:41 報告 → 當晚收盤）。這和驗證設定一致，不得盤中提前。
- 不加緩衝帶、不分批、不因新聞或振幅大小改判。任何修改都需要新的核准案，而且要先預先登記、再驗證。
- `close` 或 `ma200` 缺漏、或 `trade_date` 不是預期交易日時：**沿用前一日水位**，並標註「水位資料缺」，不得自行估算。
- 水位切換或處於半倉時（2026-11-10 方案 G 起）：`scripts\phase3_fields.py` **不再停下**（改呼叫 `mech_lib.position_state`，判定式與 `position_level` 完全相同），改由 Step 5.6 的第一句寫出動作；切換日在 `--apply` 時自動補寫 `position_gate.events`（同日不重複）。daily_run 流水線同樣不停下（2026-11-10 接上；`ndx_last_mech.py` 改呼叫 `mech_lib.position_state`），由 `daily_run.py` 寫第一句並補記 `position_gate.events`。

**報告格式**（固定放在報告最後；只寫指數數字，**禁止**寫基準部位金額、持股、槓桿、融資或帳戶規模）：
```
## 部位水位（部位層，不是分析）
- 訊號：NDX 收盤 {close} vs MA200 {ma200}（{(close/ma200−1)×100:+.1f}%）→ 在 MA200 之上／之下
- 水位：**正常**（基準部位 100%）｜**半倉**（基準部位 50%）
- 狀態：自 {since} 起維持；今日未切換｜⚠️ 今日切換：正常 → 半倉（今晚美股收盤執行）
- 距切換線：收盤需再跌 X.X% 才轉為半倉｜收盤需漲 X.X% 站回 MA200 才恢復正常
- 依據：prc-014（預先登記、樣本外 4/4 通過）。本段不改變上方的振幅與方向輸出。
```
「距切換線」以今日的 ma200 計算：正常時為 1 − ma200/close，半倉時為 ma200/close − 1（MA200 隔日會移動，只是近似值）。

**記帳**：
- `ndx_last_analysis.json` 的 `position_level`：`{state: "正常"|"半倉", close, ma200, pct, since, switched_today: bool, data_missing: bool}`
- 切換日（`switched_today` 為 true）才在 `ndx_track_record.json` 的 `position_gate.events` 加一筆 `{date, from, to, close, ma200}`；`date` 為訊號日（t）

**檢查**：
- 每月用收盤價重算一次切換日，與 `position_gate.events` 比對，不一致必須回報 Johnny。
- 任意 12 個月內切換超過 19 次（歷史最大值），或連續 3 個交易日「水位資料缺」，都要回報。
- 不做短期績效判定（平均每年約 3 個來回，幾個月的資料無法判斷好壞）。

> **證據**：NDX 2001–2026：持有 MDD −70.5% → 減半倉 −46.7%，ΔCAGR +0.3pp。預先登記的樣本外驗證（SPX 1928–89、台股、日經、DAX）4/4 通過，BH 全過，19 個年代中 18 個回撤變淺。代價：平均每年切換 6.7 次，六成的狀態只維持 5 天以內；短急殺（例如 2024-07）不會觸發。
> 「基準部位」是什麼、水位套用到哪些實際部位，**只由使用者自己決定，不寫入 repo**。

### Step 5.6 — 現有持股動作（報告第一句）（方案 G，2026-11-10 起）

**報告第一句、`rating` 的第一句、排程最後三行回報的第一句，一律先寫這句動作。**只改報告格式，不改任何交易規則（prc-014 判定式、direction 恆 50、rule57 不下實單都不動）。

- **只允許三種動作**：加碼到 X%／減碼到 X%／維持 X%。
- **分母**＝「科技／NDX／QQQ／半導體相關持股」這一籃＝100%，**不是帳戶總曝險**。
- **水位來源一律是 NDX 閘門**（prc-014 是 NDX 規則）。SPX 報告也引用 NDX 閘門，因為兩者常分歧（11/05 NDX 在 MA200 下 −4.81%，SPX 仍在上方 +0.42%）。SPX 自己的水位仍寫在 Step 5.5 的最後一區。
- **「新增多單」單獨一行**，與第一句分開（固定：不新增，rule57）。
- **出清不是可執行動作**：半倉狀態的句子固定附「出清不在現行規則內，另案討論」，不得寫出清建議或出清條件。
- **禁用語**：第一句不得用「觀望」「防守」「不交易」代替動作。

| NDX 閘門狀態 | 第一句動作 |
|---|---|
| 正常、未切換 | 維持 100% |
| 半倉→正常（當日切換） | 加碼到 100% |
| 正常→半倉（當日切換） | 減碼到 50% |
| 半倉、未切換 | 維持 50% |

**產生方式**（不得手寫數字）：
- **走 `daily_run.py` 流水線時（2026-11-10 起）已自動產生**：`holding_action` 寫進 last_analysis，`rating` 開頭自動換成這句（敘事的 rating 接在下一行；重跑不會疊加），HTML 頁首依序放動作句 → 新增多單 → 半導體參考 → 摘要行；切換日補記 `position_gate.events`。SPX 可加 `--ndx-today 檔 …` 指定 NDX 閘門備援檔。不需再跑下面的指令。
- 模型手寫報告時才用：
```
python3 scripts\phase3_fields.py --symbol spx --docs docs --today scripts\today_data.txt [--ndx-today 檔 …] [--event-day yes|no --event-note 說明]
python3 scripts\phase3_fields.py --symbol ndx --docs docs --today scripts\ndx_today_data.txt [--event-day yes|no --event-note 說明]
```
- 不加 `--apply` 只算，讀 `scripts\phase3_fields_report.txt` 的 `holding_action.text`、`new_long`、`semis_ref`；確認後加 `--apply --html 報告.html`，頁面最上方依序放：動作句 → 新增多單 → 半導體參考 → 摘要行。
- 水位切換或半倉**不再停下**；切換日由腳本在 `--apply` 時補寫 `position_gate.events`。
- SPX 報告的 NDX 閘門來源順序：`docs\ndx_last_analysis.json`（`position_level.basis_date` 等於今日資料日）→ `--ndx-today` 檔（預設 `scripts\ndx_today_data.txt`、`data\ndx_today_data.txt`，須 `symbol`＝NDX 且同一 `trade_date`）→ 都沒有就沿用前一日水位，句尾自動註明「NDX 閘門資料日為 …，沿用前一日水位」。
- 「半導體參考」一行來自 today_data 的 `semis_daily`（依序 ^SOX → SOXX → SMH），**僅供參考、不改水位**；資料缺時照寫「資料缺」，不得以 0 代入。

### Step 6 — 產出 HTML 報告 + 推 GitHub

一份 HTML（2026-12-24 報告起為瘦身版，和 SPX 同一套版面），由 `daily_run.py` 產生，不要手寫：
```
頁首卡片：現有持股的動作、200 日線位置、三句白話（plain_news）、和前一份比（changes）、隔天會動多大、兩套規則誰領先
下面收合：成績單、試跑中的新算法（A2）、市場狀態與兩套規則、市場筆記速記、部位水位
```
敘事 JSON 的 `html` 區塊全部選填：`notes_watch`（明日觀察）、`notes_catalyst`（今日催化劑）沒給時，腳本用 `event_day` 與 `plain_news` 補上；`data_note` 有資料問題才給。

```
產出：{repo}\docs\ndx-analysis-YYYYMMDD.html
同時覆蓋：{repo}\docs\ndx\index.html   ← NDX 固定入口（書籤用）
更新：{repo}\docs\ndx_last_analysis.json（含本次全部預測，供明天回測）
git add + commit + push（PowerShell 用分號串接，不能用 &&）
```

**頁首三句白話（2026-12-23 起，Johnny 核准）**：敘事 JSON 的 `last_analysis` 加 `plain_news`＝`{"date": "資料日 YYYY-MM-DD", "items": ["…", "…", "…"]}`，最多 3 句、每句 40 字以內，用白話說明那一天為什麼漲或跌。只用本次新聞檢索查到的內容；只有報導、沒查證的寫「報導說」；還沒發生的事要寫明「還沒…」；查不到原因就寫「原因還沒查到」，不猜。不用術語、不寫規則編號、不寫買賣建議、不寫個人部位。`date` 不是這次的資料日，頁面不會顯示。頁首其他白話文字由 `scripts\plain_card.py` 自動產生，不要手寫。

**今天的變化（2026-11-23 起；2026-12-24 報告起改成白話）**：`daily_run.py` 自動比對前一份報告，寫進 `ndx_last_analysis.json` 的 `changes` 並顯示在頁首卡片：上次預報準不準、離 200 日線多遠、收盤穿越 200／50／20 日線、預估振幅與 VXN 的升降、市場狀態改變、60 日新高低。兩套共用 `mech_lib.changes`，不要手寫。

**頁面頂端摘要行（2026-11-04 Phase 3 修正起，每份 JSON 與 HTML 都要有）**：一行寫「資料日、方向、A、MA200、預報日是否事件日」。
- JSON：`ndx_last_analysis.json` 的 `summary_line`（另有 `position_level`、`amp_hit_rate`、`event_day`）。HTML：放在頁面最上方（`<div class="wrap">` 之後），同一區塊第二行是振幅命中率（NDX 自己的 `amp_track`，A 的 50% 區間，n 未達 60 筆標「無統計意義」）。
- `event_day`＝`{is_event_day: true|false, note}`，判斷與 Step 4a 的「事件日」是**同一個**（rule4 已知事件：重大數據／財報，或已查證的重大排程事件），不另設標準。沒有查證就不填，摘要行會顯示「未標註」，不要猜。
- 不要手寫摘要行。寫完 `ndx_last_analysis.json` 與 HTML 後執行（可重複執行；`ndx_today_data.txt` 的 trade_date 必須等於資料基準日；方向不會被改動）：
  `python3 {repo}\scripts\phase3_fields.py --symbol ndx --docs docs --today scripts\ndx_today_data.txt --event-day yes|no --event-note "說明" --apply --html docs\ndx-analysis-YYYYMMDD.html docs\ndx\index.html`
  走 `daily_run.py` 流水線時已內建同一套，不需再執行這一步。


> **【硬規則・首頁分家】禁止覆蓋 `docs\index.html`**
> `docs\index.html` 是**靜態導覽頁**（連向 `spx/` 與 `ndx/` 兩個入口），2026-08-18 起不再由任一套系統每日覆蓋。
> NDX 只寫 `docs\ndx\index.html`，SPX 只寫 `docs\spx\index.html`。
> 覆蓋根目錄的 index.html 會把另一套的入口一起弄丟，且用戶書籤會指向錯誤的指數。
>
> 三個網址：
> - 導覽頁　`https://johnnyhsu5509.github.io/spx-analysis/`
> - **SPX**　`https://johnnyhsu5509.github.io/spx-analysis/spx/`
> - **NDX**　`https://johnnyhsu5509.github.io/spx-analysis/ndx/`

設計風格：深色金融終端（黑底 #0a0a0a、青/綠/紅霓虹），與 SPX 報告一致但**標題明確標示 NDX**，避免兩份報告混淆。

> **【硬規則・分支】三本帳一律推 `main`，禁止留在 `claude/` 分支**
> `ndx_last_analysis.json`／`ndx_track_record.json`／`ndx_pnl_ledger.json` 是逐日累加的狀態。
> ```bash
> git add docs/ && git commit -m "ndx: ..." && git pull --rebase origin main && git push origin HEAD:main
> ```
> 若推送被拒，**必須回報用戶並停止**。

> **【硬規則・隱私】公開 repo 不得寫入個人部位資訊**
> `spx-analysis` 是 **PUBLIC repo**。HTML 報告與所有 `ndx_*.json` **一律只寫指數層級的分析與價位**。
> **禁止寫入**：持股名稱、槓桿倍數、帳戶金額、加減碼張數、融資狀態、「核心倉」等個人部位描述。
> **個人化部位建議只在對話中輸出，不落檔。**

> **【硬規則・分析潔淨】rule32：個人財務狀況不得進入分析層**
> **禁止**把用戶的現金流、負債、帳戶規模、容錯能力、心理承受度，當成拉回機率、策略進出場價、停損、目標、或「風報比好不好」的理由。
>
> **正確做法**：
> 1. **分析層**：只用價格、量、指標、廣度、類股、宏觀、regime 統計
> 2. **部位層**：用戶主動問「我該怎麼做」才另開一段、**明確標註「這段是部位建議，不是分析」**。唯一例外是 Step 5.5 的「部位水位」（rule59）：每天固定輸出，但只含指數訊號，不含任何個人財務資訊
>
> 兩層若指向相反方向，**照實並列呈現**，不得為了一致而修改分析層。
>
> 注意：本系統存在的理由本身就是「用戶部位貼近 NDX」，但這只影響**選哪個指數分析**，不影響**分析怎麼做**。

`ndx_last_analysis.json` 必含欄位：trade_date / close / change_pct / vxn / pullback_prob（Phase 3 起恆為 50）/ rating / **amplitude**（Phase 3：A_pct、band_lo、band_hi、r0_ref_pct、c、vol_pct_1y，供振幅帳判定）/ **direction**（{prob: 50, bias: "中性", rule: null}）/ predictions（short_bias、strategies、strategy_status、geometry_A、shadow_orders，都由腳本寫；支撐壓力、費波、纏論、波浪、watch_points 自 2026-12-24 報告起不寫）/ plain_news / changes / technicals / regime_check / **system_rules** / backtest_prev / spx_cross_check / dashboard_url / **position_level**（rule59：state、close、ma200、pct、since、switched_today、data_missing） / **event_day**（{is_event_day, note}）/ **amp_hit_rate**（A 的 50% 區間命中率）/ **summary_line**（頁面頂端摘要行，見 Step 6）

---

## 三層決策矩陣（Phase 3，2026-10-16 起改為「振幅檢查」；兩個確認模式回覆時套用）

核心原則：**本系統目前不產生方向部位指令**（Step 5.5 的部位水位是長期趨勢下的部位規模，不是方向預測；確認模式不得因盤中波動改判水位）。確認模式只回答「今晚波動會不會比預報大」，供用戶管理既有部位的風險；任何留倉／減碼建議屬部位層，依 rule32 另段標示「這段是部位建議，不是分析」。

### 第一層：白天報告 → 今晚的波動環境
| `amplitude.vol_pct_1y` | 環境 | 提示 |
|---|---|---|
| <33% | 平靜 | 振幅預報可能偏高 |
| 33–67% | 一般 | — |
| >67% | 波動偏高 | 跳空與盤中掃停損機率上升；NDX 跳空幅度大於 SPX |

（VXN 一年分位只作描述：V1 驗證未通過，不得當成 regime 維度或倉位依據）

### 第二層：期貨確認 → 開盤會偏離多少
跑 `check_es.py --symbol ndx`：
- 換算 **NQ 隱含開盤距前收 ÷ A**（例如 −1.1%／A 1.21% ＝ −0.9A）
- |距離| ≥ 1.0A →「開盤已用掉一整天的預期振幅，今晚波動偏大」
- 10Y（NDX 對利率較敏感）、DXY、macro_backdrop、ES、SOXX、NQ 與 ES 背離照舊列出（描述性，不產生方向指令）

### 第三層：開盤確認 → 首 30 分鐘用掉多少振幅
- **首 30 分 K 振幅 ÷ A**：≥0.7 → 當日振幅很可能超過預報區間上緣
- `first_30m_vol_ratio`、QQQE／SOXX 同步照舊列出

確認模式的回覆一律以這句結尾：
「→ 本系統無方向部位指令｜今晚預估振幅 X.XX%（約 ±XXX 點），目前已用掉 X.X A」

---

## system_rules：系統規則

**權威來源＝`{repo}\docs\ndx_last_analysis.json` 的 `system_rules` 欄位**，本節只列核心硬規則摘要，不一致時以 JSON 為準。

核心硬規則：
1. **rule33【硬・NDX 首要】指標口徑一致性**——所有指標以 `fetch_today.py --symbol ndx` 輸出為準；RSI 用 SMA/Cutler 法（`rsi` 欄位）；跨指數比較必須兩邊同一支腳本的同一個欄位（SPX 的 rule5／rule14 用 Wilder）。詳見 Step 1.4 的反例
2. **rule34【硬・NDX】波動尺度不可跨系統挪用**——停損寬度、掛單距離、目標距離一律用 NDX 自身 ATR/振幅計算
3. **rule35【硬・NDX】波動大不可重複計價**——不得因「NDX 高 beta」而額外上下調拉回機率，波動已反映在拉回定義與基準率中
4. **rule37【硬・兩套共用】未結算列與 NaN 必擋**——Yahoo 常在最新一列給「未結算」資料：先是只有 Volume 而量能殘缺，接著連 OHLC 都變 NaN。`fetch_today.py` 已加兩道防線（dropna + 寫檔前 NaN 檢查），但**判讀時仍須核對 `trade_date` 是否為預期交易日**——若腳本回報的日期比預期早一天，代表最新一列被丟棄，不是資料正常。復原來源為 `data/` 的 Actions 快照（2026-08-18 實際發生：8/17 列被 Yahoo 撤回，快照仍保有完整 OHLC）
5. **rule38【硬・兩套共用】跨系統污染守衛**——`guard.py` 在寫檔時蓋 `symbol`、讀檔時比對，不符即 **exit 3 中止**；並交叉檢查兩套資料檔不得有相同收盤。**禁止繞過或以 `| tail` 呼叫腳本**（管線會吃掉 exit code，守衛等於失效）
6. **rule39【硬・prc-003】收盤確認單一律浮動目標**——`sell_stop_close_confirm` 的 T1／T2／停損以成交價 ∓0.8／1.6／+0.8 ATR 計算，風報比恆為 1.0／2.0。固定價位僅供參考。詳見 Step 5。
7. **rule40【硬】政策變更的回溯原則**——尚未評估的部位可回溯套用；已結算的只能前瞻套用。判準是「改規則時知不知道結果」，不是「規則好不好」。
8. **rule36【硬・NDX】指數成交量可信度必查**——最新交易日的 `^NDX`／`^GSPC` 成交量常是**未結算殘值**。判定量能前必先與 20 日均量比對：**低於 30% 即視為資料失真**，改用 `QQQ`／`SPY` 代理，並把量能因子降級為中性。**禁止把資料缺陷讀成崩量訊號**，也不得以此滿足「突破需帶量」的必要條件（2026-08-18 實例：^NDX 報 11.5 億＝20 日均量的 13.6%，^GSPC 48.6%，但 QQQ 為 66.5%＝偏輕而非崩量）
9. rule16【硬】禁止折中——**Phase 3 起推導式停用，headline 恆 50**（見 Step 4b）
10. rule27【硬】進場距離超過預期振幅×0.6 一律不掛——**Phase 3 起幾何由 Step 5b（以 A 為單位）取代**
11. rule12 破底空必須「收盤確認」，不看盤中插針
12. rule15 類股與指數嚴重背離時，以類股訊號（SOXX）為準——**對 NDX 權重更高**，半導體是 NDX 的引擎
13. rule32【硬】個人財務狀況不得進入分析層
14. rule8【硬】回踩做多錨定支撐位本身、站穩即進、禁掛深；不掛限價單在支撐等接
15. 突破做多必要條件（缺一不可）：突破均線 + **帶量**（rule43：QQQ 相對量 ≥ 75 百分位門檻，數值以 JSON 為準）+ MACD柱收窄
16. **rule51【硬・prc-006，2026-09-23 核准】限價單同日成交＋觸價以 30 分 K 判序**——limit_buy／limit_sell／buy_stop 成交當日，若目標或停損亦在日線範圍內，只計成交那根 K 棒之後的價格行為；同根無法判序時保守視為未觸及目標。30 分 K 取不到時退回日線並標註。8/28、9/18 已結算不重判（rule40）
17. **rule59【硬・部位層・prc-014，2026-10-19 核准】部位水位**——報告最後固定加一段「部位水位（部位層，不是分析）」：NDX 收盤 > MA200 時為「正常」，否則為「半倉」；t+1 收盤執行；不加緩衝、不得推翻；不影響分析層；公開 repo 不寫個人部位。詳見 Step 5.5

> **Phase 3 規則狀態（2026-10-16 起；`ndx_last_analysis.json` 的 system_rules 已同步，核准案見 `ndx_pnl_ledger.json` 的 prc-010～013）**：
> rule16 推導式停用（headline 恆 50）｜rule27、rule52 的幾何部分由 Step 5b 取代｜rule53 反轉為「符合已核准方向規則才掛」｜rule54 證據移到環境水位、方向效力待重驗｜rule39／prc-003 浮動目標單位改為 A｜rule12、rule51 保留（實單放行後生效）

每次回測若發現新的系統性錯誤 → 新增規則寫入 `ndx_last_analysis.json` 的 system_rules，並同步更新本節。被證偽的規則標記 RETIRED 歸檔。

---

## 快速確認模式（不產 HTML、不推 GitHub、純文字回覆）

### 模式一：NQ 期貨確認（觸發詞：「NDX期貨確認」「NQ確認」「NQ怎樣」）

1. 執行 `python3 {repo}\scripts\check_es.py --symbol ndx` → Read `ndx_es_check.txt`
2. 判斷標準：
   - NQ ≥ +0.3% → 偏多開盤；≤ −0.3% → 偏空；之間 → 中性
   - 同時看 10Y（±5bps）、DXY、**ES 強弱（大盤對照）**、SOXX、macro_backdrop
   - **先看 `session` 時段標示**：ASIA_THIN＝亞洲薄盤，反轉率高、**不可據此執行**，21:00 後必須複查；**WEEKEND_CLOSED**（CME 週五 17:00 至週日 18:00 ET 休市）＝整份 ndx_es_check 都是前一交易日結算值、非即時，不得當盤前讀數，此時 `semi_vs_ndx` 是週五收盤的同日比較
   - **SOXX 半導體（rule15）**：對 NDX 是引擎指標；美盤時段看 `semi_vs_ndx` 背離值，≤−1.0pp＝輪動殺半導體警報
   - `implied_ndx_open` 為隱含現貨開盤近似值，對照 200 日線與「昨收 ± A」
3. 輸出手機一眼看完的短結論，格式照下例：
   ```
   NQ期貨：-1.10%（偏空）｜ES：-0.81%（大盤同步偏空）
   10Y：4.51%（+5.8bps 壓股）｜DXY：持平｜VXN：21.51（中波動檔）
   盤前合成：RISK_OFF 偏空（-2）
   隱含NDX開盤：29,829（距前收 -1.1%＝-0.9A）
   → 本系統無方向部位指令｜今晚預估振幅 1.21%（約 ±362 點），目前已用掉 0.9A
   ```
4. 用戶問「要不要調整部位」時，依 rule32 另段標示「這段是部位建議，不是分析」再回答

### 模式二：開盤確認（觸發詞：「NDX開盤確認」「NDX開盤怎樣」）

⚠️ 需在台灣時間 22:00 後執行。

1. 執行 `python3 {repo}\scripts\check_open30.py --symbol ndx` → Read `ndx_open30_check.txt`
2. 判斷第一根 30分K：方向、`first_30m_vol_ratio`、**類股同步**（看 `sector_sync` 的 SOXX + QQQE 與 `sync_read`）
   - **QQQE 背離**（NDX 漲但等權跌）＝ 只有少數權值撐盤，對重倉單一科技股者是**無效綠燈**
3. 輸出短結論：首 30 分 K 區間（% 與幾個 A）、量能一行、類股同步一行，以三層決策矩陣的固定句結尾
4. Phase 3 起不再有「按策略進場」的五條紅線（本系統預設不掛實單）；用戶有既有部位要決定時，依 rule32 另段寫部位建議

### 模式三：睡前檢查（觸發詞：「NDX睡前檢查」「NDX睡前確認」）

⚠️ 台灣時間 22:30–23:00 執行，是最終過夜閘門。

1. 執行 `check_open30.py --symbol ndx` 與 `check_es.py --symbol ndx`
2. 對照 `ndx_last_analysis.json` 的 200 日線（`position_level.ma200`）與振幅 A，輸出**過夜決策**（在 200 日線哪一邊、離多遠，類股同步，明確指令收尾）——這是**部位建議**（rule32 另段標示）；停損距離建議以 A 表示，並說明今晚已用掉多少 A
3. 原則：跳空風險靠**部位大小**控管而非停損價。**NDX 跳空幅度大於 SPX**，過夜部位要更保守

---

## 輸出規範

- 語言：繁體中文
- 精度：價格四捨五入至整數，百分比保留一位小數
- 免責聲明：每次輸出末尾附「本分析僅供學習參考，不構成投資建議」
- 連貫性：每次完成後 `ndx_last_analysis.json` 必須完整更新

## 技術注意事項

- **每個腳本都必須加 `--symbol ndx`**——漏掉會寫到 SPX 的檔案並污染 SPX 帳本。執行後核對輸出檔名與 `symbol` 欄位
- **一天只能一邊跑（本機 or 雲端），且開始前必先 `git pull`**
- **一律用 `python3`**，禁止用 `python`（本機 `python` 指向無 yfinance 的 venv）
- **禁止把腳本呼叫接 `| tail` / `| head`**——管線會吃掉非零 exit code，抓取失敗時會誤讀舊 txt。改用 `python3 x.py; echo "exit=$?"`，並每次核對 `trade_date`
- **禁止 print 中文**到 subprocess stdout（Windows cp950 亂碼）→ 寫 .txt 後用 Read 讀
- **終端出現亂碼 ≠ 資料損毀**——cp950 只影響 stdout 顯示，JSON 檔本身是 UTF-8 正確的。判定資料有問題前，先用 Read 工具直接讀檔確認
- `check_es.py` / `check_open30.py` 必須看 `data_status`：`OK`可信／`PARTIAL`合成分不可信須標註／`ALL_FAILED`**禁止把「缺資料」讀成「市場中性」**
- 已知限制：`check_open30.py` 的量能抓指數成交量，yfinance 偶爾不準或為 0 → **開盤確認以方向與首 30 分用掉多少 A 為主，量能當參考**
- yfinance 回傳 DataFrame 可能是 MultiIndex columns → 需 squeeze() 或攤平
- PowerShell 不支援 `&&` → 用分號 `;`

---

## 市場筆記標準輸出格式

以下區塊由 `daily_run.py` 自動產生，不要手寫。第一行的「📋 市場筆記速記」幾個字不可更動（Finance Tracker 用它找到這一段）：

```
📋 市場筆記速記（NDX）

日期：YYYY-MM-DD
收盤：XX,XXX（+X.XX%）
VXN：XX.XX
拉回機率：50%（方向無 edge）
隔日振幅：X.XX%（約 XXX 點，50% 區間 X.XX–X.XX%）
200 日線：XX,XXX（收盤在上面／下面 X.X%）

今日催化劑：（一行簡述）
明日觀察：（一行簡述）

📌 回測參照（下次勿刪）：
拉回機率 50%｜隔日振幅 X.XX%（XXX 點）｜200 日線 XX,XXX
```

---

## 快速 Prompt 模板

**每日例行：**
> 分析今日NDX

**兩套一起看：**
> 分析今日SPX 和 NDX

---

## 注意事項

1. 美股休市 → 說明休市並以最近交易日分析
2. 圖表顏色編碼：多頭=綠色，空頭=紅色，中性=黃色/金色
3. 隔天要注意的事件寫在 `event_day`，不再另寫 watch_points
4. **NDX 與 SPX 的報告、帳本、檔名一律分開**，任何時候都要能一眼看出這份是哪一套

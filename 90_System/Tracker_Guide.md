# Tracker 使用指南

## 開始使用

1. 開啟 [Master Goal Tracker](../00_Dashboard/Master_Goal_Tracker.md)，進入各領域 Dashboard。
2. 在 [Goals](../02_Strategy/2027/Learning_Goals/Goals.csv) 確認候選目標；在 [Metrics](02_Databases/Metrics.csv) 記錄實測 baseline，確認正式 target。只有目標和指標都 Approved 才顯示達成率。
3. 活動只寫一次到 [Activities](02_Databases/Activities.csv)。同次活動涉及多領域時，domain_ids 用分號分隔 AR ID，duration_min 仍只填一次。
4. 將指標測量寫到 [Metric Observations](02_Databases/Metric_Observations.csv)，附活動ID、證據與 verified=true。未知值留空；已量測零才填0。
5. 從 repo 根目錄執行 `python 90_System/Scripts/refresh_trackers.py`。這會驗證資料並重建各領域與總覽 Markdown。可用 `--as-of 2027-01-31` 查看截止日快照；`--check` 只驗證不寫入。

## 資料與頁面

CSV 是可編輯的原始資料。Dashboard 是衍生檢視，每次刷新重建，請勿直接在其內記錄實績。領域 Tracker 的活動、證據與能力測量均引用中央資料；額外筆記可放各領域，產出仍存 Projects、Knowledge 或 Assets。

目前沒有背景同步、排程或網頁服務；修改CSV後需執行刷新。可直接請 agent 協助記錄與刷新。Python 3.10以上，僅用標準函式庫。

## 紀錄規則

- CSV 使用UTF-8、ISO日期與小數點，未知數值留空。資料文字TBD表示尚待確認。欄位與ID不要刪除或任意更名。
- 累積型觀測填當次新增量，不填累積總數；按 metric_id + entity_id 去重。entity_id 使用原始作品、訂單、書籍或事件ID；同次活動的不同指標可共用來源。
- 同一作品跨領域可引用，但不把領域數值再相加成全域作品總數。Content_ID識別原創作品，Publication_ID放notes識別平台發布。
- Ratio類型填numerator及denominator，value留空；同期間分母為0時顯示TBD。只合併相同平台、對象與統計口徑且互不重疊的樣本。
- Financial填已核對的期間結果，保留幣別、期間與成本證據；幣別TBD前不輸入金額。
- verified=false表示尚未驗證，不納入結果。verified=true必須有evidence。活動不存在、重複ID、同指標同entity重複觀測會阻止刷新。
- 最新值以date與observation_id排序；同日多筆請以可排序流水號表示先後。基準觀測不算年度新增量，只把數值填baseline並在notes記來源。
- 活動的duration_min單位為分鐘；時數指標的value填分鐘/60。時間總計只從Activities計算，避免跨領域重複計算。

## 檢討與核准

日常記活動；每週看投入與瓶頸；每月核對KPI與能力證據；每季檢查North Star；年度驗收資產。頻率是使用建議，尚未建立行事曆或自動化。

使用 [Review模板](01_Templates/Review_Template.md)，實際發生檢討後存至09_Reviews。目標、權重與定義調整須記錄核准內容和日期，不回寫歷史實績。沒有已核准權重時，不產生全領域總平均或North Star百分比。



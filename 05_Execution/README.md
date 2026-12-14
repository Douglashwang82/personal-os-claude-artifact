# 動態執行安排

從 [北極星目標](../02_Strategy/2027/North_Star_Goals/North_Star_Goals.md) 到今日行動：正式目標 → 目前缺口 → 任務 → 本期容量 → 執行材料 → 實際紀錄。

## Effort

四個級別名稱已依使用者要求採用。以下容量是可修改的起始建議，並非已確認的時間預算；以命令指定的實際可用時間優先。

| Effort | 建議每日容量 | 每日任務上限 | 工作深度 |
|---|---|---|---|
| low | 30分鐘 | 1 | 最小可完成草稿或維持進展 |
| medium | 60分鐘 | 2 | 完成一個小成果並找出弱點 |
| high | 120分鐘 | 3 | 補充證據、測試與應用 |
| mad max | 180分鐘 | 4 | 更完整的交付物與驗證 |

設定在 [Execution_Settings.json](../90_System/Execution_Settings.json)。週與月建議先以5／20個可用日估算，再受期間剩餘日數限制。設定effort不會改動年度目標、核准優先級或運動訓練處方。

## 產生與調整

在repo根目錄執行：

```powershell
python -B 90_System/Scripts/plan_execution.py daily --effort low --minutes 25
python -B 90_System/Scripts/plan_execution.py weekly --effort high --days 3 --minutes 240 --focus NS-01
python -B 90_System/Scripts/plan_execution.py monthly --effort "mad max" --days 10 --minutes 1200
```

`--minutes` 是整個本期剩餘總時間，不是每一天。`--date YYYY-MM-DD`可指定規劃日。`--days`不能超過期間剩餘天數。不指定minutes時會清楚標示使用建議容量。每天可以選不同級別；週月計畫是方向與容量參考，不會鎖住每天的級別。

重新產生會新增版本，保留舊草稿；不覆寫活動、實績與已完成任務。新草稿需自行選定為採用版本，舊版本不再同時執行。三個期間引用同一Task ID，不當成三份額外工作。月週先安排前置與後續順序，日計畫只挑前置已完成的任務。

## 任務與內容生成

每個領域都有自己的 [專屬agent指令](../90_System/Agent_Index.md)。計畫會列出每項任務對應的AGENTS.md，由統籌agent讀取後執行；工具本身不會啟動背景agent。

[Task_Backlog.json](Task_Backlog.json) 是任務唯一來源。範本內的任務是示範，不是新增年度承諾。順序可修改，或用focus選北極星；尚未決定全域優先權。每項已有四種可執行的步驟、時間估計、完成條件與產出位置。

選定任務後，可對agent說：

> 依今天的計畫，為TSK-001產生可以直接作答的學習包。先讀我的現況與錯誤紀錄，包含必要概念、例題、練習、答案和驗收方式。程度未知時先用診斷。

> 為TSK-002產生工作包，引用現有產品資料，提供輸入、具體步驟、交付物模板與驗收清單。

生成規則見 [Execution Workflow](../90_System/Execution_Workflow.md)，模板見 [Task Pack](../90_System/01_Templates/Task_Pack_Template.md)。目前命令工具會選任務並輸出既有步驟；新的個人化教材由agent按請求產生，沒有背景AI服務。

## 完成後

在待辦更新status及evidence，未完成留Planned或Active。真實時間只記Activities一次，實測結果記Metric_Observations。準備規劃文件不算正式產品、出版內容、讀畢書籍或通過能力驗收。2026準備紀錄不混入2027年度成果。

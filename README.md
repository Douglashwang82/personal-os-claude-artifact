# PERSONAL_OS 範本

一套以資料夾為中心的個人目標系統：北極星 → 目標 → 指標 → 任務與習慣 → 每日紀錄。資料存在你自己的電腦（CSV／JSON），搭配 Claude 桌面 app 裡的 PERSONAL_OS artifact 使用。

這份範本只有 3 個虛構的示範領域（English、Physical_Performance、Side_Project），請改成你自己的。

## 需要

- Claude 桌面 app（Windows 或 Mac），用來安裝 PERSONAL_OS artifact
- Python 3.10 以上（只用標準函式庫）
- Git（選用）：如果這個資料夾是 git repo，app 每次寫入後會自動 commit

## 開始

1. 把這個資料夾放在你電腦上，例如 `C:\Users\你\Documents\PERSONAL_OS` 或 `~/PERSONAL_OS`。
2. 在資料夾根目錄執行一次：`python 90_System/Scripts/app_actions.py` 並輸入 `{"action":"refresh"}`，或直接在 app 裡按「重新整理」。
3. 打開分享給你的 PERSONAL_OS artifact，在 Claude 桌面 app 裡安裝成 app，第一次開啟時填入資料夾路徑。

## 改成你自己的

- 北極星：`02_Strategy/2027/North_Star_Goals/North_Star_Goals.md`
- 目標：`02_Strategy/2027/Learning_Goals/Goals.csv`
- 指標：`90_System/02_Databases/Metrics.csv`
- 領域：`90_System/02_Databases/Tracker_Config.json` 加 `03_Areas/<分類>/<領域>/AGENTS.md`
- 任務：`05_Execution/Task_Backlog.json`；習慣：`05_Execution/Habits.json`

改完後在 app 裡重新整理；腳本會驗證資料，有錯會說明哪裡不對。規則見 [AGENTS.md](AGENTS.md) 與 [Tracker 使用指南](90_System/Tracker_Guide.md)。

日期以這台電腦的本地時間為準；要固定時區，可設環境變數 `PERSONAL_OS_TZ`（例如 `Asia/Taipei`）。

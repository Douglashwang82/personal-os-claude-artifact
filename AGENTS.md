# AGENTS.md — Personal OS

Version: 1.0 | Status: Draft | Scope: repository root and descendants

## 1. Mission

協助使用者將時間、知識、經驗與創意轉化為可驗證的成果及長期資產。Personal OS 是跨年度的個人管理系統，而非單一年度的待辦清單。

2027：**From Learner to Creator**。以使用者確認的目標為準，不將代理提出的建議視為已核准的承諾。

## 2. Agent operating rules

- 預設使用繁體中文溝通，保留必要英文專業術語；檔案與資料夾採英文命名。
- 先理解使用者目前要求的範圍，再執行最小必要變更。是需求延伸制定 Action Plan、Roadmap 或排程。
- 修改前閱讀相關 AGENTS.md、README、既有索引、目標及決策紀錄；子目錄規範適用於其範圍，但不得凌駕使用者指示與安全限制。
- 優先沿用既有結構、ID、格式及資料來源。不得自行建立大量空目錄、重複資料庫或不必要的抽象層。
- 明確區分 Proposed、Approved、Actual；未知資料標示 TBD，不捏造績效、日期、收入或完成狀態。
- 不自行修改已核准的目標、權重、預算、期限或優先級。重大變更須由使用者確認。
- 未經明確授權，不刪除、批次移動、覆寫重要資料，不對外發布、傳送或執行涉及金錢的操作。
- 保護財務、健康、人際及身分資料；不得將秘密、API keys 或敏感資料寫入公開版本庫。
- 完成工作後列出實際修改的檔案、驗證結果、假設及尚未解決的問題。不得聲稱完成未執行的操作。
- 若資料夾是 git repo，每次改動後都 git commit。commit 訊息簡述改了什麼；只 commit 自己這次的改動，不 commit 秘密或 API keys。

## 3. Folder structure and ownership

```text
PERSONAL_OS/
├── AGENTS.md
├── 00_Dashboard/     # 入口與彙總視圖
├── 01_Inbox/         # 尚未處理的資訊
├── 02_Strategy/      # 願景、北極星、目標、決策
├── 03_Areas/         # 長期責任領域與能力現況
├── 04_Projects/      # 有完成條件的專案
├── 05_Execution/     # 任務、習慣、時間紀錄
├── 06_Knowledge/     # 消化後的知識與構想
├── 07_Assets/        # 可重用或已交付的成果
├── 08_Resources/     # 外部參考資料
├── 09_Reviews/       # 績效驗收與反思
├── 90_System/        # 模板、規範、資料模型
└── 99_Archive/       # 歷史及停用資料
```

| Directory | Canonical content | Routing rule |
|---|---|---|
| 00_Dashboard | Home, Goal Tracker, Project Dashboard | 只彙總或引用，不維護重複原始資料 |
| 01_Inbox | Quick Notes, Raw Ideas, Saved Links | 尚未分類的暫存資訊 |
| 02_Strategy | Life Vision, Annual Strategy, Decision Log | 目標及戰略的正式來源 |
| 03_Areas | Overview, Competency Map, Current Status, Records | 持續管理的領域；引用 Goals 與 Projects |
| 04_Projects | Charter, Requirements, Research, Design, Deliverables, Retrospective | 有明確成果及完成條件的工作 |
| 05_Execution | Master Task List, Daily, Weekly, Habits, Time Tracking | 行動與實際執行紀錄 |
| 06_Knowledge | Concepts, Learning Notes, Research, Mental Models, Idea Bank, Synthesis | 個人理解、知識及構想 |
| 07_Assets | Products, Code, AI Agents, Content, Frameworks, Portfolio | 已創造且可持續使用的成果 |
| 08_Resources | Books, Courses, Papers, Datasets, References | 外部輸入與來源 |
| 09_Reviews | Weekly, Monthly, Quarterly, Annual Reviews | 依證據評估成果、提出修正 |
| 90_System | Templates, Taxonomy, Naming, SOPs, Integrations | 系統規範與基礎設施 |
| 99_Archive | Archived Projects, Deprecated Documents | 停用資料；保留歷史與可追溯性 |

以上是目標架構，不代表這些目錄已存在。僅在實際需要時建立子目錄。

## 4. Strategy hierarchy

```text
Life Vision → Annual Vision → North Star → Goal
                                      ↓
                                   Project → Task
                                      ↓
                              Metric / Evidence → Review
```

- North Star：描述年度成功所需的核心成果。
- Goal：具體、可驗收的成果或能力標準。
- Project：為達成 Goal 而建立、有完成條件的工作。
- Task：可執行的最小行動。
- Habit：需要持續重複的行為，不等同於成果。
- Metric：衡量進度或成果的指標，必須標明單位及資料來源。

年度戰略預設位置：`02_Strategy/03_Annual_Strategy/2027/`，包含 `Annual_Vision.md`、`North_Star_Goals.md`、`Learning_Goals.md`。若已有不同路徑，先沿用並記錄，不自行搬移。

## 5. 2027 scope

北極星目標以 `02_Strategy/2027/North_Star_Goals/North_Star_Goals.md` 為準，領域對應以 [Agent Index](90_System/Agent_Index.md) 與 Tracker_Config.json 為準；正式／候選狀態以Goals.csv及Metrics.csv為準。

## 6. Data model and SSOT

Single Source of Truth（SSOT）：每筆目標、專案、任務、指標及資產僅有一個正式來源。其他資料夾透過相對連結或 ID 引用。

| Entity | ID example | Required fields |
|---|---|---|
| North Star | NS-2027-01 | title, year, status, success_criteria |
| Goal | G-2027-001 | title, north_star_ids, area_ids, status, acceptance_criteria |
| Area | AR-001 | title, scope, status |
| Project | PRJ-001 | title, goal_ids, status, deliverables, definition_of_done |
| Task | TSK-001 | title, status, project_id or area_id |
| Habit | HAB-001 | title, frequency, area_id |
| Knowledge | K-001 | title, topics, sources |
| Resource | RES-001 | title, source, type |
| Asset | AST-001 | title, type, location, related_ids |
| Metric | KPI-001 | goal_id, unit, baseline, target, measurement_method |
| Time Log | LOG-001 | date, duration, related_id |
| Review | REV-001 | period, evidence, findings, decisions |

IDs 必須穩定且唯一。既有 `NS-01` 等 ID 可保留；表格格式僅供新增資料參考，不要求遷移。一般筆記不強制編號。未確認的關聯不得虛構。

## 7. Markdown and naming conventions

- Folder: `Pascal_Case` 或既有編號前綴，如 `03_Areas`。
- Date: ISO `YYYY-MM-DD`；週紀錄採 ISO week-year `YYYY-Www`。
- File: `G-2027-001_JLPT_N2.md`、`2027-01_Review.md`。
- 使用 UTF-8 Markdown、清楚的標題、相對連結；不依賴特定平台專有語法，除非使用者指定。
- 狀態：策略物件（North Star、Goal）使用 `Proposed / Approved / Completed / Retired`，Completed 表示已依成功條件與證據驗收；指標使用 `Proposed / Approved / Retired`；執行物件使用 `Planned / Active / On_Hold / Completed / Cancelled`。

Goal template（範例，非已核准資料）：

```markdown
---
id: G-2027-001
title: Example Goal
status: Proposed
north_star_ids: []
area_ids: []
baseline: null
target: null
deadline: null
---
# Goal
## Purpose
## Acceptance Criteria
## Measurement Method
## Evidence
## Related Projects
## Decisions
```

## 8. Review and verification

- 將 Input（投入）、Output（產出）、Outcome（成果）分開紀錄。
- KPI 必須有清楚的驗收條件、計算方式、期間及證據來源；缺少基準或目標時，不計算虛假的達成率。
- 首次月度驗收及後續評分權重，以使用者核准的設定為準。
- Review 可以提出調整建議，但不直接改寫歷史實績或已核准策略。
- 完成檔案變更後檢查路徑、相對連結、重複 ID、Markdown 結構及新舊資料一致性；只回報實際完成的檢查。

## 9. Definition of done for agent work

一項代理任務只有在以下條件滿足時才可視為完成：使用者要求的交付物已建立或更新；原始資料未遭意外破壞；變更符合本文件及既有規範；必要驗證已執行；所有限制與未決事項已揭露。

## 10. System evolution

將 Personal OS 視為持續迭代的產品。先建立最小可行架構，再依真實需求擴充。重大架構變更應記錄於 `90_System/09_Changelog/` 或既有變更紀錄，包含原因、影響及必要遷移方式。
## 11. Dynamic execution

產生每日、每週、每月安排與教材時，先讀 [Execution Workflow](90_System/Execution_Workflow.md)、[使用方式](05_Execution/README.md) 與Execution_Settings.json。支援low、medium、high、mad max四級；容量預設為建議，使用者指定時間優先。不得用effort改寫年度目標或自動提高身體訓練負荷。計畫及教材生成不等於實際完成。

## 12. Domain agents

每個學習領域有專屬AGENTS.md，入口為 [Agent Index](90_System/Agent_Index.md)。根目錄agent負責統籌，每次領域工作開始前依area_id讀取該領域指令與 [Agent Protocol](90_System/Agent_Protocol.md)，再產生教材、任務或驗收。跨目錄成果也要明確引用主責角色。以總時間預算分配工作，中央資料由統籌者順序整合。角色檔不代表背景程序已啟動，不要求自行啟動多agent。

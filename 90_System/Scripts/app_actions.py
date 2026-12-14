"""Write actions for the PERSONAL_OS desktop app (stdlib only).

Reads one JSON request from stdin (UTF-8), applies it to the canonical data,
validates everything with refresh_trackers.load(), and restores the original
files if validation fails. On success it refreshes the Markdown dashboards and
the web snapshot. Prints one JSON result to stdout.

Actions:
  {"action": "refresh"}
  {"action": "log_activity", "date": "YYYY-MM-DD", "area_ids": ["AR-001"],
   "activity": "...", "duration_min": 25, "start_time": "HH:MM" (optional), "project_id": "", "evidence": "",
   "notes": "", "task_id": "TSK-001" (optional, note only),
   "observations": [{"metric_id": "...", "value": 1, "numerator": null,
                     "denominator": null, "entity_id": "...", "evidence": "",
                     "verified": true, "notes": ""}]}
  {"action": "complete_task", "task_id": "TSK-001", "evidence": "path or URL"}
  {"action": "finish_task", "task_id": "TSK-001", "effort": "low", "date": "YYYY-MM-DD"}
   Used when every done criterion is ticked: logs one activity (planned minutes,
   evidence = the task's deliverable) and marks the task Completed, together.
  {"action": "add_task", "task": {title, goal_id, area_id, deliverable, depends_on,
   variants: {low|medium|high|mad max: {minutes, action, steps: [...], done: [...]}}},
   "source_task": "TSK-001"}
   Appends the next task (new TSK id, status Planned, planning_status Proposed).
  {"action": "set_habits", "active": ["HAB-001", ...]}
   Sets exactly these habits Active; other Active habits go back to Proposed.
  {"action": "set_habit_chat", "id": "HAB-001", "chat": "<thread link or claude.ai/chat/<uuid>>" or ""}
   Binds (or clears) the Claude conversation used for this habit.
  {"action": "set_priority", "id": "G-2027-001", "priority": 1-5 or null}
   Writes the goal's priority score (5 = highest; null = TBD). Daily plans pick
   tasks of higher-priority goals first.
  {"action": "set_status", "kind": "goal" | "north_star", "id": "G-2027-003",
   "status": "Proposed" | "Approved" | "Completed" | "Retired", "note": "..."}
   Deleting from the app sets Retired: IDs stay so metrics, tasks and history
   still resolve. The note is optional.
   Every change is appended to 90_System/Tracker_Changes.md.
  {"action": "log_habit", "date": "YYYY-MM-DD", "habit_id": "HAB-001", "planned_qty": 10,
   "done_qty": 10, "correct": 8, "total": 10, "difficulty": "N5", "minutes": 15 or "TBD",
   "pack_path": "06_Knowledge/...", "notes": "..."}
   Appends one row to 05_Execution/Habit_Log.csv (log_id HL-YYYYMMDD-HAB-xxx;
   a second row for the same habit and day gets a -2, -3 suffix).
  {"action": "save_pack", "habit_id": "HAB-001", "name": "2026-12-14_N5.md", "content": "..."}
   Writes a learning pack under 06_Knowledge/Learning_Packs/HAB-xxx/ (creates or replaces).
  {"action": "set_difficulty", "habit_id": "HAB-001", "level": "N5", "reason": "..."}
   Sets Habits.json difficulty.current (must be one of its levels) and logs the change.
  {"action": "update_activity", "id": "ACT-...", "date", "area_ids", "activity", "duration_min",
   "start_time", "evidence", "notes"}   (only the keys given are changed)
  {"action": "delete_activity", "id": "ACT-..."}
   Removes the row and its linked metric observations; logged in Tracker_Changes.md.
  {"action": "update_habit_log", "id": "HL-...", "date", "done_qty", "correct", "total", "minutes", "notes"}
  {"action": "delete_habit_log", "id": "HL-..."}
  {"action": "resume_init", "resume": {...}, "source_name": "cv.pdf", "source_b64": "...", "source_text": "...", "replace": false}
   Creates 03_Areas/07_Career/Resume/resume.json from the uploaded resume (original kept under source/).
  {"action": "resume_update", "resume": {...}, "reason": "...", "goal_id": "G-...", "changes": ["..."]}
   Replaces resume.json (validated); every change is a line in Resume/History.md.
  {"action": "resume_export", "html": "<!DOCTYPE html>..."}
   Prints the page to Resume/exports/Resume_YYYY-MM-DD.pdf with headless Edge (or Chrome).

After every successful action the folder is committed to git, if it is a git repo. A git failure never undoes the write; the result
then carries commit_error instead of commit.
"""
import csv
import io
import json
import os
import subprocess
import sys
from datetime import date
from pathlib import Path

import refresh_trackers as tracker
import export_snapshot

ROOT = tracker.ROOT
ACTS = ROOT/'90_System/02_Databases/Activities.csv'
OBS = ROOT/'90_System/02_Databases/Metric_Observations.csv'
TASKS = ROOT/'05_Execution/Task_Backlog.json'
GOALS = ROOT/tracker.GOALS
HABITS = ROOT/'05_Execution/Habits.json'
HABIT_LOG = ROOT/'05_Execution/Habit_Log.csv'
PACKS = ROOT/'06_Knowledge/Learning_Packs'
NORTH_STARS = ROOT/tracker.NORTH_STARS
CHANGES = ROOT/'90_System/Tracker_Changes.md'
STRATEGY_STATUSES = ('Proposed', 'Approved', 'Completed', 'Retired')


def text(v):
    return '' if v is None else str(v).replace('\r', ' ').replace('\n', ' ').strip()


def numtext(v):
    if v is None or v == '':
        return ''
    f = float(v)
    return str(int(f)) if f.is_integer() else str(f)


def next_id(path, prefix, day):
    with path.open(encoding='utf-8-sig', newline='') as f:
        ids = [r[0] for r in csv.reader(f)][1:]
    stem = f"{prefix}-{day.replace('-', '')}-"
    n = max([int(i[len(stem):]) for i in ids if i.startswith(stem) and i[len(stem):].isdigit()] or [0]) + 1
    return f'{stem}{n:03d}'


def append_row(path, row):
    data = path.read_bytes()
    # Keep the file's own line ending (CRLF unless the file is plain LF), like edit_rows.
    nl = '\n' if b'\n' in data and b'\r\n' not in data else '\r\n'
    buf = io.StringIO()
    csv.writer(buf, lineterminator=nl).writerow(row)
    sep = b'' if data.endswith(b'\n') or not data else nl.encode()
    path.write_bytes(data + sep + buf.getvalue().encode('utf-8'))


def clean_start(v):
    start = text(v)
    if not start:
        return ''
    hh, _, mm = start.partition(':')
    if not (hh.isdigit() and mm[:2].isdigit() and 0 <= int(hh) < 24 and 0 <= int(mm[:2]) < 60):
        raise ValueError('開始時間要是 HH:MM')
    return f'{int(hh):02d}:{int(mm[:2]):02d}'


def edit_rows(path, change):
    """Rewrite a CSV keeping its BOM and line endings. change(header, rows) returns the new rows."""
    data = path.read_bytes()
    bom = data.startswith(b'\xef\xbb\xbf')
    nl = '\r\n' if b'\r\n' in data else '\n'
    rows = [r for r in csv.reader(io.StringIO(data.decode('utf-8-sig'), newline='')) if r]
    header, body = rows[0], rows[1:]
    body = change(header, body)
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator=nl)
    w.writerow(header)
    w.writerows(body)
    path.write_bytes((b'\xef\xbb\xbf' if bom else b'') + buf.getvalue().encode('utf-8'))


def edit_one(path, rid, fields, what):
    """Set columns of the row whose first column is rid; fields None deletes it. Returns the old row as a dict."""
    found = {}

    def change(header, body):
        hits = [i for i, r in enumerate(body) if r[0] == rid]
        if len(hits) != 1:
            raise ValueError(f'找不到{what} {rid}')
        row = body[hits[0]] + [''] * (len(header) - len(body[hits[0]]))
        found.update(zip(header, row))
        if fields is None:
            return body[:hits[0]] + body[hits[0] + 1:]
        for k, v in fields.items():
            row[header.index(k)] = v
        body[hits[0]] = row
        return body
    edit_rows(path, change)
    return found


def update_activity(req):
    rid = text(req.get('id'))
    f = {}
    if 'date' in req:
        date.fromisoformat(req['date']); f['date'] = req['date']
    if 'area_ids' in req:
        areas = [a for a in req.get('area_ids') or [] if a]
        if not areas:
            raise ValueError('至少選一個領域')
        f['domain_ids'] = ';'.join(areas)
    if 'activity' in req:
        if not text(req['activity']):
            raise ValueError('請填寫活動內容')
        f['activity'] = text(req['activity'])
    if 'duration_min' in req:
        f['duration_min'] = numtext(req['duration_min'])
    if 'start_time' in req:
        f['start_time'] = clean_start(req['start_time'])
    for k in ('evidence', 'notes', 'project_id'):
        if k in req:
            f[k] = text(req[k])
    edit_one(ACTS, rid, f, '活動')
    return dict(activity_id=rid)


def delete_activity(req):
    rid = text(req.get('id'))
    old = edit_one(ACTS, rid, None, '活動')
    gone = []

    def drop(header, body):
        col = header.index('activity_id')
        gone.extend(r[0] for r in body if len(r) > col and r[col] == rid)
        return [r for r in body if not (len(r) > col and r[col] == rid)]
    edit_rows(OBS, drop)
    log_change(f"刪除活動 {rid}（{old.get('date')} {old.get('activity')}）" + (f"與觀測 {'、'.join(gone)}" if gone else ''))
    return dict(activity_id=rid, observation_ids=gone)


def update_habit_log(req):
    rid = text(req.get('id'))
    f = {}
    if 'date' in req:
        date.fromisoformat(req['date']); f['date'] = req['date']
    for k in ('done_qty', 'correct', 'total'):
        if k in req:
            f[k] = numtext(req[k])
    if 'minutes' in req:
        m = req['minutes']
        f['minutes'] = 'TBD' if m in (None, '', 'TBD') else numtext(max(1, float(m)))
    if 'notes' in req:
        f['notes'] = text(req['notes'])
    edit_one(HABIT_LOG, rid, f, '習慣紀錄')
    return dict(log_id=rid)


def delete_habit_log(req):
    rid = text(req.get('id'))
    old = edit_one(HABIT_LOG, rid, None, '習慣紀錄')
    log_change(f"刪除習慣紀錄 {rid}（{old.get('date')} {old.get('habit_id')}）")
    return dict(log_id=rid)


def log_activity(req):
    day = req['date']
    date.fromisoformat(day)
    areas = [a for a in req.get('area_ids', []) if a]
    if not areas:
        raise ValueError('至少選一個領域')
    if not text(req.get('activity')):
        raise ValueError('請填寫活動內容')
    start = clean_start(req.get('start_time'))
    act_id = next_id(ACTS, 'ACT', day)
    notes = text(req.get('notes'))
    if req.get('task_id'):
        notes = (f"task={text(req['task_id'])}; " + notes).strip('; ').strip()
    append_row(ACTS, [act_id, day, ';'.join(areas), text(req['activity']), numtext(req.get('duration_min')),
                      text(req.get('project_id')), text(req.get('evidence')), notes, start])
    obs_ids = []
    for o in req.get('observations') or []:
        oid = next_id(OBS, 'OBS', day)
        append_row(OBS, [oid, text(o['metric_id']), act_id, day, numtext(o.get('value')), numtext(o.get('numerator')),
                         numtext(o.get('denominator')), text(o.get('entity_id')) or act_id, text(o.get('evidence')),
                         'true' if o.get('verified') else 'false', text(o.get('notes'))])
        obs_ids.append(oid)
    return dict(activity_id=act_id, observation_ids=obs_ids)


def complete_task(req):
    raw = TASKS.read_bytes().decode('utf-8')
    tasks = json.loads(raw)
    for t in tasks:
        if t['task_id'] == req['task_id']:
            if not text(req.get('evidence')):
                raise ValueError('完成任務需要證據（檔案路徑或網址）')
            t['status'] = 'Completed'
            t['evidence'] = text(req['evidence'])
            break
    else:
        raise ValueError('找不到任務 ' + str(req['task_id']))
    nl = '\r\n' if '\r\n' in raw else '\n'
    TASKS.write_text((json.dumps(tasks, ensure_ascii=False, indent=2) + '\n').replace('\n', nl), encoding='utf-8', newline='')
    return dict(task_id=req['task_id'])


def finish_task(req):
    tasks = json.loads(TASKS.read_bytes().decode('utf-8'))
    t = next((x for x in tasks if x['task_id'] == req.get('task_id')), None)
    if t is None:
        raise ValueError('找不到任務 ' + str(req.get('task_id')))
    if t['status'] == 'Completed':
        raise ValueError(t['task_id'] + ' 已經完成過了')
    effort = req.get('effort') if req.get('effort') in t['variants'] else 'low'
    v = t['variants'][effort]
    act = log_activity(dict(date=req['date'], area_ids=[t['area_id']], activity=f"{t['title']}（{effort}）",
                            duration_min=v['minutes'], evidence=t['deliverable'], task_id=t['task_id'],
                            notes='完成條件全部勾選後由 app 自動記錄；分鐘數為計畫值'))
    complete_task(dict(task_id=t['task_id'], evidence=t['deliverable']))
    return dict(task_id=t['task_id'], **act)


EFFORTS = ('low', 'medium', 'high', 'mad max')


def add_task(req):
    t = req.get('task') or {}
    goals = {g['goal_id']: g for g in tracker.read_csv(ROOT, tracker.GOALS, ['goal_id', 'area_ids', 'status'])}
    g = goals.get(t.get('goal_id'))
    if g is None or t.get('area_id') not in g['area_ids'].split(';'):
        raise ValueError('任務的目標或領域無效')
    if g['status'] != 'Approved':
        raise ValueError(f"{g['goal_id']} 不是 Approved，不產生任務")
    title, deliverable = text(t.get('title')), text(t.get('deliverable')).replace('\\', '/')
    if not title or not deliverable or deliverable.startswith('/') or '..' in deliverable or ':' in deliverable:
        raise ValueError('任務標題或產出位置無效')
    raw = TASKS.read_bytes().decode('utf-8')
    tasks = json.loads(raw)
    ids = {x['task_id'] for x in tasks}
    deps = [d for d in (t.get('depends_on') or []) if d]
    if not set(deps) <= ids:
        raise ValueError('前置任務不存在')
    variants = {}
    for e in EFFORTS:
        v = (t.get('variants') or {}).get(e) or {}
        steps = [text(x) for x in v.get('steps') or [] if text(x)]
        done = [text(x) for x in v.get('done') or [] if text(x)]
        minutes = int(v.get('minutes') or 0)
        if not (5 <= minutes <= 180) or not (2 <= len(steps) <= 8) or not (1 <= len(done) <= 6):
            raise ValueError(f'{e} 版本的分鐘數、步驟或完成條件不完整')
        variants[e] = dict(minutes=minutes, action=text(v.get('action')) or title, steps=steps, done=done)
    n = max(int(x[4:]) for x in ids if x.startswith('TSK-') and x[4:].isdigit()) + 1
    new = dict(task_id=f'TSK-{n:03d}', title=title, goal_id=g['goal_id'], area_id=t['area_id'], status='Planned',
               planning_status='Proposed', depends_on=deps, deliverable=deliverable, evidence='',
               variants=variants, generated_by='PERSONAL_OS app (Claude)', source_task=text(req.get('source_task')))
    tasks.append(new)
    nl = '\r\n' if '\r\n' in raw else '\n'
    TASKS.write_bytes((json.dumps(tasks, ensure_ascii=False, indent=2) + '\n').replace('\n', nl).encode('utf-8'))
    return dict(task_id=new['task_id'], title=title)


def set_goal_field(sid, field, value):
    raw = GOALS.read_bytes().decode('utf-8')
    nl = '\r\n' if '\r\n' in raw else '\n'
    lines = raw.split(nl)
    col = next(csv.reader([lines[0]])).index(field)
    hits = [i for i, line in enumerate(lines[1:], 1) if line and next(csv.reader([line]))[0] == sid]
    if len(hits) != 1:
        raise ValueError('找不到目標 ' + sid)
    row = next(csv.reader([lines[hits[0]]]))
    old = row[col]
    row[col] = value
    buf = io.StringIO(); csv.writer(buf, lineterminator='').writerow(row)
    lines[hits[0]] = buf.getvalue()
    GOALS.write_bytes(nl.join(lines).encode('utf-8'))
    return old


def log_change(entry_text):
    raw = CHANGES.read_bytes().decode('utf-8')
    nl = '\r\n' if '\r\n' in raw else '\n'
    heading = '## 策略狀態變更紀錄'
    if heading not in raw:
        raw = raw.rstrip() + nl + nl + heading + nl + nl
    elif not raw.endswith(nl):
        raw += nl
    CHANGES.write_bytes((raw + f"- {tracker.today_chicago().isoformat()}：{entry_text}（由 PERSONAL_OS app 變更）" + nl).encode('utf-8'))


def set_habits(req):
    raw = HABITS.read_bytes().decode('utf-8')
    habits = json.loads(raw)
    ids = {h['habit_id'] for h in habits}
    active = set(req.get('active') or [])
    if not active <= ids:
        raise ValueError('有不存在的習慣 ID')
    goals = {g['goal_id']: g for g in tracker.read_csv(ROOT, tracker.GOALS, ['goal_id', 'status'])}
    changed = []
    for h in habits:
        new = 'Active' if h['habit_id'] in active else ('Proposed' if h['status'] == 'Active' else h['status'])
        if new == 'Active' and goals.get(h['goal_id'], {}).get('status') != 'Approved':
            raise ValueError(f"{h['habit_id']} 對應的目標 {h['goal_id']} 不是 Approved")
        if new != h['status']:
            changed.append(f"{h['habit_id']} {h['status']} → {new}")
            h['status'] = new
    nl = '\r\n' if '\r\n' in raw else '\n'
    HABITS.write_bytes((json.dumps(habits, ensure_ascii=False, indent=2) + '\n').replace('\n', nl).encode('utf-8'))
    if changed:
        log_change('習慣 ' + '、'.join(changed))
    return dict(active=sorted(active), changed=changed)


def set_habit_chat(req):
    import re
    raw = HABITS.read_bytes().decode('utf-8')
    habits = json.loads(raw)
    h = next((x for x in habits if x['habit_id'] == req.get('id')), None)
    if h is None:
        raise ValueError('找不到習慣 ' + str(req.get('id')))
    chat = text(req.get('chat'))
    if chat:
        t = re.search(r'(chan_[A-Za-z0-9]+)\?thread=(cmsg_[A-Za-z0-9]+)', chat)
        m = re.search(r'/chat/([0-9a-fA-F-]{36})', chat) or re.fullmatch(r'([0-9a-fA-F-]{36})', chat)
        if t:
            h['chat_id'] = f'https://claude.ai/code/project/{t.group(1)}?thread={t.group(2)}'
        elif m:
            h['chat_id'] = m.group(1).lower()
        else:
            raise ValueError('看不懂這個網址，請貼上 thread 或 claude.ai/chat/… 的連結')
    else:
        h.pop('chat_id', None)
    nl = '\r\n' if '\r\n' in raw else '\n'
    HABITS.write_bytes((json.dumps(habits, ensure_ascii=False, indent=2) + '\n').replace('\n', nl).encode('utf-8'))
    return dict(id=h['habit_id'], chat_id=h.get('chat_id'))


def set_priority(req):
    sid, p = text(req.get('id')), req.get('priority')
    if p in (None, ''):
        value = 'TBD'
    else:
        p = int(p)
        if not 1 <= p <= 5:
            raise ValueError('priority 只能是 1 到 5')
        value = str(p)
    old = set_goal_field(sid, 'priority', value)
    if old != value:
        log_change(f'{sid} priority {old} → {value}')
    return dict(id=sid, old=old, priority=value)


def set_status(req):
    kind, sid, status, note = req.get('kind'), text(req.get('id')), req.get('status'), text(req.get('note'))
    if status not in STRATEGY_STATUSES:
        raise ValueError('狀態只能是 ' + ' / '.join(STRATEGY_STATUSES))
    if kind == 'goal':
        raw = GOALS.read_bytes().decode('utf-8')
        nl = '\r\n' if '\r\n' in raw else '\n'
        lines = raw.split(nl)
        header = next(csv.reader([lines[0]]))
        col = header.index('status')
        hits = [i for i, line in enumerate(lines[1:], 1) if line and next(csv.reader([line]))[0] == sid]
        if len(hits) != 1:
            raise ValueError('找不到目標 ' + sid)
        row = next(csv.reader([lines[hits[0]]]))
        old = row[col]
        row[col] = status
        buf = io.StringIO(); csv.writer(buf, lineterminator='').writerow(row)
        lines[hits[0]] = buf.getvalue()
        GOALS.write_bytes(nl.join(lines).encode('utf-8'))
    elif kind == 'north_star':
        raw = NORTH_STARS.read_bytes().decode('utf-8')
        nl = '\r\n' if '\r\n' in raw else '\n'
        lines = raw.split(nl)
        start = [i for i, line in enumerate(lines) if line.startswith(f'## {sid} ')]
        if len(start) != 1:
            raise ValueError('找不到 North Star ' + sid)
        i = start[0] + 1
        while i < len(lines) and not lines[i].startswith('## '):
            if lines[i].startswith('- status: '):
                old = lines[i][len('- status: '):].strip()
                lines[i] = '- status: ' + status
                break
            i += 1
        else:
            raise ValueError(sid + ' 沒有 status 欄位')
        NORTH_STARS.write_bytes(nl.join(lines).encode('utf-8'))
    else:
        raise ValueError('未知的對象類型')
    if old == status:
        return dict(id=sid, status=status, unchanged=True)
    raw = CHANGES.read_bytes().decode('utf-8')
    nl = '\r\n' if '\r\n' in raw else '\n'
    heading = '## 策略狀態變更紀錄'
    entry = f"- {tracker.today_chicago().isoformat()}：{sid} {old} → {status}（由 PERSONAL_OS app 變更）" + (f"：{note}" if note else '')
    if heading not in raw:
        raw = raw.rstrip() + nl + nl + heading + nl + nl
    elif not raw.endswith(nl):
        raw += nl
    CHANGES.write_bytes((raw + entry + nl).encode('utf-8'))
    return dict(id=sid, old=old, status=status)


def load_habits():
    raw = HABITS.read_bytes().decode('utf-8')
    return raw, json.loads(raw)


def save_habits(raw, habits):
    nl = '\r\n' if '\r\n' in raw else '\n'
    HABITS.write_bytes((json.dumps(habits, ensure_ascii=False, indent=2) + '\n').replace('\n', nl).encode('utf-8'))


def find_habit(habits, hid):
    h = next((x for x in habits if x['habit_id'] == hid), None)
    if h is None:
        raise ValueError('找不到習慣 ' + str(hid))
    return h


def log_habit(req):
    day = text(req.get('date'))
    date.fromisoformat(day)
    _, habits = load_habits()
    h = find_habit(habits, text(req.get('habit_id')))
    with HABIT_LOG.open(encoding='utf-8-sig', newline='') as f:
        ids = {r[0] for r in csv.reader(f) if r}
    base = f"HL-{day.replace('-', '')}-{h['habit_id']}"
    log_id, n = base, 1
    while log_id in ids:
        n += 1
        log_id = f'{base}-{n}'
    mins = req.get('minutes')
    mins = 'TBD' if mins in (None, '', 'TBD') else numtext(max(1, float(mins)))
    level = text(req.get('difficulty')) or h['difficulty']['current']
    append_row(HABIT_LOG, [log_id, day, h['habit_id'], numtext(req.get('planned_qty', h.get('quantity'))),
                           numtext(req.get('done_qty')), numtext(req.get('correct')), numtext(req.get('total')),
                           level, mins, text(req.get('pack_path')), text(req.get('notes'))])
    return dict(log_id=log_id)


def save_pack(req):
    import re
    _, habits = load_habits()
    h = find_habit(habits, text(req.get('habit_id')))
    name = text(req.get('name'))
    if not re.fullmatch(r'[^\\/:*?"<>|]{1,120}\.md', name) or name.startswith('.'):
        raise ValueError('檔名要是單一個 .md 檔名，不能含路徑')
    content = req.get('content') or ''
    if not content.strip():
        raise ValueError('內容是空的')
    folder = PACKS/h['habit_id']
    folder.mkdir(parents=True, exist_ok=True)
    path = folder/name
    existed = path.exists()
    PACK_BACKUP.append((path, path.read_bytes() if existed else None))
    path.write_bytes(content.replace('\r\n', '\n').encode('utf-8'))
    return dict(path=path.relative_to(ROOT).as_posix(), replaced=existed)


PACK_BACKUP = []


def set_difficulty(req):
    raw, habits = load_habits()
    h = find_habit(habits, text(req.get('habit_id')))
    level = text(req.get('level'))
    if level not in h['difficulty']['levels']:
        raise ValueError(f"{h['habit_id']} 的難度只能是：" + '、'.join(h['difficulty']['levels']))
    old = h['difficulty']['current']
    if old == level:
        return dict(habit_id=h['habit_id'], old=old, level=level)
    h['difficulty']['current'] = level
    save_habits(raw, habits)
    reason = text(req.get('reason'))
    log_change(f"習慣 {h['habit_id']} 難度 {old} → {level}" + (f'（{reason}）' if reason else ''))
    return dict(habit_id=h['habit_id'], old=old, level=level)


RESUME_DIR = ROOT/'03_Areas/07_Career/Resume'
RESUME = RESUME_DIR/'resume.json'
RESUME_LOG = RESUME_DIR/'History.md'
RESUME_LISTS = {
    'experience': ('company', 'title', 'location', 'start', 'end'),
    'projects': ('name', 'role', 'start', 'end', 'link'),
    'education': ('school', 'degree', 'location', 'start', 'end'),
}


def clean_resume(r):
    """Checks the resume's shape and returns a normalized copy (every key present)."""
    if not isinstance(r, dict):
        raise ValueError('履歷內容格式不對（要是 JSON 物件）')

    def s(v):
        if v is None:
            return ''
        if not isinstance(v, (str, int, float)):
            raise ValueError('履歷欄位要是文字')
        return str(v).strip()

    def strs(v):
        if v in (None, ''):
            return []
        if not isinstance(v, list):
            raise ValueError('履歷的條列欄位要是清單')
        return [s(x) for x in v if s(x)]

    c = r.get('contact') or {}
    if not isinstance(c, dict):
        raise ValueError('contact 要是物件')
    out = dict(
        name=s(r.get('name')), headline=s(r.get('headline')), summary=s(r.get('summary')),
        contact=dict(email=s(c.get('email')), phone=s(c.get('phone')), location=s(c.get('location')),
                     links=[dict(label=s(x.get('label')), url=s(x.get('url'))) for x in (c.get('links') or []) if isinstance(x, dict) and s(x.get('url'))]),
    )
    for key, fields in RESUME_LISTS.items():
        items = r.get(key) or []
        if not isinstance(items, list):
            raise ValueError(key + ' 要是清單')
        out[key] = []
        for x in items:
            if not isinstance(x, dict):
                raise ValueError(key + ' 的每一項要是物件')
            row = {f: s(x.get(f)) for f in fields}
            row['bullets'] = strs(x.get('bullets'))
            out[key].append(row)
    skills = r.get('skills') or []
    if not isinstance(skills, list):
        raise ValueError('skills 要是清單')
    out['skills'] = [dict(group=s(x.get('group')), items=strs(x.get('items'))) for x in skills if isinstance(x, dict)]
    out['certifications'] = strs(r.get('certifications'))
    out['languages'] = strs(r.get('languages'))
    ach = r.get('achievements') or []
    if not isinstance(ach, list):
        raise ValueError('achievements 要是清單')
    out['achievements'] = [dict(text=s(x.get('text')), goal_id=s(x.get('goal_id')), date=s(x.get('date'))) for x in ach if isinstance(x, dict) and s(x.get('text'))]
    if not out['name']:
        raise ValueError('履歷缺少姓名（name）')
    return out


def keep_file(path):
    PACK_BACKUP.append((path, path.read_bytes() if path.exists() else None))


def write_resume(r, meta):
    RESUME_DIR.mkdir(parents=True, exist_ok=True)
    keep_file(RESUME)
    RESUME.write_bytes((json.dumps(dict(r, meta=meta), ensure_ascii=False, indent=2) + '\n').encode('utf-8'))


def resume_history(line):
    keep_file(RESUME_LOG)
    raw = RESUME_LOG.read_bytes().decode('utf-8') if RESUME_LOG.exists() else '# 履歷變更紀錄\n\n'
    if not raw.endswith('\n'):
        raw += '\n'
    RESUME_LOG.write_bytes((raw + f"- {tracker.today_chicago().isoformat()}：{line}\n").encode('utf-8'))


def resume_init(req):
    import base64
    import re
    if RESUME.exists() and not req.get('replace'):
        raise ValueError('已經有履歷了；要用新檔案重新初始化請加 replace')
    r = clean_resume(req.get('resume'))
    today = tracker.today_chicago().isoformat()
    meta = dict(initialized=today, updated=today, source='')
    name = text(req.get('source_name'))
    if name:
        name = re.sub(r'[\\/:*?"<>|]+', '_', name).strip(' .')[:100] or 'resume'
        src = RESUME_DIR/'source'
        src.mkdir(parents=True, exist_ok=True)
        if req.get('source_b64'):
            keep_file(src/name)
            (src/name).write_bytes(base64.b64decode(req['source_b64']))
            meta['source'] = (src/name).relative_to(ROOT).as_posix()
        if text(req.get('source_text')):
            txt = src/(Path(name).stem + '.txt')
            keep_file(txt)
            txt.write_bytes(req['source_text'].replace('\r\n', '\n').encode('utf-8'))
            meta['source'] = meta['source'] or txt.relative_to(ROOT).as_posix()
    write_resume(r, meta)
    resume_history(('重新初始化' if req.get('replace') else '初始化') + (f"，來源 {meta['source']}" if meta['source'] else ''))
    return dict(path=RESUME.relative_to(ROOT).as_posix())


def resume_update(req):
    if not RESUME.exists():
        raise ValueError('還沒有履歷，請先上傳')
    old = json.loads(RESUME.read_bytes().decode('utf-8'))
    r = clean_resume(req.get('resume'))
    meta = dict(old.get('meta') or {}, updated=tracker.today_chicago().isoformat())
    write_resume(r, meta)
    reason, goal = text(req.get('reason')), text(req.get('goal_id'))
    changes = [text(x) for x in (req.get('changes') or []) if text(x)]
    resume_history((f'{goal} ' if goal else '') + (reason or '手動修改') + ('：' + '；'.join(changes) if changes else ''))
    return dict(path=RESUME.relative_to(ROOT).as_posix())


def find_browser():
    import shutil
    env = os.environ
    for base, rel in (('ProgramFiles(x86)', r'Microsoft\Edge\Application\msedge.exe'), ('ProgramFiles', r'Microsoft\Edge\Application\msedge.exe'),
                      ('LOCALAPPDATA', r'Microsoft\Edge\Application\msedge.exe'), ('ProgramFiles', r'Google\Chrome\Application\chrome.exe'),
                      ('ProgramFiles(x86)', r'Google\Chrome\Application\chrome.exe'), ('LOCALAPPDATA', r'Google\Chrome\Application\chrome.exe')):
        if env.get(base) and Path(env[base], rel).exists():
            return str(Path(env[base], rel))
    for n in ('msedge', 'microsoft-edge', 'google-chrome', 'chromium', 'chrome'):
        if shutil.which(n):
            return shutil.which(n)
    return None


def resume_export(req):
    import tempfile
    html = req.get('html') or ''
    if '<html' not in html:
        raise ValueError('沒有可匯出的履歷頁面')
    browser = find_browser()
    if not browser:
        raise ValueError('找不到 Microsoft Edge 或 Chrome，無法輸出 PDF')
    out = RESUME_DIR/'exports'
    out.mkdir(parents=True, exist_ok=True)
    pdf = out/f"Resume_{tracker.today_chicago().isoformat()}.pdf"
    keep_file(pdf)
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp, 'resume.html')
        page.write_bytes(html.encode('utf-8'))
        tmp_pdf = Path(tmp, 'resume.pdf')
        flags = 0x08000000 if os.name == 'nt' else 0
        subprocess.run([browser, '--headless=new', '--disable-gpu', '--no-first-run', '--no-default-browser-check',
                        '--no-pdf-header-footer', '--print-to-pdf-no-header', f'--user-data-dir={Path(tmp, "profile")}',
                        f'--print-to-pdf={tmp_pdf}', page.as_uri()], capture_output=True, timeout=90, creationflags=flags)
        if not tmp_pdf.exists() or tmp_pdf.stat().st_size < 500:
            raise ValueError('瀏覽器沒有產生 PDF')
        data = tmp_pdf.read_bytes()
        pdf.write_bytes(data)
    import re
    pages = len(re.findall(rb'/Type\s*/Page(?!s)', data))
    resume_history(f'匯出 PDF {pdf.relative_to(ROOT).as_posix()}（{pages} 頁）')
    return dict(pdf=pdf.relative_to(ROOT).as_posix(), abs=str(pdf), pages=pages)


def git_commit(req, result):
    """Commit everything in the folder after a successful write. Returns (sha, error)."""
    flags = 0x08000000 if os.name == 'nt' else 0  # CREATE_NO_WINDOW: no console flash on Windows

    def git(*args, check=True):
        r = subprocess.run(['git', '-C', str(ROOT), *args], capture_output=True, text=True,
                           encoding='utf-8', errors='replace', timeout=30, creationflags=flags)
        if check and r.returncode:
            raise RuntimeError((r.stderr or r.stdout).strip().splitlines()[-1] if (r.stderr or r.stdout).strip() else f'git {args[0]} failed')
        return r

    try:
        if git('rev-parse', '--is-inside-work-tree', check=False).returncode:
            return None, None  # not a git repo: nothing to commit
        git('add', '-A')
        if git('diff', '--cached', '--quiet', check=False).returncode == 0:
            return None, None
        ident = []
        if git('config', 'user.email', check=False).returncode:
            ident = ['-c', 'user.name=PERSONAL_OS', '-c', 'user.email=personal-os@localhost']
        keys = [req.get(k) for k in ('habit_id', 'task_id', 'id', 'goal_id', 'kind', 'status', 'level', 'name')]
        keys += [result.get(k) for k in ('activity_id', 'log_id', 'task_id')]
        seen = []
        for k in keys:
            if isinstance(k, str) and k and k not in seen:
                seen.append(k)
        msg = 'app: ' + ' '.join([req.get('action') or 'unknown'] + seen)
        r = subprocess.run(['git', '-C', str(ROOT), *ident, 'commit', '-q', '-m', msg], capture_output=True,
                           text=True, encoding='utf-8', errors='replace', timeout=30, creationflags=flags)
        if r.returncode:
            raise RuntimeError((r.stderr or r.stdout).strip() or 'git commit failed')
        return git('rev-parse', '--short', 'HEAD').stdout.strip(), None
    except Exception as e:  # git missing, lock held, etc.
        return None, str(e)


def main():
    req = json.loads(sys.stdin.buffer.read().decode('utf-8-sig'))
    backups = {p: p.read_bytes() for p in (ACTS, OBS, TASKS, GOALS, NORTH_STARS, CHANGES, HABITS, HABIT_LOG)}
    try:
        action = req.get('action')
        if action == 'log_activity':
            result = log_activity(req)
        elif action == 'complete_task':
            result = complete_task(req)
        elif action == 'finish_task':
            result = finish_task(req)
        elif action == 'add_task':
            result = add_task(req)
        elif action == 'set_habits':
            result = set_habits(req)
        elif action == 'set_habit_chat':
            result = set_habit_chat(req)
        elif action == 'set_priority':
            result = set_priority(req)
        elif action == 'set_status':
            result = set_status(req)
        elif action == 'log_habit':
            result = log_habit(req)
        elif action == 'save_pack':
            result = save_pack(req)
        elif action == 'set_difficulty':
            result = set_difficulty(req)
        elif action == 'update_activity':
            result = update_activity(req)
        elif action == 'delete_activity':
            result = delete_activity(req)
        elif action == 'update_habit_log':
            result = update_habit_log(req)
        elif action == 'delete_habit_log':
            result = delete_habit_log(req)
        elif action == 'resume_init':
            result = resume_init(req)
        elif action == 'resume_update':
            result = resume_update(req)
        elif action == 'resume_export':
            result = resume_export(req)
        elif action == 'save_checklist':
            # The app writes 05_Execution/Checklist_Progress.json itself (fast ticks), then calls this
            # a few seconds later so the ticks get validated and committed like every other change.
            json.loads((ROOT/'05_Execution/Checklist_Progress.json').read_text(encoding='utf-8-sig'))
            result = {}
        elif action == 'refresh':
            result = {}
        else:
            raise ValueError('未知動作')
        tracker.load(ROOT)
        import plan_execution
        plan_execution.plan(ROOT, 'daily', 'low', tracker.today_chicago())
    except Exception as e:
        for p, b in backups.items():
            p.write_bytes(b)
        for p, b in reversed(PACK_BACKUP):
            if b is None:
                p.unlink(missing_ok=True)
            else:
                p.write_bytes(b)
        out = dict(ok=False, error=str(e))
    else:
        as_of = tracker.today_chicago().isoformat()
        data = tracker.load(ROOT)
        for path, content in tracker.render(ROOT, data, as_of).items():
            (ROOT/path).parent.mkdir(parents=True, exist_ok=True)
            (ROOT/path).write_text(content, encoding='utf-8')
        tables = export_snapshot.build(ROOT, as_of)
        folder = ROOT/export_snapshot.OUT
        folder.mkdir(parents=True, exist_ok=True)
        for name, rows in tables.items():
            (folder/f'{name}.json').write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding='utf-8')
        out = dict(ok=True, as_of=as_of, **result)
        sha, err = git_commit(req, result)
        if sha:
            out['commit'] = sha
        if err:
            out['commit_error'] = err
    sys.stdout.buffer.write(json.dumps(out, ensure_ascii=False).encode('utf-8'))


if __name__ == '__main__':
    main()

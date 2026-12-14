"""Build reviewable daily/weekly/monthly plans from the current task backlog."""
import argparse
from datetime import date, timedelta
from pathlib import Path
import json
import calendar
import refresh_trackers as tracker

ROOT=tracker.ROOT
SETTINGS=Path('90_System/Execution_Settings.json')
TASKS=Path('05_Execution/Task_Backlog.json')

def as_list(value):
    """Steps and done criteria are checklists (lists); older backlogs used one string."""
    return [str(x) for x in value] if isinstance(value,list) else [str(value)] if value else []

def checklist(items):
    return ['- [ ] '+tracker.cell(x) for x in as_list(items)]

def period_bounds(day,period):
    if period=='daily':return day,day
    if period=='weekly':
        start=day-timedelta(days=day.weekday())
        return start,start+timedelta(days=6)
    return day.replace(day=1),day.replace(day=calendar.monthrange(day.year,day.month)[1])

def plan(root,period,effort,day,minutes=None,days=None,focus=None):
    settings=json.loads((root/SETTINGS).read_text(encoding='utf-8'))
    tasks=json.loads((root/TASKS).read_text(encoding='utf-8'))
    goals,_,_,_,configs=tracker.load(root)
    agents={c['area_id']:(Path(c['path']).parent.parent/'AGENTS.md').as_posix() for c in configs}
    gmap={g['goal_id']:g for g in goals}
    ids=tracker.unique(tasks,'task_id')
    for task in tasks:
        if task['goal_id'] not in gmap or task['area_id'] not in gmap[task['goal_id']]['area_ids'].split(';'):
            raise ValueError('Task目標或領域關聯無效')
        if task['status'] not in ('Planned','Active','On_Hold','Completed','Cancelled'):
            raise ValueError('Task狀態無效')
        if not set(task['depends_on'])<=set(ids):raise ValueError('Task前置ID不存在')
        for variant in task['variants'].values():
            if variant['minutes']<=0:raise ValueError('Task預估時間須為正數')
    visiting=set();visited=set()
    def visit(tid):
        if tid in visiting:raise ValueError('Task前置關係循環')
        if tid in visited:return
        visiting.add(tid)
        for dep in ids[tid]['depends_on']:visit(dep)
        visiting.remove(tid);visited.add(tid)
    for tid in ids:visit(tid)
    if effort not in settings['efforts']:raise ValueError('未知effort')
    profile=settings['efforts'][effort]
    start,end=period_bounds(day,period)
    remaining_days=(end-day).days+1
    default_days=1 if period=='daily' else settings['suggested_active_days'][period]
    active_days=min(default_days,remaining_days) if days is None else days
    if active_days<1 or active_days>remaining_days or (period=='daily' and active_days!=1):
        raise ValueError('可用天數須介於1與期間剩餘日數之間')
    budget=profile['suggested_minutes_per_day']*active_days if minutes is None else minutes
    if budget<0:raise ValueError('可用分鐘不可為負')
    focus_ids=set(focus or [])
    if focus_ids-set(tracker.read_north_stars(root)):raise ValueError('未知North Star focus')
    completed={t['task_id'] for t in tasks if t['status']=='Completed'}
    selected=[];used=0;selected_ids=set();skipped=[]
    def priority_key(task):
        # Goal priority is a user-set score: higher first; TBD or blank after every score; ties keep backlog order.
        try:return -float(gmap[task['goal_id']].get('priority',''))
        except ValueError:return float('inf')
    # A prerequisite may belong to a lower-priority goal than the task that needs it.
    # Retry tasks waiting on a prerequisite after each pass, so a weekly or monthly plan
    # can schedule both in the same period (prerequisite first).
    pending=[t for t in sorted(tasks,key=priority_key) if t['status'] in ('Planned','Active')]
    reasons={}
    progress=True
    while progress:
        progress=False;waiting=[]
        for task in pending:
            g=gmap[task['goal_id']]
            if g['status']!='Approved' or (focus_ids and not focus_ids.intersection(g['north_star_ids'].split(';'))):continue
            variant=task['variants'][profile['variant']]
            allowed=completed if period=='daily' else completed|selected_ids
            if not set(task['depends_on'])<=allowed:
                reasons[task['task_id']]='等待前置成果';waiting.append(task);continue
            if len(selected)>=profile['max_tasks_per_day']*active_days or used+variant['minutes']>budget:
                reasons[task['task_id']]='超出本次容量';continue
            reasons.pop(task['task_id'],None)
            selected.append((task,variant));selected_ids.add(task['task_id']);used+=variant['minutes'];progress=True
        pending=waiting
    skipped=[tid+'：'+why for tid,why in reasons.items()]
    lines=[f'# {period.title()} Plan', '',f'- 日期：{day.isoformat()}',f'- 期間：{start} 至 {end}（只安排今日起的剩餘容量）',f'- effort：{effort}',f'- 可用天數：{active_days}'+('（建議值，可修改）' if days is None and period!='daily' else ''),f'- 總時間上限：{budget}分鐘'+('（建議值，未視為你的時間承諾）' if minutes is None else '（本次指定）'),f'- 已安排：{used}分鐘；保留未安排：{budget-used}分鐘',f'- focus：{", ".join(focus or []) or "未指定；依目標priority排序（分數高者優先，未設定排最後），同分依待辦順序"}', '- 計畫狀態：Draft；不更動任務完成狀態與實績。', '', '## 本期安排','', '| Task | 內容 | 分鐘 | 完成條件 | 前置 |','|---|---|---|---|---|']
    for task,v in selected:
        lines.append('| '+' | '.join(tracker.cell(str(x)) for x in [task['task_id'],v['action'],v['minutes'],'；'.join(as_list(v['done'])),'、'.join(task['depends_on']) or '無'])+' |')
    if not selected:lines+=['','目前沒有符合條件且放得進容量的任務；補足前置、加入下一步或調整時間，勿自動增加工作量。']
    lines+=['','## 執行材料','']
    for task,v in selected:
        agent_path=agents[task['area_id']]
        if not (root/agent_path).is_file():raise ValueError('缺少領域AGENTS.md: '+agent_path)
        lines += [f"### {task['task_id']} {task['title']}",f"目標：{task['goal_id']}；領域：{task['area_id']}",f"主責指令：[領域Agent](../../{agent_path})；分配時間：{v['minutes']}分鐘。先讀指令再產生內容，未啟動背景agent。",'', '步驟：']+checklist(v['steps'])+['', '完成條件：']+checklist(v['done'])+['', '產出位置：'+task['deliverable'],'']
    lines+=['## 調整與回寫','','- 更換effort或時間後重跑即可取得新草稿。原計畫保留，不自動覆寫。','- 月計畫先看成果與順序，週計畫選本週任務，日計畫再確認實際時間；三者引用同一Task ID，不加總成三倍工作量。','- 週／月中的前置任務必須完成後才能開始後續任務；日計畫僅選前置已完成的事項。','- 完成後在Task_Backlog.json更新狀態及證據，再將真實活動與測量寫入中央資料。產生計畫不代表完成。','- 提高effort只提高可選容量及準備深度；不自動提高身體訓練負荷。','','## 本次未納入','']+['- '+s for s in skipped]
    return '\n'.join(lines)+'\n',selected

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('period',choices=['daily','weekly','monthly'])
    p.add_argument('--effort',required=True,choices=['low','medium','high','mad max'])
    p.add_argument('--date',default=tracker.today_chicago().isoformat())
    p.add_argument('--minutes',type=int,help='整個本期剩餘的總分鐘上限，不是每日分鐘')
    p.add_argument('--days',type=int,help='本期剩餘可用天數')
    p.add_argument('--focus',nargs='+')
    args=p.parse_args()
    day=date.fromisoformat(args.date)
    content,_=plan(ROOT,args.period,args.effort,day,args.minutes,args.days,args.focus)
    folder=ROOT/'05_Execution'/args.period.title();folder.mkdir(parents=True,exist_ok=True)
    stem=f'{day.isoformat()}_{args.effort.replace(" ","_")}'
    dest=folder/(stem+'.md');n=2
    while dest.exists():dest=folder/f'{stem}_v{n}.md';n+=1
    with dest.open('x',encoding='utf-8') as f:f.write(content)
    print(dest)

if __name__=='__main__':main()

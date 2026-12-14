"""Export read-only JSON tables of the canonical data for the web dashboard (stdlib only).

Usage (repo root):
    python -B 90_System/Scripts/export_snapshot.py [--as-of YYYY-MM-DD]

Writes 00_Dashboard/web_snapshot/*.json, one flat table per file. Derived view
only: never edit by hand and never record actuals there. Unknown values stay
null (shown as TBD on the page), never 0. Refresh the web page by uploading
these files again.
"""
import argparse
import json
from datetime import date
from pathlib import Path

import refresh_trackers as tracker
import plan_execution as planner

ROOT = tracker.ROOT
OUT = Path('00_Dashboard/web_snapshot')
TASKS = Path('05_Execution/Task_Backlog.json')
SETTINGS = Path('90_System/Execution_Settings.json')


def num(value):
    return tracker.number(value) if value != '' else None


def build(root, as_of):
    north_stars = tracker.read_north_stars(root)
    goals, metrics, activities, observations, config = tracker.load(root)
    gmap = {g['goal_id']: g for g in goals}
    area = {c['area_id']: dict(domain=c['domain'], category=Path(c['path']).parts[1]) for c in config}
    tasks = json.loads((root/TASKS).read_text(encoding='utf-8'))
    settings = json.loads((root/SETTINGS).read_text(encoding='utf-8'))
    acts = [a for a in activities if a['date'] <= as_of]

    metric_rows = []
    for m in metrics:
        goal = gmap[m['goal_id']]
        actual, valid = tracker.calculate(m, observations, as_of)
        metric_rows.append(dict(
            metric_id=m['metric_id'], goal_id=m['goal_id'],
            domain=area[goal['area_ids'].split(';')[0]]['domain'],
            name=m['name'], dimension=m['dimension'], metric_type=m['metric_type'], unit=m['unit'],
            baseline=num(m['baseline']), target=num(m['target']), candidate_target=num(m['candidate_target']),
            goal_status=goal['status'], status=m['status'], actual=actual, observations=len(valid),
            progress=tracker.progress(m, goal, actual), attainment=tracker.attainment(m, goal, actual)))

    def minutes_for(area_id):
        vals = [num(a['duration_min']) for a in acts if area_id in a['domain_ids'].split(';')]
        return sum(v for v in vals if v is not None) if vals else None

    goal_rows = []
    for g in goals:
        aid = g['area_ids'].split(';')[0]
        ms = [m for m in metric_rows if m['goal_id'] == g['goal_id']]
        goal_rows.append(dict(
            goal_id=g['goal_id'], title=g['title'], north_star_id=g['north_star_ids'].split(';')[0],
            area_id=aid, domain=area[aid]['domain'], category=area[aid]['category'], status=g['status'],
            deadline=g['deadline'] or None, acceptance_criteria=g['acceptance_criteria'],
            priority=num(g.get('priority', '')) if g.get('priority', '') not in ('', 'TBD') else None,
            metrics_approved=sum(m['status'] == 'Approved' for m in ms),
            metrics_proposed=sum(m['status'] == 'Proposed' for m in ms),
            tasks_open=sum(t['goal_id'] == g['goal_id'] and t['status'] in ('Planned', 'Active') for t in tasks),
            activity_minutes=minutes_for(aid)))

    ns_rows = []
    for nid, ns in north_stars.items():
        gs = [g for g in goal_rows if g['north_star_id'] == nid]
        ns_rows.append(dict(north_star_id=nid, title=ns['title'], status=ns['status'],
                            criteria='\n'.join(ns['criteria']), criteria_count=len(ns['criteria']),
                            goals_total=len(gs), goals_approved=sum(g['status'] == 'Approved' for g in gs),
                            goals_completed=sum(g['status'] == 'Completed' for g in gs)))

    activity_rows = [dict(activity_id=a['activity_id'], date=a['date'], area_ids=a['domain_ids'],
                          activity=a['activity'], duration_min=num(a['duration_min']),
                          start_time=a.get('start_time') or '',
                          has_evidence=bool(a['evidence'])) for a in acts]

    task_rows = []
    for t in tasks:
        row = dict(task_id=t['task_id'], title=t['title'], goal_id=t['goal_id'], area_id=t['area_id'],
                   domain=area[t['area_id']]['domain'], status=t['status'],
                   depends_on='、'.join(t['depends_on']), deliverable=t['deliverable'],
                   has_evidence=bool(t.get('evidence')))
        task_rows.append(row)

    plan_rows = []
    agents = {c['area_id']: (Path(c['path']).parent.parent/'AGENTS.md').as_posix() for c in config}
    tmap = {t['task_id']: t for t in tasks}
    for effort, profile in settings['efforts'].items():
        _, selected = planner.plan(root, 'daily', effort, date.fromisoformat(as_of))
        for i, (t, v) in enumerate(selected, 1):
            plan_rows.append(dict(key=f"{effort}|{t['task_id']}", effort=effort, order=i, task_id=t['task_id'],
                                  title=t['title'], domain=area[t['area_id']]['domain'], minutes=v['minutes'],
                                  steps=planner.as_list(v['steps']), done=planner.as_list(v['done']),
                                  deliverable=t['deliverable'], agent=agents.get(t['area_id']),
                                  budget_min=profile['suggested_minutes_per_day']))

    durations = [r['duration_min'] for r in activity_rows if r['duration_min'] is not None]
    summary = [dict(as_of=as_of, north_stars=len(ns_rows),
                    goals=len(goal_rows), goals_approved=sum(g['status'] == 'Approved' for g in goal_rows),
                    goals_completed=sum(g['status'] == 'Completed' for g in goal_rows),
                    metrics=len(metric_rows), metrics_approved=sum(m['status'] == 'Approved' for m in metric_rows),
                    metrics_with_actual=sum(m['actual'] is not None for m in metric_rows if m['status'] == 'Approved'),
                    activities=len(activity_rows),
                    hours=round(sum(durations) / 60, 1) if durations else None,
                    tasks_open=sum(t['status'] in ('Planned', 'Active') for t in task_rows),
                    tasks_done=sum(t['status'] == 'Completed' for t in task_rows))]

    hpath = root/'05_Execution/Habits.json'
    habit_rows = []
    if hpath.exists():
        for h in json.loads(hpath.read_text(encoding='utf-8')):
            g = gmap.get(h['goal_id'], {})
            habit_rows.append(dict(habit_id=h['habit_id'], title=h['title'], goal_id=h['goal_id'], area_id=h['area_id'],
                                   domain=area.get(h['area_id'], {}).get('domain'), goal_status=g.get('status'),
                                   north_star_id=g.get('north_star_ids', '').split(';')[0], status=h['status'],
                                   recommended=h.get('recommended', False), days=h['days'], minutes=h['minutes'],
                                   minimum_minutes=h['minimum_minutes'], quantity=h['quantity'], unit=h['unit'],
                                   content=h['content'], difficulty_levels=h['difficulty']['levels'],
                                   difficulty=h['difficulty']['current'], difficulty_rule=h['difficulty']['rule'],
                                   chat_id=h.get('chat_id')))

    return {'habits': habit_rows, 'summary': summary, 'north_stars': ns_rows, 'goals': goal_rows, 'metrics': metric_rows,
            'activities': activity_rows, 'tasks': task_rows, 'daily_plans': plan_rows}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--as-of', default=tracker.today_chicago().isoformat())
    args = p.parse_args()
    date.fromisoformat(args.as_of)
    tables = build(ROOT, args.as_of)
    folder = ROOT/OUT
    folder.mkdir(parents=True, exist_ok=True)
    for name, rows in tables.items():
        (folder/f'{name}.json').write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f"Exported as of {args.as_of}: " + ', '.join(f'{k} {len(v)}' for k, v in tables.items())
          + f" -> {OUT.as_posix()}/")


if __name__ == '__main__':
    main()

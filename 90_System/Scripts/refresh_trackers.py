"""Validate canonical tracker CSVs and regenerate Markdown views (stdlib only)."""
from pathlib import Path
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
import argparse
import csv
import json
import math
import os
import re

ROOT = Path(__file__).resolve().parents[2]
DB = Path('90_System/02_Databases')
GOALS = Path('02_Strategy/2027/Learning_Goals/Goals.csv')
NORTH_STARS = Path('02_Strategy/2027/North_Star_Goals/North_Star_Goals.md')

def read_north_stars(root):
    text = (root/NORTH_STARS).read_text(encoding='utf-8')
    result = {}
    for match in re.finditer(r'^## (NS-\d+) ([^\n]+)\n(.*?)(?=^## |\Z)', text, re.M | re.S):
        nid, title, body = match.groups()
        status = re.search(r'^- status: (Proposed|Approved|Completed|Retired)\s*$', body, re.M)
        criteria = re.findall(r'^  - (.+)', body, re.M)
        if nid in result or status is None or not criteria:
            raise ValueError(f'North Star格式無效: {nid}')
        result[nid] = dict(title=title, status=status[1], criteria=criteria)
    if not result:
        raise ValueError('找不到North Star定義')
    return result

def number(value):
    if value == '':
        return None
    result = float(value)
    if not math.isfinite(result):
        raise ValueError('數值必須有限')
    return result

def today_chicago():
    """Today's date on this computer (name kept for compatibility).
    Set PERSONAL_OS_TZ (e.g. Asia/Taipei) to pin a time zone."""
    tz = os.environ.get('PERSONAL_OS_TZ')
    if tz:
        try:
            return datetime.now(ZoneInfo(tz)).date()
        except ZoneInfoNotFoundError:
            pass
    return datetime.now().date()

def read_csv(root, path, required):
    with (root/path).open(encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        missing = set(required) - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f'{path}: 缺欄位 {sorted(missing)}')
        rows = list(reader)
    for row in rows:
        if None in row or any(v is None for v in row.values()):
            raise ValueError(f'{path}: CSV欄數不符')
    return rows

def unique(rows, key):
    result = {}
    for row in rows:
        if not row[key] or row[key] in result:
            raise ValueError(f'{key}空白或重複: {row[key]}')
        result[row[key]] = row
    return result

def load(root):
    north_stars = read_north_stars(root)
    goals = read_csv(root, GOALS, ['goal_id','title','north_star_ids','area_ids','status','acceptance_criteria','deadline'])
    metrics = read_csv(root, DB/'Metrics.csv', ['metric_id','goal_id','name','dimension','indicator','metric_type','unit','baseline','candidate_target','target','status','aggregation','period_start','period_end','measurement_method'])
    activities = read_csv(root, DB/'Activities.csv', ['activity_id','date','domain_ids','activity','duration_min','evidence'])
    observations = read_csv(root, DB/'Metric_Observations.csv', ['observation_id','metric_id','activity_id','date','value','numerator','denominator','entity_id','evidence','verified'])
    config = json.loads((root/DB/'Tracker_Config.json').read_text(encoding='utf-8'))
    gmap = unique(goals,'goal_id'); mmap = unique(metrics,'metric_id'); amap = unique(activities,'activity_id')
    unique(observations,'observation_id'); unique(config,'domain'); unique(config,'area_id'); unique(config,'path')
    areas = {c['area_id'] for c in config}
    for c in config:
        if c['goal_id'] not in gmap or c['area_id'] not in gmap[c['goal_id']]['area_ids'].split(';'):
            raise ValueError('Tracker與Goal關聯無效')
        if c['north_star_id'] not in gmap[c['goal_id']]['north_star_ids'].split(';'):
            raise ValueError('Tracker與Goal的North Star不一致')
        dest = (root/c['path']).resolve()
        if root.resolve() not in dest.parents or not c['path'].startswith('03_Areas/') or dest.name != 'Dashboard.md':
            raise ValueError('Tracker輸出路徑無效')
    for g in goals:
        if not set(g['north_star_ids'].split(';')) <= set(north_stars):
            raise ValueError('Goal引用不存在的North Star')
        if g['status'] not in ('Proposed','Approved','Completed','Retired'):
            raise ValueError(f"Goal狀態無效: {g['goal_id']}")
        if g['deadline']:
            date.fromisoformat(g['deadline'])
    types = {'Cumulative':'SUM','Higher':'LATEST','Lower':'LATEST','Binary':'LATEST','Competency':'LATEST','Ratio':'RATIO_OF_SUMS','Financial':'LATEST'}
    for m in metrics:
        if m['goal_id'] not in gmap or m['metric_type'] not in types:
            raise ValueError(f"指標關聯或類型無效: {m['metric_id']}")
        allowed = {'RATIO_OF_SUMS','RATIO_LATEST'} if m['metric_type']=='Ratio' else {types[m['metric_type']]}
        if m['aggregation'] not in allowed or m['status'] not in ('Proposed','Approved','Retired'):
            raise ValueError(f"指標設定無效: {m['metric_id']}")
        if date.fromisoformat(m['period_start']) > date.fromisoformat(m['period_end']):
            raise ValueError('指標期間反轉')
        b,t = number(m['baseline']),number(m['target'])
        number(m['candidate_target'])
        if t is not None:
            if m['metric_type']=='Cumulative' and t <= 0:
                raise ValueError('累積目標須大於零')
            if m['metric_type']=='Binary' and t != 1:
                raise ValueError('Binary目標須為1')
            if m['metric_type']=='Competency' and (t not in (1,2,3,4,5)):
                raise ValueError('能力目標須為L1–L5')
            if b is not None and ((m['metric_type']=='Higher' and t<=b) or (m['metric_type']=='Lower' and t>=b)):
                raise ValueError('目標與基準方向不符')
    for a in activities:
        date.fromisoformat(a['date'])
        if not set(a['domain_ids'].split(';')) <= areas:
            raise ValueError('活動領域ID無效')
        minutes = number(a['duration_min'])
        if minutes is not None and minutes < 0:
            raise ValueError('活動時間不可為負')
    seen = set()
    for o in observations:
        date.fromisoformat(o['date'])
        if o['metric_id'] not in mmap or o['activity_id'] not in amap:
            raise ValueError(f"觀測關聯無效: {o['observation_id']}")
        if o['verified'] not in ('true','false'):
            raise ValueError('verified必須為true或false')
        if o['verified']=='true' and not o['evidence']:
            raise ValueError('已驗證觀測缺少證據')
        if not o['entity_id']:
            raise ValueError('觀測缺少entity_id')
        key = (o['metric_id'],o['entity_id'])
        if key in seen:
            raise ValueError('同指標同entity重複觀測')
        seen.add(key)
        kind = mmap[o['metric_id']]['metric_type']
        v,n,d = number(o['value']),number(o['numerator']),number(o['denominator'])
        if kind == 'Ratio':
            if v is not None or (n is None)!=(d is None) or (n is not None and (n<0 or d<0)):
                raise ValueError('比率需成對非負分子分母，value留空')
            if o['verified']=='true' and n is None:
                raise ValueError('已驗證比率缺少數值')
        else:
            if n is not None or d is not None:
                raise ValueError('非Ratio請填value')
            if o['verified']=='true' and v is None:
                raise ValueError('已驗證觀測缺少value')
            if v is not None and ((kind=='Binary' and v not in (0,1)) or (kind=='Competency' and v not in (1,2,3,4,5)) or (kind=='Cumulative' and v<0)):
                raise ValueError('觀測數值範圍無效')
        if kind=='Financial' and 'TBD' in mmap[o['metric_id']]['unit']:
            raise ValueError('請先確認財務指標幣別')
    return goals,metrics,activities,observations,config

def calculate(metric, observations, as_of):
    valid = [o for o in observations if o['metric_id']==metric['metric_id'] and o['verified']=='true' and metric['period_start']<=o['date']<=min(metric['period_end'],as_of)]
    valid.sort(key=lambda o:(o['date'],o['observation_id']))
    if not valid:
        return None, []
    if metric['aggregation'] in ('RATIO_OF_SUMS','RATIO_LATEST'):
        if metric['aggregation']=='RATIO_LATEST':
            valid=valid[-1:]
        denominator = sum(float(o['denominator']) for o in valid)
        return (sum(float(o['numerator']) for o in valid)/denominator if denominator else None), valid
    values = [float(o['value']) for o in valid]
    return (sum(values) if metric['aggregation']=='SUM' else values[-1]),valid

def progress(metric, goal, actual):
    if actual is None or goal['status'] not in ('Approved','Completed') or metric['status']!='Approved':
        return None
    target,baseline = number(metric['target']),number(metric['baseline'])
    if target is None:
        return None
    kind = metric['metric_type']
    if kind in ('Cumulative','Binary'):
        return actual/target
    if baseline is not None and kind in ('Higher','Lower'):
        return (actual-baseline)/(target-baseline)
    return None

def attainment(metric, goal, actual):
    """A numeric threshold is distinct from baseline improvement or full goal acceptance."""
    if metric['status']=='Retired':
        return '已停用'
    if goal['status'] not in ('Approved','Completed') or metric['status']!='Approved':
        return '候選／輔助'
    target=number(metric['target'])
    if actual is None or target is None:
        return 'TBD'
    passed = actual<=target if metric['metric_type']=='Lower' else actual>=target
    return '數值達標，仍須核對品質與證據' if passed else '數值未達標'

def cell(value):
    return str(value).replace('|','\\|').replace('\n',' ').replace('\r',' ')

def fmt(value):
    return 'TBD' if value is None or value=='' else f'{value:g}' if isinstance(value,(int,float)) else cell(value)

def link(root, page, target, label):
    return f'[{cell(label)}]({Path(os.path.relpath(root/target,(root/page).parent)).as_posix()})'

def render(root, data, as_of):
    north_stars=read_north_stars(root)
    goals,metrics,activities,observations,config = data
    gmap = {g['goal_id']:g for g in goals}
    result = {m['metric_id']:calculate(m,observations,as_of) for m in metrics}
    outputs = {}
    def header(title):
        return f'# {title}\n\n截止日：{as_of}。由中央資料產生，請勿手動修改此檢視。\n\n'
    def kpi_rows(selected):
        text = '| 指標ID／名稱 | 狀態 | 基準 | 候選目標 | 正式目標 | 實績 | 單位 | 改善／累積進度 | 數值檢核 |\n|---|---|---|---|---|---|---|---|---|\n'
        for m in selected:
            actual,_ = result[m['metric_id']]
            p = progress(m,gmap[m['goal_id']],actual)
            text += '| '+' | '.join([cell(m['metric_id']+' '+m['name']),m['status'],fmt(m['baseline']),fmt(m['candidate_target']),fmt(m['target']),fmt(actual),cell(m['unit']),'TBD' if p is None else f'{p:.1%}',attainment(m,gmap[m['goal_id']],actual)])+' |\n'
        return text
    master = Path('00_Dashboard/Master_Goal_Tracker.md')
    text = header('2027 Master Goal Tracker')+'候選目標與實績分開顯示；未核准或缺資料時不評分。不同指標不平均成總分。\n\n'
    text += link(root,master,'90_System/Tracker_Guide.md','使用指南')+'\n\n| Goal | 領域 | 策略狀態 | 有實績指標／總指標 | Tracker |\n|---|---|---|---|---|\n'
    for c in config:
        g = gmap[c['goal_id']]; ms = [m for m in metrics if m['goal_id']==g['goal_id'] and m['status']!='Retired']
        text += f"| {g['goal_id']} | {c['domain']} | {g['status']} | {sum(result[m['metric_id']][0] is not None for m in ms)} / {len(ms)} | {link(root,master,c['path'],'開啟')} |\n"
        p = Path(c['path'])
        body = header(c['domain']+' Tracker')+f"- area_id: {c['area_id']}\n- goal_id: {g['goal_id']}\n- north_star_id: {c['north_star_id']}\n- status: {g['status']}\n\n## 目標\n\n{g['title']}\n\n"
        body += f"驗收條件：{g['acceptance_criteria']}\n\n"
        body += link(root,p,GOALS,'目標正式來源')+' · '+link(root,p,DB/'Metrics.csv','指標與基準正式來源')+'\n\n## 正式 KPI\n\n'+kpi_rows([m for m in ms if m['status']=='Approved'])
        body += '\n## 候選／輔助指標（不自動安排每日配額）\n\n'+kpi_rows([m for m in ms if m['status']=='Proposed'])
        body += '\n## 測量與證據\n\n'
        for m in ms:
            _,obs = result[m['metric_id']]
            body += f"- **{m['metric_id']} {m['name']}**（{m['indicator']}）：{m['measurement_method']}。觀測："+('、'.join(o['observation_id'] for o in obs) if obs else 'TBD')+'\n'
            for o in obs:
                body += f"  - {o['observation_id']}：{cell(o['evidence'])}\n"
        acts = [a for a in activities if c['area_id'] in a['domain_ids'].split(';') and '2027-01-01'<=a['date']<=min('2027-12-31',as_of)]
        body += '\n## 活動\n\n| 日期 | 活動ID | 內容 | 分鐘 |\n|---|---|---|---|\n'
        for a in acts:
            body += '| '+' | '.join(cell(a[k]) or 'TBD' for k in ('date','activity_id','activity','duration_min'))+' |\n'
        if not acts:
            body += '\n尚無活動紀錄。\n'
        body += '\n## 能力與檢討\n\n能力依測驗或作品評估，未知時維持TBD。'+link(root,p,'90_System/03_Taxonomy/Metric_Definitions.md','能力量尺')+'；'+link(root,p,'09_Reviews/README.md','績效檢討')+'。\n\n## 資料來源\n\n'+link(root,p,DB/'Activities.csv','活動')+' · '+link(root,p,DB/'Metric_Observations.csv','觀測與證據')+' · '+link(root,p,master,'返回總覽')+'\n'
        outputs[p]=body
    outputs[master]=text
    overview = Path('00_Dashboard/Learning_Overview.md')
    outputs[overview]=header('2027 Learning Overview')+'依領域查看投入、成果與能力。\n\n'+''.join(f"- {c['area_id']} {link(root,overview,c['path'],c['domain'])} → {c['north_star_id']}\n" for c in config)
    ns_page = Path('00_Dashboard/North_Star_Tracker.md')
    ns = header('2027 North Star Tracker')+link(root,ns_page,NORTH_STARS,'North Star正式定義')+'\n\n策略核准不等於成果完成；驗收依成功條件與Review證據判定。\n\n| North Star | 策略狀態 | 關聯領域 | 成果驗收 |\n|---|---|---|---|\n'
    for nid,n in north_stars.items():
        ns += '| '+nid+' | '+n['status']+' | '+', '.join(link(root,ns_page,c['path'],c['domain']) for c in config if c['north_star_id']==nid)+' | TBD，尚待證據 |\n'
    for nid,n in north_stars.items():
        ns += f"\n## {nid} {n['title']}\n\n"+'\n'.join('- '+criterion for criterion in n['criteria'])+'\n'
    outputs[ns_page]=ns
    executive = Path('00_Dashboard/Executive_Dashboard.md')
    current = [a for a in activities if '2027-01-01'<=a['date']<=min('2027-12-31',as_of)]
    minutes = [number(a['duration_min']) for a in current]
    known = [n for n in minutes if n is not None]
    outputs[executive]=header('2027 Personal OS Performance Center')+f"- 領域：{len(config)}\n- 目標：{len(goals)}（Approved：{sum(g['status']=='Approved' for g in goals)}）\n- 指標：{len(metrics)}（Approved：{sum(m['status']=='Approved' for m in metrics)}；Proposed：{sum(m['status']=='Proposed' for m in metrics)}；Retired：{sum(m['status']=='Retired' for m in metrics)}）\n- 期間內活動：{len(current)}筆\n- 已記錄投入：{fmt(sum(known)/60 if known else None)}小時；缺時長活動：{sum(n is None for n in minutes)}筆\n\n"+'\n'.join('- '+link(root,executive,p,label) for p,label in [('05_Execution/README.md','動態每日／每週／每月安排'),(master,'Master Goal Tracker'),(ns_page,'North Star Tracker'),(overview,'Learning Overview'),('90_System/Tracker_Guide.md','使用指南')])+'\n\n缺少實績時TBD不代表0；目前不計算綜合分數。\n'
    return outputs

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--as-of',default=today_chicago().isoformat())
    parser.add_argument('--check',action='store_true')
    args=parser.parse_args()
    date.fromisoformat(args.as_of)
    data=load(ROOT)
    outputs=render(ROOT,data,args.as_of)
    if not args.check:
        for path,content in outputs.items():
            dest=ROOT/path
            dest.parent.mkdir(parents=True,exist_ok=True)
            dest.write_text(content,encoding='utf-8')
    print(f'Validated {len(data[0])} goals, {len(data[1])} metrics, {len(data[2])} activities, {len(data[3])} observations. '+('Check only.' if args.check else f'Refreshed {len(outputs)} dashboards.'))

if __name__=='__main__':
    main()

#!/usr/bin/env python3
"""Generate self-hosted LeetCode SVGs for fool-of-zero's profile README."""
import json, os, urllib.request, datetime, html, math

USERNAME = os.getenv('LEETCODE_USERNAME', 'fool-of-zero')
API = 'https://leetcode.com/graphql/'
QUERY = '''query userProfile($username: String!) {
 matchedUser(username: $username) {
  username
  profile { ranking }
  submitStats { acSubmissionNum { difficulty count submissions } }
  userCalendar(year: 2026) { activeYears streak totalActiveDays submissionCalendar }
 }
}'''
# Pull rolling calendar via year-specific calendars, then use the last 365 days.
def fetch():
    def request(year):
        payload = json.dumps({'query': QUERY, 'variables': {'username': USERNAME, 'year': year}}).encode()
        req = urllib.request.Request(API, payload, headers={
            'Content-Type':'application/json', 'User-Agent':'Mozilla/5.0 (compatible; README-Stats/1.0)',
            'Referer':f'https://leetcode.com/{USERNAME}/'
        })
        with urllib.request.urlopen(req, timeout=30) as response:
            return json.load(response)
    now_year=datetime.datetime.now(datetime.timezone.utc).year
    data=request(now_year)
    user=data.get('data',{}).get('matchedUser')
    if not user: raise RuntimeError(f'LeetCode profile not found: {USERNAME}; API response: {data.get("errors", [])}')
    stats={x['difficulty']:int(x['count']) for x in user['submitStats']['acSubmissionNum']}
    rank=int(user['profile'].get('ranking') or 0)
    calendars={}
    for year in (now_year-1,now_year):
        year_data=data if year==now_year else request(year)
        year_user=year_data.get('data',{}).get('matchedUser')
        if year_user:
            calendars.update(json.loads(year_user['userCalendar']['submissionCalendar'] or '{}'))
    return stats,rank,calendars

# GitHub README assets use an intentionally restrained terminal palette.
BG = '#0d1117'; PANEL = '#111820'; BORDER = '#30363d'; TEXT = '#c9d1d9'; MUTED = '#8b949e'; GREEN = '#39d353'; GREEN2 = '#26a641'; GREEN3 = '#006d32'; GREEN4 = '#0e4429'; ZERO = '#161b22'

def svg_text(x,y,text,size=13,color=TEXT,weight='400',anchor='start'):
    return f'<text x="{x}" y="{y}" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{anchor}">{html.escape(str(text))}</text>'

def write_stats(stats, rank):
    total = sum(stats.get(d,0) for d in ('Easy','Medium','Hard'))
    width, height = 900, 180
    chunks=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
      f'<rect width="100%" height="100%" rx="8" fill="{BG}"/>',
      f'<rect x="1" y="1" width="898" height="178" rx="8" fill="none" stroke="{BORDER}"/>',
      svg_text(24,30,'LEETCODE / PROFILE DATA',12,GREEN,'700'), svg_text(876,30,USERNAME,12,MUTED,'400','end'),
      f'<line x1="24" y1="43" x2="876" y2="43" stroke="{BORDER}"/>']
    # Four equal tiles
    tiles=[('SOLVED',total,TEXT),('EASY',stats.get('Easy',0),'#00b8a3'),('MEDIUM',stats.get('Medium',0),'#ffc01e'),('HARD',stats.get('Hard',0),'#ff375f')]
    tilew=205
    for i,(label,val,color) in enumerate(tiles):
        x=24+i*218
        chunks += [f'<rect x="{x}" y="58" width="{tilew}" height="96" rx="5" fill="{PANEL}" stroke="{BORDER}"/>',
                   svg_text(x+16,81,label,11,MUTED,'600'),svg_text(x+16,125,f'{val:,}',29,color,'700')]
    chunks += [svg_text(24,169,f'GLOBAL RANK  #{rank:,}' if rank else 'GLOBAL RANK  N/A',10,MUTED),
               svg_text(876,169,'SOURCE: LEETCODE GRAPHQL  ·  AUTO-UPDATED',10,MUTED,'400','end'),'</svg>']
    open('assets/leetcode-stats.svg','w',encoding='utf8').write('\n'.join(chunks))

def write_heatmap(calendar):
    # Convert timestamp counts to last 365 UTC dates. Calendar dates align Sunday-first.
    today=datetime.datetime.now(datetime.timezone.utc).date()
    start=today-datetime.timedelta(days=364)
    # Align to Sunday for GitHub-like columns; include leading padding but 365 actual days.
    start -= datetime.timedelta(days=(start.weekday()+1)%7)
    cells=[]; d=start
    while d<=today:
        ts=int(datetime.datetime.combine(d,datetime.time(),tzinfo=datetime.timezone.utc).timestamp())
        count=int(calendar.get(str(ts),0))
        cells.append((d,count)); d+=datetime.timedelta(days=1)
    maxc=max((n for _,n in cells),default=0)
    def shade(n):
        if n<=0:return ZERO
        if maxc<=1:return GREEN
        frac=n/maxc
        if frac<.25:return GREEN4
        if frac<.5:return GREEN3
        if frac<.75:return GREEN2
        return GREEN
    # grid 53 columns, 7 rows, gap 3, 10px cells; layout width 900
    x0=26;y0=48;cell=10;gap=3;step=cell+gap
    weeks=math.ceil(len(cells)/7)
    width=900;height=145
    total=sum(n for _,n in cells);active=sum(1 for _,n in cells if n)
    chunks=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
      f'<rect width="100%" height="100%" rx="8" fill="{BG}"/>',
      f'<rect x="1" y="1" width="898" height="143" rx="8" fill="none" stroke="{BORDER}"/>',
      svg_text(24,25,'SUBMISSION ACTIVITY / LAST 365 DAYS',12,GREEN,'700'),
      svg_text(876,25,f'{total:,} SUBMISSIONS  ·  {active} ACTIVE DAYS',11,MUTED,'400','end')]
    # month labels positioned by the first cell of each month
    for idx,(date,n) in enumerate(cells):
        col=idx//7; row=idx%7
        x=x0+col*step;y=y0+row*step
        chunks.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="2" fill="{shade(n)}"><title>{date.isoformat()}: {n} submissions</title></rect>')
        if date.day==1:
            chunks.append(svg_text(x,y0-8,date.strftime('%b').upper(),9,MUTED))
    # compact legend
    ly=127; lx=740
    chunks.append(svg_text(lx,ly,'LESS',9,MUTED))
    for i,c in enumerate([ZERO,GREEN4,GREEN3,GREEN2,GREEN]):
        chunks.append(f'<rect x="{lx+34+i*13}" y="{ly-9}" width="10" height="10" rx="2" fill="{c}"/>')
    chunks.append(svg_text(lx+104,ly,'MORE',9,MUTED))
    chunks.append('</svg>')
    open('assets/leetcode-heatmap.svg','w',encoding='utf8').write('\n'.join(chunks))

if __name__=='__main__':
    stats,rank,calendar=fetch()
    write_stats(stats,rank)
    write_heatmap(calendar)
    print(f'Generated SVGs for {USERNAME}: {stats}, rank={rank}')

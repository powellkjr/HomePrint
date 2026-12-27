from datetime import date, timedelta
from .engine import evaluate
from .recipients import enabled
from .missions import resolve,definitions
from .templates import preview
from .diagnostics import view as diagnostic_view

def daily_events(events,d):
    if not isinstance(events,list):raise ValueError('Calendar events must be a list')
    return [e for e in events if (str(e.get('start',''))[:10]<=d.isoformat()<str(e.get('end',''))[:10] if e.get('all_day') and e.get('end') else str(e.get('start',''))[:10]==d.isoformat())]

def generate(config,day,events,missions=None,recipients=None):
    d=date.fromisoformat(day) if isinstance(day,str) else day
    daily=daily_events(events,d)
    return [evaluate(config,d,r,daily,m) for m in (list(definitions(config)) if missions is None else missions) for r in config['recipients'] if enabled(config,r) and (recipients is None or r in recipients)]

def simulate(config,rid,day='',events=None,today=None,source='Calendar test data only'):
    events=events or []
    rule=next(r for r in config['rules'] if r['id']==rid)
    ids=rule.get('recipients') or []
    recipients=[r for r in config['recipients'] if enabled(config,r) and (not ids or r in ids or any(r in config.get('groups',{}).get(g,[]) for g in ids))]
    missions=resolve(config,rule.get('missions'))
    start=date.fromisoformat(day) if day else today or date.today()
    first=[]
    for i in range(1 if day else 90):
        d=start+timedelta(days=i)
        docs=generate(config,d,events,missions,recipients)
        if i==0:first=docs
        matched=any(any(t['rule']==rid for t in m['trace']) for m in docs)
        if matched or day:
            return {'message':d.strftime('%A, %B %d, %Y')+(' · Rule matches' if matched else ' · Rule does not match')+' · '+source,'html':''.join(preview(m,config,rid) for m in docs),'documents':docs,'diagnostics_html':diagnostic_view(docs,config)}
    return {'message':'No matching date in the next 90 days. Rule may be disabled, have no enabled recipients or missions, or require calendar events. Source: '+source+'.','html':'','documents':[],'diagnostics_html':diagnostic_view(first,config)}

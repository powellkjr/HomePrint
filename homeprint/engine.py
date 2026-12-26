from datetime import date, datetime, timedelta

def evaluate(config, day, recipient, events):
    day=date.fromisoformat(day) if isinstance(day,str) else day
    groups=config.get('groups',{}); rules={r['id']:r for r in config['rules']}; out=[]; trace=[]; seen=set()
    def applies(ids): return not ids or recipient in ids or any(recipient in groups.get(i,[]) for i in ids)
    def match(c,e):
        if not c:return True
        if 'all' in c:return all(match(x,e) for x in c['all'])
        if 'any' in c:return any(match(x,e) for x in c['any'])
        if 'not' in c:return not match(c['not'],e)
        t=c['type']
        if t=='always':return True
        if t=='weekday':return day.weekday() in c['days']
        if t=='date':return day.isoformat()==c['date']
        if t=='range':return c['start']<=day.isoformat()<=c['end']
        if t=='calendar':return bool(e and c['contains'].casefold() in e['title'].casefold())
        if t=='calendar_absent':return not any(c['contains'].casefold() in x['title'].casefold() for x in events)
        raise ValueError('Unknown condition '+t)
    def run(r,e,stack):
        rid=r['id']; key=(rid,e.get('id') if e else None)
        if rid in stack:raise ValueError('Circular rule: '+rid)
        if key in seen:return
        if not r.get('enabled',True) or not applies(r.get('recipients')) or not match(r.get('condition'),e):return
        seen.add(key); trace.append({'rule':rid,'event':key[1]})
        for item in r.get('outputs',[]):
            x=dict(item); x['source']=rid
            if 'offset_minutes' in x:
                if not e or not e.get('start') or len(e['start'])<=10:raise ValueError('Timed event required for '+rid)
                x['ready_by']=(datetime.fromisoformat(e['start'])+timedelta(minutes=x.pop('offset_minutes'))).strftime('%H:%M')
            if x.get('type')=='event' and e:x['time']=e.get('start','')[11:16]
            out.append(x)
        for link in r.get('trigger_rules',[]):run(rules[link],e,stack+[rid])
    events=[e for e in events if not e.get('cancelled') and applies(e.get('recipients'))]
    for r in rules.values():
        if r.get('activation','automatic')!='linked_only':
            for e in [None]+events:run(r,e,[])
    # Non-event outputs are merged by stable key; events retain occurrence identity.
    merged={}; result=[]
    for x in out:
        k=x.get('deduplication_key') or (x.get('type','task'),x['text'],x.get('time'))
        if k in merged:
            old=merged[k]; times=[t for t in [old.get('ready_by'),x.get('ready_by')] if t]
            if times:old['ready_by']=min(times)
        else:merged[k]=x;result.append(x)
    return {'title':'Morning Mission','recipient':recipient,'date':day.isoformat(),'items':result,'trace':trace}

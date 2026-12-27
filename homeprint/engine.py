from datetime import date
from .missions import resolve, definitions
from .equipment import outputs as equipment_outputs
from .overrides import active
from .timing import calendar_clock, event_timing, plus_minutes, serialize, sort_key, clock

def evaluate(config, day, recipient, events, mission="morning"):
    day=date.fromisoformat(day) if isinstance(day,str) else day
    groups=config.get('groups',{}); rules={r['id']:r for r in config['rules']}
    out=[]; trace=[]; seen=set(); diagnostic={rid:[] for rid in rules}
    def applies(ids):return not ids or recipient in ids or any(recipient in groups.get(i,[]) for i in ids)
    events=[e for e in events if not e.get('cancelled') and applies(e.get('recipients'))]
    contexts=[None]+list(enumerate(events))
    overrides=active(config,day,recipient,mission)
    def match(c,ctx):
        e=ctx[1] if ctx is not None else None
        if not c:return True
        if 'all' in c:return all(match(x,ctx) for x in c['all'])
        if 'any' in c:return any(match(x,ctx) for x in c['any'])
        # Negation is a day-level exclusion: unrelated events cannot make NOT(calendar) true.
        if 'not' in c:return not any(match(c['not'],x) for x in contexts)
        t=c['type']
        if t=='always':return True
        if t=='weekday':return day.weekday() in c['days']
        if t=='date':return day.isoformat()==c['date']
        if t=='range':return c['start']<=day.isoformat()<=c['end']
        if t=='calendar':return bool(e and c['contains'].casefold() in e.get('title','').casefold())
        if t=='calendar_absent':return not any(c['contains'].casefold() in x.get('title','').casefold() for x in events)
        raise ValueError('Unknown condition '+t)
    def note(rid,status,reason):
        msg={'status':status,'reason':reason}
        if msg not in diagnostic[rid]:diagnostic[rid].append(msg)
    def blocked(r):
        if not r.get('enabled',True):return 'Disabled'
        if not applies(r.get('recipients')):return 'Recipient not assigned'
        if mission not in resolve(config,r.get('missions')):return 'Mission not assigned'
        for o in overrides:
            if o['kind']=='skip' and (not o.get('rule') or o['rule']==r['id']):return 'Skipped by override'+(': '+o['reason'] if o.get('reason') else '')
        return None
    def run(r,ctx,stack):
        rid=r['id']
        if rid in stack:raise ValueError('Circular rule: '+rid)
        reason=blocked(r)
        if reason:note(rid,'skipped',reason);return
        if not match(r.get('condition'),ctx):note(rid,'skipped','Conditions did not match');return
        e=ctx[1] if ctx is not None else None
        key=(rid,ctx[0] if ctx is not None else None)
        if key in seen:
            if stack:note(rid,'matched','Also triggered by '+rules[stack[-1]].get('name',stack[-1]))
            return
        seen.add(key)
        why=('Triggered by '+rules[stack[-1]].get('name',stack[-1])) if stack else 'Conditions matched'
        if e:why+=' · '+e.get('title','Calendar event')
        note(rid,'matched',why)
        trace.append({'rule':rid,'event':e.get('id') if e else None,'parent':stack[-1] if stack else None})
        for item in list(r.get('outputs',[]))+equipment_outputs(config,r):
            x=dict(item);x['source']=rid;x['sources']=[rid];x['trigger_chain']=list(stack)
            start=calendar_clock(e,'start')
            if x.get('type')=='event':
                start=event_timing(x,e,day)
                if e is not None:x['occurrence']=ctx[0]
                if x.get('time_source')=='calendar' and e is None:
                    note(rid,'warning','No matched calendar event for '+x['text'])
            valid=True
            for field,offset in [('ready_by','offset_minutes'),('start_by','start_offset_minutes')]:
                if offset in x:
                    if start is None:
                        note(rid,'warning','Skipped output "'+x['text']+'": no timed event for '+field);valid=False;break
                    x[field]=serialize(plus_minutes(start,x.pop(offset)),day)
            if not valid:continue
            if x.get('type')=='event':
                mode=x.get('departure_mode','fixed' if x.get('leave_by') else 'calculated' if 'travel_minutes' in x else 'none')
                if mode=='calculated':
                    if start is not None:
                        x['leave_by']=serialize(plus_minutes(start,-x['travel_minutes']),day)
                    else:
                        note(rid,'warning','No timed event for calculated departure: '+x['text'])
                elif mode=='none':x.pop('leave_by',None)
                if x.get('leave_by') and x.get('ready_by'):
                    ready,leave=clock(x['ready_by'],day),clock(x['leave_by'],day)
                    if ready and leave and ready.replace(tzinfo=None)>leave.replace(tzinfo=None):
                        note(rid,'warning','Ready by is later than Leave by: '+x['text'])
            out.append(x)
        for link in r.get('trigger_rules',[]):dispatch(rules[link],ctx,stack+[rid])
    def dispatch(r,ctx,stack):
        rid=r['id'];reason=blocked(r)
        if reason:note(rid,'skipped',reason);return
        if ctx is not None:run(r,ctx,stack);return
        condition=r.get('condition')
        if match(condition,None):
            run(r,None,stack);return
        matching=[x for x in contexts[1:] if match(condition,x)]
        if not matching:note(rid,'skipped','Conditions did not match');return
        for x in matching:run(r,x,stack)
    for r in rules.values():
        if r.get('activation','automatic')!='linked_only':dispatch(r,None,[])
    for rid,r in rules.items():
        if not diagnostic[rid]:
            reason=blocked(r) or 'Waiting for a linked rule'
            note(rid,'skipped',reason)
    for o in overrides:
        if o['kind']=='extra':
            x={'type':'task','text':o['text'],'checkbox':o.get('checkbox',True),'source':'override:'+o['id'],'sources':['override:'+o['id']]}
            for k in ('start_by','ready_by'):
                if o.get(k):x[k]=o[k]
            out.append(x)
    # Match old manual packing lines only when one unique library entry
    # with that name is also present in this mission. No config is rewritten.
    def normalized(text):
        return ' '.join(text.casefold().split())
    catalog={}
    for x in out:
        if x.get('equipment_id'):catalog.setdefault(normalized(x['text']),set()).add(x['equipment_id'])
    for x in out:
        if x.get('type')!='equipment' or x.get('equipment_id'):continue
        label=normalized(x['text']); candidates=set(catalog.get(label,set()))
        for prefix in ('bring ','pack ','grab '):
            if label.startswith(prefix):candidates.update(catalog.get(label[len(prefix):],set()))
        if len(candidates)==1:x['deduplication_key']='equipment:'+next(iter(candidates))
    merged={};result=[]
    for x in out:
        # Equipment library IDs and legacy equipment keys are stable across kits.
        # Repeated calendar events remain separate, even at the same time.
        k=('event',x['text'],x.get('time'),x.get('occurrence')) if x.get('type')=='event' else x.get('deduplication_key') or (x.get('type','task'),x['text'],x.get('time'))
        if k in merged:
            old=merged[k]
            if x.get('equipment_id'):
                old['text']=x['text'];old['equipment_id']=x['equipment_id']
            old['sources']=list(dict.fromkeys(old.get('sources',[])+x.get('sources',[])))
            old['trigger_chain']=list(dict.fromkeys(old.get('trigger_chain',[])+x.get('trigger_chain',[])))
            old['checkbox']=old.get('checkbox',False) or x.get('checkbox',False)
            for field in ('ready_by','start_by','leave_by'):
                times=[t for t in [old.get(field),x.get(field)] if t]
                if times:old[field]=min(times,key=lambda t:t if len(t)>5 else day.isoformat()+' '+t)
        else:merged[k]=x;result.append(x)
    result.sort(key=lambda x:sort_key(x,day))
    details=[{'rule':rid,'name':rules[rid].get('name',rid),'status':'matched' if any(m['status']=='matched' for m in msgs) else 'skipped','messages':msgs} for rid,msgs in diagnostic.items()]
    return {'title':definitions(config)[mission],'mission':mission,'recipient':recipient,'date':day.isoformat(),'items':result,'trace':trace,'diagnostics':details,'overrides':overrides}

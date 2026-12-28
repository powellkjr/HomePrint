import json, copy, html, re
from datetime import date, time
from .recipients import name, field, identifier
from .missions import validate as validate_missions, targets as mission_targets
from .equipment import validate as validate_equipment, targets as equipment_targets, kit_targets
from .overrides import validate as validate_overrides
from .timing import validate_event
from . import icons, locations

def esc(v): return html.escape(str(v),quote=True)
def validate(c):
    rules=c['rules']; ids=[identifier(r['id']) for r in rules]
    if len(ids)!=len(set(ids)): raise ValueError('Duplicate rule ID')
    targets=set(c['recipients'])|set(c.get('groups',{}))
    def cond(x):
        if not x:return
        for k in ('all','any','not'):
            if k in x:
                if k=='not':cond(x[k])
                else:
                    if not isinstance(x[k],list) or not x[k]:raise ValueError('Empty condition group')
                    for y in x[k]:cond(y)
                return
        t=x['type']
        if t=='weekday':
            if not x['days'] or any(type(d)!=int or d not in range(7) for d in x['days']):raise ValueError('Select weekdays')
        elif t=='date':date.fromisoformat(x['date'])
        elif t=='range':
            if date.fromisoformat(x['start'])>date.fromisoformat(x['end']):raise ValueError('Invalid date range')
        elif t in ('calendar','calendar_title','calendar_location','calendar_absent'):
            if not x['contains'].strip():raise ValueError('Calendar search required')
        elif t=='calendar_place':
            if x.get('location_id') not in c.get('locations',{}) or c['locations'][x['location_id']].get('kind','external')!='external':raise ValueError('Choose an external calendar location')
        elif t!='always':raise ValueError('Unknown condition')
    graph={r['id']:r.get('trigger_rules',[]) for r in rules}
    for rid,links in graph.items():
        if not isinstance(links,list) or any(not isinstance(k,str) for k in links):raise ValueError('Invalid linked rules: '+rid)
    def walk(k,stack):
        if k in stack:raise ValueError('Circular rule: '+k)
        if k not in graph:raise ValueError('Unknown linked rule: '+k)
        for j in graph[k]:walk(j,stack+[k])
    for r in rules:
        if set(r.get('recipients') or [])-targets:raise ValueError('Unknown recipient or group')
        if r.get('activation','automatic') not in ('automatic','automatic_or_linked','linked_only'):raise ValueError('Invalid rule activation')
        cond(r.get('condition'))
        action=r.get('calendar_action','enhance')
        if action not in ('enhance','hide','move'):raise ValueError('Unknown calendar action')
        def positive(x):
            if not x or 'not' in x:return False
            return x.get('type') in ('calendar','calendar_title','calendar_location','calendar_place') or any(positive(y) for y in x.get('all',[])) or (bool(x.get('any')) and all(positive(y) for y in x['any']))
        if action!='enhance' and (not positive(r.get('condition')) or r.get('activation')=='linked_only'):
            raise ValueError('Hide or move requires an automatic calendar condition')
        for o in r.get('outputs',[]):
            if not isinstance(o.get('text'),str) or (not o['text'].strip() and not (o.get('type')=='event' and o.get('use_calendar_title'))):raise ValueError('Output text required')
            if o.get('location_id') and o['location_id'] not in c.get('locations',{}):raise ValueError('Unknown output location')
            if o.get('type')=='event':validate_event(o)
            for key,offset in [('ready_by','offset_minutes'),('start_by','start_offset_minutes')]:
                if key in o:time.fromisoformat(o[key])
                if offset in o and type(o[offset])!=int:raise ValueError('Offset must be an integer')
                if key in o and offset in o:raise ValueError('Choose fixed or relative timing')
        walk(r['id'],[])
    return locations.validate(icons.validate(validate_overrides(validate_equipment(validate_missions(c)))))

def change(c,f):
    c=copy.deepcopy(c); r=json.loads(field(f,'rule')); old=field(f,'old'); ids=[x['id'] for x in c['rules']]
    if old:
        if old not in ids or r['id']!=old:raise ValueError('Existing rule ID cannot change')
        c['rules'][ids.index(old)]=r
    else:c['rules'].append(r)
    return validate(c)

def view(c,calendar_mode="test"):
    data=esc(json.dumps({'rules':c['rules'],'locations':[(k,p['name']) for k,p in c.get('locations',{}).items()],'calendarLocations':[(k,p['name']) for k,p in c.get('locations',{}).items() if p.get('kind','external')=='external'],'iconCatalog':[(k,n,icons.uri(c,k)) for k,n in icons.catalog(c)],'missionTargets':mission_targets(c),'equipmentTargets':equipment_targets(c),'kitTargets':kit_targets(c),'equipmentDetails':c.get('equipment',{}),'kits':c.get('equipment_kits',{}),'targets':[(k,name(c,k)) for k in c['recipients']]+[(k,k+' (group)') for k in c.get('groups',{})]}))
    from pathlib import Path
    script=Path(__file__).with_name('rules.js').read_text(encoding='utf-8')
    return '<h2>Visual rule editor</h2><p>Choose a rule or create a new one. Empty recipient selection means everyone.</p><div id="ruledata" data-json="'+data+'"></div><div id="rulelist"></div><button type="button" onclick="edit(-1)">New rule</button><form class="panel" method="post" action="/rule" id="editor" hidden><input type="hidden" name="old"><input type="hidden" name="rule"><div id="fields"></div><button name="op" value="save">Save rule</button><p id="saveerror" class="rule-error" role="alert"></p><h3>Summary</h3><div id="summary"></div><h3>Mission preview</h3><p>Next matching date within 90 days, or choose a date below.</p><label class="control">Preview date (optional)<input type="date" id="previewday"></label><div id="result" aria-live="polite"></div><button type="button" id="previewpdf" disabled>Print to PDF</button></form><details><summary>Advanced configuration JSON</summary><form method="post" action="/config"><textarea name="config" rows="24">'+esc(json.dumps(c,indent=2))+'</textarea><button>Save configuration</button></form></details><script>'+script+'</script>'

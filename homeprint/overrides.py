"""Date-scoped skips and temporary tasks. End dates are inclusive."""
import copy,uuid
from datetime import date,time
from .recipients import esc,field,name
from .missions import targets as mission_targets,resolve

def people(c):return [(r,name(c,r)) for r in c['recipients']]+[(g,g+' (group)') for g in c.get('groups',{})]
def validate(c):
    overrides=c.get('overrides',[])
    if not isinstance(overrides,list):raise ValueError('Overrides must be a list')
    ids=set()
    for o in overrides:
        if not o.get('id') or o['id'] in ids:raise ValueError('Duplicate or missing override ID')
        ids.add(o['id'])
        if date.fromisoformat(o['start'])>date.fromisoformat(o['end']):raise ValueError('End date must be on or after start date')
        if not isinstance(o.get('recipients',[]),list) or set(o.get('recipients',[]))-set(dict(people(c))):raise ValueError('Unknown override recipient')
        if not isinstance(o.get('missions',[]),list):raise ValueError('Invalid override missions')
        resolve(c,o.get('missions',[]))
        if o['kind']=='skip':
            if o.get('rule') and o['rule'] not in {r['id'] for r in c['rules']}:raise ValueError('Unknown override rule')
        elif o['kind']=='extra':
            if not o.get('text','').strip():raise ValueError('Temporary task text required')
            for k in ('start_by','ready_by'):
                if o.get(k):time.fromisoformat(o[k])
        else:raise ValueError('Unknown override kind')
    return c

def active(c,day,recipient,mission):
    d=day.isoformat()
    return [o for o in c.get('overrides',[]) if o['start']<=d<=o['end'] and
        (not o.get('recipients') or recipient in o['recipients'] or any(recipient in c.get('groups',{}).get(g,[]) for g in o['recipients'])) and
        (not o.get('missions') or mission in resolve(c,o['missions']))]

def change(c,f):
    c=copy.deepcopy(c); records=c.setdefault('overrides',[])
    k=field(f,'id')
    if field(f,'op')=='delete':
        c['overrides']=[o for o in records if o['id']!=k];return validate(c)
    if field(f,'op')=='clear_expired':
        c['overrides']=[o for o in records if o['end']>=date.today().isoformat()];return validate(c)
    kind=field(f,'kind')
    o={'id':k or str(uuid.uuid4()),'kind':kind,'start':field(f,'start'),'end':field(f,'end') or field(f,'start'),'recipients':f.get('recipients',[]),'missions':f.get('missions',[]),'reason':field(f,'reason').strip()}
    if kind=='skip':o['rule']=field(f,'rule')
    elif kind=='extra':
        o.update(text=field(f,'text').strip(),checkbox=field(f,'checkbox')=='1')
        for v in ('start_by','ready_by'):
            if field(f,v):o[v]=field(f,v)
    c['overrides']=[x for x in records if x['id']!=o['id']]+[o]
    return validate(c)

def view(c):
    today=date.today().isoformat()
    def form(o):
        kind=o.get('kind','skip');k=o.get('id','')
        def field_html(label,key,value,typ='text',required=False):
            return f'<label class="control">{label}<input type="{typ}" name="{key}" value="{esc(value)}" {"required" if required else ""}></label>'
        def checks(label,key,targets):
            selected=o.get(key,[])
            return '<fieldset><legend>'+label+' (none selected = all)</legend>'+''.join(f'<label class="control"><input type="checkbox" name="{key}" value="{esc(i)}" {"checked" if i in selected else ""}>{esc(n)}</label>' for i,n in targets)+'</fieldset>'
        opts=[('', 'All rules')]+[(r['id'],r.get('name',r['id'])) for r in c['rules']]
        sel=''.join(f'<option value="{esc(i)}" {"selected" if i==o.get("rule","") else ""}>{esc(n)}</option>' for i,n in opts)
        out=f'<form class="panel" method="post" action="/overrides"><input type="hidden" name="id" value="{esc(k)}"><h3>{"Skip rule(s)" if kind=="skip" else "Temporary task"}</h3><input type="hidden" name="kind" value="{kind}">'
        out+=field_html('Start date','start',o.get('start',today),'date',True)+field_html('End date (inclusive)','end',o.get('end',''),'date')
        if kind=='skip':out+='<label class="control">Rule <select name="rule">'+sel+'</select></label>'
        else:
            out+=field_html('Task','text',o.get('text',''),required=True)+f'<label class="control"><input type="checkbox" name="checkbox" value="1" {"checked" if o.get("checkbox",True) else ""}>Printed checkbox</label>'+field_html('Start by','start_by',o.get('start_by',''),'time')+field_html('Ready by','ready_by',o.get('ready_by',''),'time')
        out+=checks('Recipients','recipients',people(c))+checks('Missions','missions',mission_targets(c))+field_html('Reason / note','reason',o.get('reason',''))
        return out+f'<button>{"Save changes" if k else "Add override"}</button></form>'
    out='<h2>Overrides</h2><p>Temporarily skip rules or add a task. Overrides expire automatically after their end date; blank end date means the start date only.</p>'
    for o in sorted(c.get('overrides',[]),key=lambda x:x['start']):
        status='Expired' if o['end']<today else ('Upcoming' if o['start']>today else 'Active')
        out+=f'<details class="panel"><summary>{esc(status)}: {esc(o.get("text") or next((r.get("name",r["id"]) for r in c["rules"] if r["id"]==o.get("rule")),"All rules"))} · {esc(o["start"])} to {esc(o["end"])}</summary>'+form(o)+f'<form method="post" action="/overrides"><input type="hidden" name="id" value="{esc(o["id"])}"><button name="op" value="delete">Remove override</button></form></details>'
    out+='<form method="post" action="/overrides"><button name="op" value="clear_expired">Clear expired overrides</button></form>'
    return out+form({'kind':'skip'})+form({'kind':'extra'})

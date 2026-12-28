"""Shared household rooms, areas and external places."""
import copy, re, uuid
from .recipients import esc, field, identifier
from . import icons

KINDS=('room','area','external')
def validate(c):
    catalog=c.get('locations',{})
    if not isinstance(catalog,dict):raise ValueError('Locations must be an object')
    for key,p in catalog.items():
        identifier(key)
        if not isinstance(p,dict) or not isinstance(p.get('name'),str) or not p['name'].strip():raise ValueError('Location name required')
        if p.get('kind','external') not in KINDS:raise ValueError('Invalid location type')
        if not isinstance(p.get('address',''),str):raise ValueError('Address must be text')
        a=p.get('aliases',[])
        if not isinstance(a,list) or any(not isinstance(x,str) or not x.strip() for x in a):raise ValueError('Aliases must be nonempty text')
        if p.get('parent') and p['parent'] not in catalog:raise ValueError('Unknown parent location')
        icons.validate_ids(c,p.get('icons',[]))
    for key in catalog:
        seen=set(); k=key
        while k:
            if k in seen:raise ValueError('Circular parent locations')
            seen.add(k);k=catalog[k].get('parent')
    gs=c.get('location_groups',{})
    if not isinstance(gs,dict):raise ValueError('Location groups must be an object')
    for key,g in gs.items():
        identifier(key)
        if key in catalog or not isinstance(g,dict) or not isinstance(g.get('name'),str) or not g['name'].strip():raise ValueError('Invalid location group')
        members=g.get('members',[])
        if not isinstance(members,list) or any(not isinstance(m,str) or m not in catalog for m in members):raise ValueError('Unknown location group member')
    return c

def migrate(c):
    c=copy.deepcopy(c); validate(c)
    catalog=c.get('locations',{}); gs=c.setdefault('location_groups',{})
    for key,p in catalog.items():
        members=[k for k,v in catalog.items() if v.get('parent')==key]
        if members:
            gid='legacy_'+key
            while gid in catalog or (gid in gs and gs[gid].get('name')!=p['name']):gid+='_' 
            g=gs.setdefault(gid,{'name':p['name'],'members':[]})
            g['members']=list(dict.fromkeys(g['members']+members))
    for p in catalog.values():p.pop('parent',None)
    return c

def name(c,key):
    return c.get('locations',{}).get(key,{}).get('name',key or '')

def norm(s):
    return ' '.join(re.findall(r'\w+',str(s or '').casefold()))

def match(c,raw):
    """Resolve by longest matching name, address or alias; ties stay unresolved."""
    hay=norm(raw); found=[]
    if not hay:return None
    for key,p in c.get('locations',{}).items():
        if p.get('kind','external')!='external':continue
        terms=[norm(s) for s in [p['name'],p.get('address',''),*p.get('aliases',[])]]
        size=max((len(s) for s in terms if s and (' '+s+' ') in (' '+hay+' ')),default=0)
        if size:found.append((size,key))
    if not found:return None
    best=max(s for s,k in found);keys=[k for s,k in found if s==best]
    return keys[0] if len(keys)==1 else None

def options(c,selected='',exclude=None):
    return '<option value="">None / unassigned</option>'+''.join(f'<option value="{esc(k)}" {"selected" if selected==k else ""}>{esc(name(c,k))}</option>' for k in c.get('locations',{}) if k!=exclude)

def change(c,f):
    c=migrate(c); catalog=c.setdefault('locations',{}); gs=c['location_groups']; k=field(f,'id') or str(uuid.uuid4());identifier(k)
    op=field(f,'op'); target=gs if op in ('group','delete_group') else catalog
    if op in ('delete','delete_group'):
        if k not in target:raise ValueError('Unknown object')
        del target[k]
    elif op=='group':
        if field(f,'id') and k not in gs:raise ValueError('Unknown group')
        gs[k]={'name':field(f,'name').strip(),'members':list(dict.fromkeys(f.get('members',[])))}
    else:
        if field(f,'id') and k not in catalog:raise ValueError('Unknown location')
        catalog[k]={'name':field(f,'name').strip(),'kind':field(f,'kind','external'),'address':field(f,'address').strip(),'aliases':list(dict.fromkeys(x.strip() for x in field(f,'aliases').splitlines() if x.strip())),'icons':f.get('icons',[])}
    from .importer import validate as validate_config
    return validate_config(c)

def view(c,error=''):
    import json
    c=migrate(c)
    out='<h2>Locations</h2><p>Manage rooms, areas and external destinations. Groups can share members.</p>'
    if error:out+='<p class="rule-error">'+esc(error)+'</p>'
    out+='<div class="management-grid" id="location-management">'
    for group in (False,True):
        kind='group' if group else 'location'; records=c.get('location_groups' if group else 'locations',{})
        out+=f'<section data-location-editor="{kind}"><form class="panel" method="post" action="/locations"><h3>New {kind}</h3><input type="hidden" name="id" value=""><input type="hidden" name="op" value="{kind}"><label class="control">Name <input name="name" required></label>'
        if group:
            out+='<fieldset><legend>Members</legend>'+''.join(f'<label class="control"><input type="checkbox" name="members" value="{esc(k)}">{esc(p["name"])}</label>' for k,p in c.get('locations',{}).items())+'</fieldset>'
        else:
            out+='<label class="control">Type <select name="kind">'+''.join(f'<option value="{t}">{t.title()}</option>' for t in KINDS)+'</select></label><div data-external><label class="control">Address <input name="address"></label><label>Calendar aliases<textarea name="aliases" rows="3"></textarea></label></div>'+icons.picker(c,'icons',[])
        out+=f'<button type="submit">Create {kind}</button> <button type="button" data-clear>Clear</button></form><h3>Existing {kind}s</h3><div class="object-list">'
        for k,p in records.items():
            data=esc(json.dumps(dict(p,id=k),ensure_ascii=False)); label=esc(p['name'])
            out+=f'<div class="object-row" data-record="{data}"><strong>{label}</strong>'
            for action,svg in [('View','<path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12Z"/><circle cx="12" cy="12" r="3"/>'),('Edit','<path d="m4 16 12-12 4 4L8 20H4Z"/>'),('Clone','<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V4H4v12h4"/>'),('Delete','<path d="M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7"/>')]:
                out+=f'<button type="button" class="object-action" data-action="{action}" title="{action}" aria-label="{action}"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">{svg}</svg></button>'
            out+='</div><div data-detail hidden></div>'
        out+='</div></section>'
    return out+'</div><details class="panel"><summary>AI tools</summary><a href="/export">Export context</a> · <a href="/ai-prompt">AI instructions</a> · <a href="/quick">Import JSON</a></details><script src="/locations.js"></script>'

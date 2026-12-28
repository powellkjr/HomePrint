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
    c=copy.deepcopy(c); catalog=c.setdefault('locations',{});k=field(f,'id') or str(uuid.uuid4());identifier(k)
    if field(f,'op')=='delete':
        if k not in catalog:raise ValueError('Unknown location')
        del catalog[k] # global validation rejects referenced locations
    else:
        catalog[k]={'name':field(f,'name').strip(),'kind':field(f,'kind','external'),'address':field(f,'address').strip(),'aliases':list(dict.fromkeys(x.strip() for x in field(f,'aliases').splitlines() if x.strip())),'parent':field(f,'parent'),'icons':f.get('icons',[])}
    from .importer import validate as validate_config
    return validate_config(c)

def view(c,error=''):
    out='<h2>Locations</h2><p>Use rooms and areas for tickets. External places match calendar locations by name, address or alias. Enter aliases one per line.</p>'
    if error:out+='<p class="rule-error">'+esc(error)+'</p>'
    for k,p in [*c.get('locations',{}).items(),('',{})]:
        kinds=''.join(f'<option value="{t}" {"selected" if p.get("kind","external")==t else ""}>{t.title()}</option>' for t in KINDS)
        out+=f'<form class="panel" method="post" action="/locations"><h3>{esc(p.get("name","Add location"))}</h3><input type="hidden" name="id" value="{esc(k)}"><label class="control">Name <input name="name" required value="{esc(p.get("name",""))}"></label><label class="control">Type <select name="kind">{kinds}</select></label><label class="control">Address <input name="address" value="{esc(p.get("address",""))}"></label><label>Calendar aliases<textarea name="aliases" rows="3">{esc(chr(10).join(p.get("aliases",[])))}</textarea></label><label class="control">Parent location <select name="parent">{options(c,p.get("parent",""),k)}</select></label>{icons.picker(c,"icons",p.get("icons",[]))}<button>Save location</button></form>'
        if k:out+=f'<form method="post" action="/locations" onsubmit="return confirm(\'Delete location?\')"><input type="hidden" name="id" value="{esc(k)}"><button name="op" value="delete">Delete</button></form>'
    return out

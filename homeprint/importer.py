"""Versioned, non-destructive package import and context export."""
import copy, hashlib, json
from .recipients import identifier, esc, profile
from .layouts import normalize
from .missions import definitions, groups
from .rules import validate as rules_validate
from .tickets import validate as tickets_validate

MAPS=('recipients','groups','missions','mission_groups','mission_group_names','equipment','equipment_kits','icons','locations','location_groups','ticket_groups')
LISTS=('rules','tickets','overrides')
def digest(c,p):
    return hashlib.sha256(json.dumps([c,p],sort_keys=True,ensure_ascii=False).encode()).hexdigest()

def parse(raw):
    def pairs(values):
        result={}
        for k,v in values:
            if k in result:raise ValueError('Duplicate JSON key: '+k)
            result[k]=v
        return result
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in ()).throw(ValueError('Invalid JSON number: '+x)))

def export(c):
    from .locations import migrate
    c=migrate(c)
    p={'schema_version':'1.0','type':'homeprint_package'}
    for k in MAPS+LISTS:
        p[k]=copy.deepcopy(c.get(k,definitions(c) if k=='missions' else groups(c) if k=='mission_groups' else {} if k in MAPS else []))
    return p

def validate(c):
    rs=c['recipients'];gs=c.get('groups',{})
    if not isinstance(rs,dict) or not isinstance(gs,dict):raise ValueError('Recipients and groups must be objects')
    for k,v in rs.items():
        identifier(k)
        if not isinstance(v,(str,dict)):raise ValueError('Invalid recipient: '+k)
        if isinstance(v,dict) and 'layout' in v:normalize(v['layout'])
        v=profile(c,k)
        if not isinstance(v.get('name'),str) or not v['name'].strip():raise ValueError('Recipient name required')
        if 'enabled' in v and type(v['enabled']) is not bool:raise ValueError('Recipient enabled must be boolean')
    for k,m in gs.items():
        identifier(k)
        if k in rs or not isinstance(m,list) or any(x not in rs for x in m):raise ValueError('Invalid recipient group: '+k)
    for r in c['rules']:
        if 'enabled' in r and type(r['enabled']) is not bool:raise ValueError('Rule enabled must be boolean')
        if not isinstance(r.get('recipients',[]),list) or not isinstance(r.get('outputs',[]),list):raise ValueError('Rule recipients and outputs must be lists')
        for o in r.get('outputs',[]):
            if o.get('type','task') not in ('task','event','equipment','instruction'):raise ValueError('Unknown output type')
            if 'checkbox' in o and type(o['checkbox']) is not bool:raise ValueError('Output checkbox must be boolean')
    return tickets_validate(rules_validate(c))

def plan(c,p):
    if not isinstance(p,dict) or p.get('schema_version')!='1.0' or p.get('type')!='homeprint_package':raise ValueError('Expected schema_version 1.0 and type homeprint_package')
    if set(p)-set(MAPS+LISTS+('schema_version','type')):raise ValueError('Unknown package field: '+', '.join(sorted(set(p)-set(MAPS+LISTS+('schema_version','type')))))
    new=copy.deepcopy(c);changes=[]
    for key in MAPS+LISTS:
        if key not in p:continue
        incoming=p[key]
        if key in MAPS:
            if not isinstance(incoming,dict):raise ValueError(key+' must be an object')
            dest=new.setdefault(key,copy.deepcopy(definitions(c) if key=='missions' else groups(c) if key=='mission_groups' else {}))
            records=incoming.items()
        else:
            if not isinstance(incoming,list) or any(not isinstance(v,dict) or 'id' not in v for v in incoming):raise ValueError(key+' must contain objects with explicit IDs')
            dest={v['id']:v for v in new.get(key,[])}
            records=[(v['id'],v) for v in incoming]
            if len({k for k,v in records})!=len(records):raise ValueError('Duplicate IDs in '+key)
        for k,v in records:
            identifier(k)
            old=dest.get(k)
            if key=='tickets' and old is not None:v={**old,**v}
            if key=='tickets' and old!=v:
                from .tickets import stamp
                v=dict(v)
                if old is None:v.setdefault('created_at',stamp())
                v['updated_at']=stamp()
            status='Unchanged' if k in dest and old==v else 'Update' if k in dest else 'Add'
            if status=='Add' and key in ('recipients','missions','equipment','equipment_kits','rules','tickets','locations'):
                def label(x):
                    if isinstance(x,str):return x.strip().casefold()
                    if isinstance(x,dict):return str(x.get('name') or x.get('title') or '').strip().casefold()
                    return ''
                if label(v) and any(label(x)==label(v) for x in dest.values()):status='Add (same name)'
            changes.append((key,k,status,old,v))
            dest[k]=v
        if key in LISTS:new[key]=list(dest.values())
    validate(new)
    return new,changes

def view(raw='',error='',changes=None,token=''):
    out='<h2>Quick Import</h2><p>Paste JSON or choose a local JSON file. Preview before saving. Existing IDs are updated only with explicit approval; omitted records are retained.</p><p><a href="/export">Export current configuration</a> · <a href="/ai-prompt">Download ChatGPT instructions</a></p>'
    if error:out+='<p class="rule-error" role="alert">'+esc(error)+'</p>'
    out+='<form class="panel" method="post" action="/import"><label class="control">JSON file <input type="file" id="json-file" accept=".json,application/json"></label><textarea name="package" id="package" rows="16" required placeholder="Paste HomePrint JSON">'+esc(raw)+'</textarea><button>Preview import</button></form><script>document.getElementById("json-file").onchange=async e=>{let f=e.target.files[0];if(f)document.getElementById("package").value=await f.text();};</script>'
    if changes is not None:
        out+='<h3>Import summary</h3><p>'+', '.join(str(sum(x[2]==s for x in changes))+' '+s.lower() for s in ('Add','Add (same name)','Update','Unchanged'))+'</p>'
        for key,k,status,old,new in changes:
            out+=f'<details class="panel"><summary>{esc(status)}: {esc(key)} / {esc(k)}</summary>'
            if status=='Update':out+='<p>Before</p><pre>'+esc(json.dumps(old,indent=2))+'</pre>'
            out+='<p>After</p><pre>'+esc(json.dumps(new,indent=2))+'</pre></details>'
        if any(x[2]!='Unchanged' for x in changes):
            out+='<form method="post" action="/import-save"><input type="hidden" name="package" value="'+esc(raw)+'"><input type="hidden" name="token" value="'+esc(token)+'">'
            if any(x[2] in ('Update','Add (same name)') for x in changes):out+='<label class="control"><input type="checkbox" name="allow_updates" value="1" required>I approve the listed replacements or same-name additions.</label>'
            out+='<button>Apply import</button></form>'
    return out

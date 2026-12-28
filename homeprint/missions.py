"""Mission definitions and group membership, separate from recipients."""
import copy, html, uuid
from .recipients import field, identifier

DEFAULTS={'morning':'Morning Mission','night':'Night Mission'}
DEFAULT_GROUPS={'day':['morning','night']}

def definitions(c): return c.get('missions',DEFAULTS)
def groups(c): return c.get('mission_groups',DEFAULT_GROUPS)
def resolve(c, ids):
    if ids is None: ids=['morning']
    wanted=set()
    for i in ids:
        if i in definitions(c): wanted.add(i)
        elif i in groups(c): wanted.update(groups(c)[i])
        else: raise ValueError('Unknown mission or group: '+str(i))
    return [i for i in definitions(c) if i in wanted]

def validate(c):
    m,g=definitions(c),groups(c)
    if not isinstance(m,dict) or not isinstance(g,dict) or not m: raise ValueError('Invalid missions')
    for k,v in m.items():
        identifier(k)
        if not isinstance(v,str) or not v.strip():raise ValueError('Mission name required')
    for k, members in g.items():
        identifier(k)
        if k in m or not isinstance(members,list) or not members or any(x not in m for x in members):raise ValueError('Invalid mission group: '+k)
    for r in c['rules']:
        if 'missions' in r and not isinstance(r['missions'],list):raise ValueError('Mission assignments must be a list')
        resolve(c,r.get('missions'))
    return c

def change(c,f,calendar_display=None):
    c=copy.deepcopy(c); m=c.setdefault('missions',copy.deepcopy(DEFAULTS)); g=c.setdefault('mission_groups',copy.deepcopy(DEFAULT_GROUPS))
    labels=c.setdefault('mission_group_names',{'day':'Day'})
    op=field(f,'op'); id=field(f,'id') or str(uuid.uuid4()); title=field(f,'name').strip()
    if op=='delete':
        if id in DEFAULTS or id in DEFAULT_GROUPS:raise ValueError('Built-in missions and groups cannot be deleted')
        if id not in m and id not in g:raise ValueError('Unknown mission or group')
        if any(id in r.get('missions',[]) for r in c.get('rules',[])) or any(id in o.get('missions',[]) for o in c.get('overrides',[])) or any(id in members for members in g.values()) or any(id in p.get('missions',[]) for p in (calendar_display or {}).values()):raise ValueError('Mission is in use. Remove rule, group, override or calendar assignments first.')
        m.pop(id,None);g.pop(id,None);labels.pop(id,None)
        return validate(c)
    if not title:raise ValueError('Name required')
    if op=='mission':
        if id in g:raise ValueError('ID conflict')
        m[id]=title
    elif op=='group':
        if id in m:raise ValueError('ID conflict')
        g[id]=f.get('members',[]);labels[id]=title
    else:raise ValueError('Unknown action')
    return validate(c)

def targets(c):
    return [(k,v) for k,v in definitions(c).items()]+[(k,c.get('mission_group_names',{}).get(k,k.title())+' (group)') for k in groups(c)]

def view(c):
    esc=lambda x:html.escape(str(x),quote=True)
    out='<h2>Missions</h2><p>Assign rules to individual missions or groups. Existing rules default to Morning Mission.</p>'
    for k,v in list(definitions(c).items())+[('', '')]:
        out+=f'<form class="panel" method="post" action="/missions"><input type="hidden" name="op" value="mission"><input type="hidden" name="id" value="{esc(k)}"><label class="control">Mission name <input name="name" required value="{esc(v)}"></label><button>{ "Save mission" if k else "Add mission"}</button></form>'
        if k and k not in DEFAULTS:out+=delete_form(k)
    out+='<h3>Mission groups</h3>'
    for k, members in list(groups(c).items())+[('',[])]:
        n=c.get('mission_group_names',{}).get(k,k.title())
        out+=f'<form class="panel" method="post" action="/missions"><input type="hidden" name="op" value="group"><input type="hidden" name="id" value="{esc(k)}"><label class="control">Group name <input name="name" required value="{esc(n)}"></label>'
        for mid,v in definitions(c).items():
            out+=f'<label class="control"><input type="checkbox" name="members" value="{esc(mid)}" {"checked" if mid in members else ""}>{esc(v)}</label>'
        out+=f'<button>{"Save group" if k else "Add group"}</button></form>'
        if k and k not in DEFAULT_GROUPS:out+=delete_form(k)
    return out


def delete_form(k):
    return '<form method="post" action="/missions" onsubmit="return confirm(\'Delete this mission or group?\')"><input type="hidden" name="op" value="delete"><input type="hidden" name="id" value="'+html.escape(k,quote=True)+'"><button>Delete</button></form>'

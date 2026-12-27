import html, re, json
from . import layouts, icons

def profile(c, rid):
    v=c.get('recipients',{}).get(rid,rid)
    return {'name':v,'enabled':True} if isinstance(v,str) else v

def name(c,rid): return profile(c,rid).get('name',rid)
def enabled(c,rid): return profile(c,rid).get('enabled',True)
def esc(v): return html.escape(str(v),quote=True)
def field(f,k,default=''): return f.get(k,[default])[0]
def identifier(v):
    if not re.fullmatch(r'[A-Za-z0-9_-]+',v): raise ValueError('Use letters, numbers, underscores or hyphens for IDs')
    return v

def change(c,f):
    rs=c['recipients']; gs=c.setdefault('groups',{}); op=field(f,'op'); rid=identifier(field(f,'id'))
    if op=='recipient':
        if rid in gs: raise ValueError('ID already used by a group')
        if field(f,'new')=='1' and rid in rs: raise ValueError('Recipient already exists')
        n=field(f,'name').strip()
        if not n: raise ValueError('Name required')
        old=dict(profile(c,rid)) if rid in rs else {}
        if 'icon_mm' in f:old['layout']=layouts.from_form(f)
        old.update(name=n,nickname=field(f,'nickname').strip(),enabled=field(f,'enabled')=='1'); rs[rid]=old
        for g,m in gs.items():
            if g in f.get('groups',[]):
                if rid not in m:m.append(rid)
            elif rid in m:m.remove(rid)
    elif op=='group':
        if rid in rs: raise ValueError('ID already used by a recipient')
        if field(f,'new')=='1' and rid in gs: raise ValueError('Group already exists')
        members=f.get('members',[])
        if any(x not in rs for x in members): raise ValueError('Unknown recipient')
        gs[rid]=list(dict.fromkeys(members))
    elif op in ('delete_recipient','delete_group'):
        if any(rid in (r.get('recipients') or []) for r in c['rules']): raise ValueError('ID is referenced by a rule; disable the recipient or edit the rule first')
        if op=='delete_recipient':
            if any(rid in m for m in gs.values()): raise ValueError('Remove recipient from groups first')
            del rs[rid]
        else: del gs[rid]
    else: raise ValueError('Unknown operation')
    return c

def view(c):
    rs=c['recipients']; gs=c.get('groups',{})
    def checks(key,values,selected):
        return ''.join(f'<label style="display:inline-block"><input type="checkbox" name="{key}" value="{esc(k)}" {"checked" if k in selected else ""}>{esc(v)}</label> ' for k,v in values)
    def form(op,rid='',new=False):
        return f'<form class="panel" method="post" action="/recipients"><input type="hidden" name="op" value="{op}"><input type="hidden" name="new" value="{int(new)}">'+(f'<label>ID <input name="id" required></label>' if new else f'<input type="hidden" name="id" value="{esc(rid)}"><small>ID: {esc(rid)}</small><br>')
    def delete(op,rid): return f'<form method="post" action="/recipients"><input type="hidden" name="op" value="{op}"><input type="hidden" name="id" value="{esc(rid)}"><button>Delete</button></form>'
    out='<h2>Recipients and groups</h2><p>Changes save directly to configuration. IDs remain stable.</p>'
    for rid in list(rs)+[None]:
        v=profile(c,rid) if rid is not None else {'name':'','enabled':True}
        out+=form('recipient',rid,rid is None)+f'<h3>{esc(v["name"]) if rid is not None else "Add recipient"}</h3><label>Display name <input required name="name" value="{esc(v["name"])}"></label><label>Nickname <input name="nickname" value="{esc(v.get("nickname",""))}"></label><label><input type="checkbox" name="enabled" value="1" {"checked" if v.get("enabled",True) else ""}>Enabled</label><p>Groups: '+checks('groups',[(g,g) for g in gs],[g for g,m in gs.items() if rid in m])+'</p>'+layouts.editor(v.get('layout',{})).replace('<div class="layout-sample"></div>', '<article class="receipt layout-sample"><h2>Morning Mission</h2><p class="receipt-subtitle">Sample preview</p>'+''.join('<div class="receipt-item"><span class="receipt-check"></span><span class="receipt-icons">'+icons.markup(c,k,30,True)+'</span><div>'+label+'</div></div>' for k,label in [('bed','Make your bed'),('toothbrush','Brush your teeth')])+'<div class="receipt-section">Equipment</div><div class="receipt-item sample-equipment"><span class="receipt-check"></span><span class="receipt-icons">'+icons.markup(c,'shirt',30,True)+'</span><div>Bring your shirt</div></div></article>')+'<button>Save recipient</button></form>'
        if rid is not None:out+=delete('delete_recipient',rid)
    out+='<h2>Groups</h2>'
    for g in list(gs)+[None]:
        out+=form('group',g,g is None)+f'<h3>{esc(g) if g is not None else "Add group"}</h3>'+checks('members',[(r,name(c,r)) for r in rs],gs.get(g,[]))+'<button>Save group</button></form>'
        if g is not None:out+=delete('delete_group',g)
    return out+'<script src="/layouts.js"></script><h2>AI context</h2><textarea readonly rows="10">'+esc(json.dumps({'recipients':rs,'groups':gs},indent=2))+'</textarea>'

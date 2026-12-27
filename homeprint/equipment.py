"""Reusable packing items and kits."""
import copy, uuid
from datetime import time
from .recipients import esc,field,identifier
from . import icons

def targets(c):return [(k,v['name']) for k,v in c.get('equipment',{}).items()]
def kit_targets(c):return [(k,v['name']) for k,v in c.get('equipment_kits',{}).items()]

def validate(c):
    items=c.get('equipment',{}); kits=c.get('equipment_kits',{})
    if not isinstance(items,dict) or not isinstance(kits,dict):raise ValueError('Equipment and kits must be objects')
    for k,v in items.items():
        identifier(k)
        if not isinstance(v.get('name'),str) or not v['name'].strip():raise ValueError('Equipment name required')
        if 'checkbox' in v and type(v['checkbox']) is not bool:raise ValueError('Equipment checkbox must be boolean')
    for k,v in kits.items():
        identifier(k)
        if not isinstance(v.get('name'),str) or not v['name'].strip():raise ValueError('Kit name required')
        if not isinstance(v.get('items'),list) or not v['items'] or any(i not in items for i in v['items']):raise ValueError('Select valid equipment for kit')
    for r in c['rules']:
        for key,allowed in [('equipment_ids',items),('kit_ids',kits)]:
            ids=r.get(key,[])
            if not isinstance(ids,list) or any(i not in allowed for i in ids):raise ValueError('Unknown equipment or kit in '+r['id'])
        opts=r.get('equipment_options',{})
        if not isinstance(opts,dict):raise ValueError('Equipment options must be an object')
        assigned=set(r.get('equipment_ids',[]))
        for k in r.get('kit_ids',[]):assigned.update(kits[k]['items'])
        for k,o in opts.items():
            if k not in assigned or not isinstance(o,dict):raise ValueError('Options require assigned equipment')
            if set(o)-{'checkbox','start_by','ready_by','start_offset_minutes','offset_minutes','icons'}:raise ValueError('Unknown equipment option')
            if 'checkbox' in o and type(o['checkbox']) is not bool:raise ValueError('Equipment checkbox must be boolean')
            for field,offset in [('start_by','start_offset_minutes'),('ready_by','offset_minutes')]:
                if field in o:time.fromisoformat(o[field])
                if offset in o and type(o[offset]) is not int:raise ValueError('Equipment offset must be integer')
                if field in o and offset in o:raise ValueError('Choose fixed or relative equipment timing')
    return c

def outputs(c,r):
    items=c.get('equipment',{}); kits=c.get('equipment_kits',{})
    ids=list(r.get('equipment_ids',[]))
    for k in r.get('kit_ids',[]):ids.extend(kits[k]['items'])
    return [{'type':'equipment','text':items[k]['name'],'checkbox':items[k].get('checkbox',True),'deduplication_key':'equipment:'+k,'equipment_id':k,**({'icons':items[k]['icons']} if 'icons' in items[k] else {}),**r.get('equipment_options',{}).get(k,{})} for k in dict.fromkeys(ids)]

def change(c,f):
    c=copy.deepcopy(c); items=c.setdefault('equipment',{});kits=c.setdefault('equipment_kits',{})
    op=field(f,'op'); k=field(f,'id') or str(uuid.uuid4()); n=field(f,'name').strip()
    if op=='delete_item':
        if any(k in v['items'] for v in kits.values()) or any(k in r.get('equipment_ids',[]) for r in c['rules']):raise ValueError('Equipment is still referenced; remove the assignment first')
        del items[k]
    elif op=='delete_kit':
        if any(k in r.get('kit_ids',[]) for r in c['rules']):raise ValueError('Kit is still referenced by a rule')
        del kits[k]
    else:
        if not n:raise ValueError('Name required')
        if op=='item':
            items[k]={'name':n,'checkbox':field(f,'checkbox')=='1'}
            if f.get('icons'):items[k]['icons']=icons.validate_ids(c,f['icons'])
        elif op=='kit':kits[k]={'name':n,'items':list(dict.fromkeys(f.get('items',[])))}
        else:raise ValueError('Unknown equipment action')
    return validate(c)

def view(c):
    items=c.get('equipment',{});kits=c.get('equipment_kits',{})
    def form(op,k,n,extra):
        return f'<form class="panel" method="post" action="/equipment"><input type="hidden" name="op" value="{op}"><input type="hidden" name="id" value="{esc(k)}"><label class="control">Name <input name="name" required value="{esc(n)}"></label>{extra}<button>{"Save" if k else "Add"} {op}</button></form>'
    def delete(op,k):
        return f'<form method="post" action="/equipment" onsubmit="return confirm(&quot;Remove this entry?&quot;)"><input type="hidden" name="op" value="delete_{op}"><input type="hidden" name="id" value="{esc(k)}"><button>Delete {op}</button></form>'
    out='<h2>Equipment</h2><p>Define packing items once, then assign them directly or through a kit in the rule editor.</p>'
    for k,v in list(items.items())+[('',{'name':'','checkbox':True})]:
        out+=form('item',k,v['name'],f'<label class="control"><input type="checkbox" name="checkbox" value="1" {"checked" if v.get("checkbox",True) else ""}>Printed checkbox</label>'+icons.picker(c,'icons',v.get('icons',[])))
        if k:out+=delete('item',k)
    out+='<h2>Equipment kits</h2>'
    for k,v in list(kits.items())+[('',{'name':'','items':[]})]:
        checks=''.join(f'<label class="control"><input type="checkbox" name="items" value="{esc(i)}" {"checked" if i in v["items"] else ""}>{esc(n)}</label>' for i,n in targets(c))
        out+=form('kit',k,v['name'],checks or '<p>Add equipment items before creating a kit.</p>')
        if k:out+=delete('kit',k)
    return out

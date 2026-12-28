"""Physical task backlog: no digital status or completion history."""
import copy, hashlib, json, uuid
from .recipients import esc, field, identifier
from . import icons

def validate(c):
    records=c.get('tickets',[])
    if not isinstance(records,list):raise ValueError('Tickets must be a list')
    ids=set()
    for t in records:
        k=identifier(t['id'])
        if k in ids:raise ValueError('Duplicate ticket ID')
        ids.add(k)
        if not isinstance(t.get('title'),str) or not t['title'].strip() or len(t['title'])>160:raise ValueError('Ticket title required (160 characters max)')
        if type(t.get('estimate_minutes')) is not int or not 1<=t['estimate_minutes']<=100000:raise ValueError('Estimated effort must be a positive number of minutes')
        if not isinstance(t.get('description',''),str) or len(t.get('description',''))>2000:raise ValueError('Ticket description must be text (2000 characters max)')
        if t.get('recipient') and t['recipient'] not in c['recipients']:raise ValueError('Unknown ticket recipient')
    return c

def get(c,k):
    for t in c.get('tickets',[]):
        if t['id']==k:return t
    raise ValueError('Ticket is no longer in the backlog')

def fingerprint(t):
    return hashlib.sha256(json.dumps(t,sort_keys=True,ensure_ascii=False).encode()).hexdigest()

def change(c,f):
    c=copy.deepcopy(c); k=field(f,'id')
    if k:get(c,k)
    t={'id':k or str(uuid.uuid4()),'title':field(f,'title').strip(),'estimate_minutes':int(field(f,'estimate_minutes')), 'description':field(f,'description').strip(),'recipient':field(f,'recipient')}
    if f.get('icons'):t['icons']=icons.validate_ids(c,f['icons'])
    c['tickets']=[x for x in c.get('tickets',[]) if x['id']!=t['id']]+[t]
    return validate(c)

def remove(c,k,token):
    if fingerprint(get(c,k))!=token:raise ValueError('Ticket was edited; print the current version first')
    c=copy.deepcopy(c);c['tickets']=[t for t in c['tickets'] if t['id']!=k];return c

def effort(minutes):
    h,m=divmod(minutes,60)
    return ' '.join(([str(h)+' hr'] if h else [])+([str(m)+' min'] if m else []))

def document(t):
    rows=[{'text':t['title'],'type':'ticket_title',**({'icons':t['icons']} if 'icons' in t else {})},{'text':'Estimated effort: '+effort(t['estimate_minutes'])}]
    if t.get('description'):rows.append({'text':t['description']})
    return {'title':'TASK TICKET','subtitle':'HP-'+t['id'][:8].upper(), 'recipient':t.get('recipient',''),'items':rows,'atomic':True}

def view(c,editing=None,error=''):
    from .recipients import name
    t=editing or {}
    opts='<option value="">Unassigned</option>'+''.join(f'<option value="{esc(k)}" {"selected" if k==t.get("recipient") else ""}>{esc(name(c,k))}</option>' for k in c['recipients'])
    out='<h2>Tickets</h2><p>Backlog only. Print a task, confirm the physical copy, and move it around on the fridge.</p>'
    out+='<p><a href="/ticket-ai-prompt">Download AI bulk ticket prompt</a> · <a href="/export">Export context</a> · <a href="/quick">Import ticket JSON</a></p>'
    if error:out+='<p class="rule-error" role="alert">'+esc(error)+'</p>'
    out+=f'<form class="panel" method="post" action="/tickets"><h3>{"Edit ticket" if t.get("id") else "New ticket"}</h3><input type="hidden" name="id" value="{esc(t.get("id",""))}"><label class="control">Task <input required maxlength="160" name="title" value="{esc(t.get("title",""))}"></label><label class="control">Estimated effort (minutes) <input required type="number" min="1" max="100000" name="estimate_minutes" value="{esc(t.get("estimate_minutes",60))}"></label><label class="control">Assigned to <select name="recipient">{opts}</select></label><label class="control">Details (optional)<textarea name="description" maxlength="2000" rows="3">{esc(t.get("description",""))}</textarea></label>{icons.picker(c,"icons",t.get("icons",[]))}<button>Save ticket</button></form>'
    out+='<h3>Backlog ('+str(len(c.get('tickets',[])))+')</h3>'
    for t in c.get('tickets',[]):
        k=esc(t['id'])
        out+=f'<div class="panel"><strong>{esc(t["title"])}</strong><p>{esc(effort(t["estimate_minutes"]))} · {esc(name(c,t["recipient"]) if t.get("recipient") else "Unassigned")}</p><p>{esc(t.get("description",""))}</p><div class="action-row"><form method="post" action="/ticket-edit"><input type="hidden" name="id" value="{k}"><button>Edit</button></form><form method="post" action="/ticket-print"><input type="hidden" name="id" value="{k}"><button>Print</button></form></div></div>'
    return out

def print_view(c,t):
    from .templates import preview
    k=esc(t['id']);token=fingerprint(t)
    return '<h2>Print ticket</h2>'+preview(document(t),c)+f'''<p>Download the PDF, print at Actual size (100%), and cut on the dotted lines. Only confirm when the physical ticket is in hand.</p>
    <form id="ticket-download"><input type="hidden" name="id" value="{k}"><input type="hidden" name="token" value="{token}"><button>Download PDF</button></form>
    <p id="ticket-status" role="status"></p>
    <form method="post" action="/ticket-confirm"><input type="hidden" name="id" value="{k}"><input type="hidden" name="token" value="{token}"><button id="confirm-ticket" disabled>Printed successfully — remove from backlog</button></form><p><a href="/tickets">Back to backlog (keep ticket)</a></p>
    <script>document.getElementById('ticket-download').onsubmit=async e=>{{e.preventDefault();const s=document.getElementById('ticket-status'),b=e.target.querySelector('button');b.disabled=true;try{{const r=await fetch('/ticket-pdf',{{method:'POST',body:new URLSearchParams(new FormData(e.target))}});if(!r.ok)throw Error((await r.json()).error);let u=URL.createObjectURL(await r.blob()),a=document.createElement('a');a.href=u;a.download='HomePrint-ticket.pdf';a.click();setTimeout(()=>URL.revokeObjectURL(u),30000);document.getElementById('confirm-ticket').disabled=false;s.textContent='PDF downloaded. Confirm only after printing.';}}catch(err){{s.textContent=err.message;}}finally{{b.disabled=false;}}}};</script>'''

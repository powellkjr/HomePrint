import json, os, html, shutil, threading, tempfile, uuid
from datetime import datetime
from .recipients import name, enabled, change, view
from pathlib import Path
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit
from .engine import evaluate
from .rules import view as rules_view, change as rule_change, validate as validate_rules
from .ui import page
from .version import VERSION
ROOT=Path(os.environ.get('HOMEPRINT_DATA','data')); ROOT.mkdir(exist_ok=True,parents=True)
CONFIG=ROOT/'config.json'
if not CONFIG.exists(): CONFIG.write_text((Path(__file__).resolve().parents[1]/'examples/config.json').read_text(encoding='utf-8'),encoding='utf-8')
def esc(x):return html.escape(str(x))
LOCK=threading.RLock()
def save(c):
    from datetime import timezone
    old=json.loads(CONFIG.read_text(encoding='utf-8'))
    previous={t['id']:t for t in old.get('tickets',[])}
    now=datetime.now(timezone.utc).isoformat()
    for t in c.get('tickets',[]):
        prior=previous.get(t['id'])
        if prior is None:
            t.setdefault('created_at',now);t.setdefault('updated_at',now)
        else:
            if prior.get('created_at'):t['created_at']=prior['created_at']
            if t!=prior:t['updated_at']=now
    backup=ROOT/"backups"; backup.mkdir(exist_ok=True)
    shutil.copy2(CONFIG,backup/(datetime.now().strftime("%Y%m%d-%H%M%S-%f")+"-config.json"))
    with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",dir=ROOT,delete=False) as f:
        json.dump(c,f,indent=2); tmp=Path(f.name)
    try: tmp.replace(CONFIG)
    finally: tmp.unlink(missing_ok=True)
from .templates import preview
from .simulation import simulate, generate
from .missions import view as missions_view, change as missions_change, definitions, resolve, targets
from .pdfprint import make_pdf
from .equipment import view as equipment_view, change as equipment_change
from .overrides import view as overrides_view, change as overrides_change
from .diagnostics import view as diagnostic_view
from . import importer, tickets, icons, locations
from .google_calendar import GoogleCalendar, CalendarError, view as calendar_view
CALENDAR=GoogleCalendar(ROOT)
PENDING_TICKETS=set()
def source_options(default):
    return ''.join('<label class="control"><input type="radio" name="source" value="'+k+'" '+('checked' if default==k else '')+'>'+v+'</label>' for k,v in [('test','Test data'),('live','Live Google Calendar')])
def event_source(f,c,start,end,force=False):
    source=f.get('source',[CALENDAR.mode()])[0]
    if source=='live':
        events=CALENDAR.fetch(c,start,end,force=force)
        return events,'Google Calendar (live; all mapped calendars retrieved successfully)'
    if source!='test':raise ValueError('Choose a calendar source')
    from .calendar_display import fixture
    raw=json.loads(f.get('events',['[]'])[0])
    if not isinstance(raw,list):raise ValueError('Test events must be a list')
    return [fixture(c,e) for e in raw],('Calendar test data only (not live)' if 'source' in f or raw else 'No live calendar connected; routines only')

class Handler(BaseHTTPRequestHandler):
    def local_request(self):
        host=self.headers.get('Host','').lower()
        port=self.server.server_address[1]
        if host not in (f'127.0.0.1:{port}',f'localhost:{port}') and not (port==80 and host in ('127.0.0.1','localhost')):
            self.send_error(403,'Localhost access only');return False
        origin=self.headers.get('Origin')
        if self.command=='POST' and (self.headers.get('Sec-Fetch-Site')=='cross-site' or (origin and origin.lower()!='http://'+host)):
            self.send_error(403,'Cross-site requests are not allowed');return False
        return True
    def page(self,body,status=200):
        b=page(body,self.path).encode('utf-8')
        self.send_response(status); self.send_header('Content-Type','text/html; charset=utf-8'); self.end_headers(); self.wfile.write(b)
    def json_reply(self,body,status=200):
        b=json.dumps(body).encode(); self.send_response(status); self.send_header("Content-Type","application/json"); self.end_headers(); self.wfile.write(b)
    def download(self,body,mime,filename):
        self.send_response(200);self.send_header('Content-Type',mime);self.send_header('Content-Disposition','attachment; filename="'+filename+'"');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
    def do_GET(self):
        if not self.local_request():return
        self.path=urlsplit(self.path).path
        if self.path == '/health':
            self.send_response(200); self.send_header('Content-Type','text/plain'); self.end_headers(); self.wfile.write(('HomePrint '+VERSION).encode())
        elif self.path == '/':
            c=json.loads(CONFIG.read_text(encoding='utf-8'))
            from .preview_page import controls
            self.page(controls(c,CALENDAR.today().isoformat()))
        elif self.path == '/quick':
            self.page(importer.view())
        elif self.path == '/export':
            c=json.loads(CONFIG.read_text(encoding='utf-8'))
            self.download(json.dumps(importer.export(c),indent=2,ensure_ascii=False).encode(),'application/json',f'HomePrint-context-v{VERSION}.json')
        elif self.path == '/ai-prompt':
            self.download((f'<!-- HomePrint v{VERSION} -->\n'+(Path(__file__).resolve().parents[1]/'ai/system_prompt.md').read_text(encoding='utf-8')).encode('utf-8'),'text/markdown; charset=utf-8',f'HomePrint-AI-instructions-v{VERSION}.md')
        elif self.path == '/ticket-ai-prompt':
            self.download((f'<!-- HomePrint v{VERSION} -->\n'+(Path(__file__).resolve().parents[1]/'ai/ticket_prompt.md').read_text(encoding='utf-8')).encode('utf-8'),'text/markdown; charset=utf-8',f'HomePrint-ticket-instructions-v{VERSION}.md')
        elif self.path == '/locations':
            self.page(locations.view(json.loads(CONFIG.read_text(encoding='utf-8'))))
        elif self.path == '/tickets':
            self.page(tickets.view(json.loads(CONFIG.read_text(encoding='utf-8'))))
        elif self.path == '/rules':
            self.page(rules_view(json.loads(CONFIG.read_text(encoding='utf-8')),CALENDAR.mode()))
        elif self.path == '/missions':
            self.page(missions_view(json.loads(CONFIG.read_text(encoding='utf-8'))))
        elif self.path == '/locations.js':
            b=Path(__file__).with_name('locations.js').read_bytes(); self.send_response(200); self.send_header('Content-Type','application/javascript'); self.end_headers(); self.wfile.write(b)
        elif self.path == '/manage.js':
            b=Path(__file__).with_name('manage.js').read_bytes(); self.send_response(200); self.send_header('Content-Type','application/javascript'); self.end_headers(); self.wfile.write(b)
        elif self.path == '/layouts.js':
            b=Path(__file__).with_name('layouts.js').read_bytes(); self.send_response(200); self.send_header('Content-Type','application/javascript'); self.end_headers(); self.wfile.write(b)
        elif self.path == '/recipients':
            self.page(view(json.loads(CONFIG.read_text(encoding='utf-8'))))
        elif self.path == '/settings':
            self.page('<h2>Settings</h2><p>Version '+VERSION+'</p><p>Localhost only. No authentication yet.</p><p>Data directory: '+esc(ROOT.resolve())+'</p>')
        elif self.path == '/icons':
            self.page(icons.view(json.loads(CONFIG.read_text(encoding='utf-8'))))
        elif self.path == '/equipment':
            self.page(equipment_view(json.loads(CONFIG.read_text(encoding='utf-8'))))
        elif self.path == '/overrides':
            self.page(overrides_view(json.loads(CONFIG.read_text(encoding='utf-8'))))
        elif self.path == '/calendars':
            self.page(calendar_view(json.loads(CONFIG.read_text(encoding='utf-8')),CALENDAR))
        elif self.path == '/calendar-setup':
            text=(Path(__file__).resolve().parents[1]/'docs/google-calendar-setup.md').read_text(encoding='utf-8')
            self.page('<h2>Google Calendar setup</h2><p><a href="https://console.cloud.google.com/">Google Cloud Console</a> · <a href="https://developers.google.com/workspace/calendar/api/quickstart/python">Official Google quickstart</a></p><pre style="white-space:pre-wrap">'+esc(text)+'</pre>')
        elif self.path in ('/schedules','/history'):
            self.page('<h2>'+esc(self.path[1:].title())+'</h2><p>Not implemented yet.</p>')
        else: self.page('Not found',404)
    def do_POST(self):
        if not self.local_request():return
        self.path=urlsplit(self.path).path
        try:
            n=int(self.headers.get('Content-Length','0'))
            if n>1000000:raise ValueError('Request too large')
            f=parse_qs(self.rfile.read(n).decode(),keep_blank_values=True)
            with LOCK:
                self.process(f)
        except Exception as e:
            if self.path in ('/rule','/pdf','/ticket-pdf','/preview-fragment','/sprint-preview','/sprint-print'):self.json_reply({'error':str(e)},400)
            elif self.path in ('/import','/import-save') and 'f' in locals():self.page(importer.view(f.get('package',[''])[0],str(e)),400)
            elif self.path=='/calendars':
                self.page(calendar_view(json.loads(CONFIG.read_text(encoding='utf-8')),CALENDAR,error=str(e)),400)
            elif self.path=='/locations':
                self.page(locations.view(json.loads(CONFIG.read_text(encoding='utf-8')),str(e)),400)
            elif self.path=='/generate':
                self.page('<h2>Mission generation stopped</h2><p class="rule-error" role="alert">'+esc(e)+'</p><p>No missions were generated. <a href="/">Back to Preview</a> · <a href="/calendars">Calendar settings</a></p>',400)
            elif self.path.startswith('/ticket'):self.page('<p class="rule-error">'+esc(e)+'</p><a href="/tickets">Back to tickets</a>',400)
            else:self.page('<p>Error: '+esc(e)+'</p>',400)
    def process(self,f):
            c=json.loads(CONFIG.read_text(encoding='utf-8'))
            if self.path in ('/generate','/preview-fragment'):
                day=date.fromisoformat(f['day'][0]);events,source=event_source(f,c,day,day+timedelta(days=1),force=True)
                choice=f.get('mission_choice',[None])[0]
                selected=list(definitions(c)) if choice=='*' else resolve(c,[choice] if choice else f.get('missions',[]))
                person=f.get('recipient',[None])[0]
                people=None if person=='*' else [person] if person else f.get('recipients',[]) if 'recipient_filter' in f else None
                docs=generate(c,f['day'][0],events,selected,people)
                if not docs:raise ValueError('Select at least one mission with an enabled recipient')
                button='<form class="preview-download" method="post" action="/pdf"><input type="hidden" name="documents" value="'+esc(json.dumps(docs))+'"><button>Print to PDF</button></form><p>Print the downloaded PDF at Actual size (100%).</p>'
                body='<p>'+esc(source)+'</p>'+button+'<div class="mission-grid">'+''.join(preview(m,c) for m in docs)+'</div>'+diagnostic_view(docs,c)
                if self.path=='/preview-fragment':self.json_reply({'html':body})
                else:self.page(body)
            elif self.path=='/calendars':
                op=f.get('op',[''])[0]
                if op=='discover':
                    found=CALENDAR.discover();self.page(calendar_view(c,CALENDAR,message=str(len(found))+' calendars found. Select mappings below.'))
                elif op=='save':
                    CALENDAR.save_settings(c,f);self.page(calendar_view(c,CALENDAR,message='Calendar mappings saved.'))
                elif op=='test':
                    start=date.fromisoformat(f['day'][0]);events=CALENDAR.fetch(c,start,start+timedelta(days=7),force=True)
                    self.page(calendar_view(c,CALENDAR,message='All mapped calendars retrieved successfully.',events=events))
                else:raise ValueError('Unknown calendar action')
            elif self.path=='/pdf':
                docs=json.loads(f['documents'][0])
                if not isinstance(docs,list) or not docs or len(docs)>100:raise ValueError('Invalid document selection')
                pdf=make_pdf(docs,c)
                self.send_response(200); self.send_header('Content-Type','application/pdf');self.send_header('Content-Disposition','attachment; filename="HomePrint-missions.pdf"');self.send_header('Content-Length',str(len(pdf)));self.end_headers();self.wfile.write(pdf)
            elif self.path=='/locations':
                save(locations.change(c,f));self.send_response(303);self.send_header('Location','/locations');self.end_headers()
            elif self.path=='/icons':
                save(importer.validate(icons.change(c,f)));self.send_response(303);self.send_header('Location','/icons');self.end_headers()
            elif self.path in ('/equipment','/overrides'):
                updated=equipment_change(c,f) if self.path=='/equipment' else overrides_change(c,f)
                save(validate_rules(updated));self.send_response(303);self.send_header('Location',self.path);self.end_headers()
            elif self.path=='/missions':
                save(importer.validate(missions_change(c,f,CALENDAR.settings().get('display',{}))));self.send_response(303);self.send_header('Location','/missions');self.end_headers()
            elif self.path=='/import':
                raw=f['package'][0];p=importer.parse(raw)
                if isinstance(p,dict) and p.get('type')=='mission':
                    if p.get('schema_version')!='1.0' or not isinstance(p.get('title'),str) or not isinstance(p.get('items'),list) or not isinstance(p.get('recipients'),list):raise ValueError('Invalid one-time mission')
                    if any(not isinstance(x,dict) or not isinstance(x.get('text'),str) or not x['text'].strip() for x in p['items']):raise ValueError('Mission items need text')
                    ids=p['recipients']; known=set(c['recipients'])|set(c.get('groups',{}))
                    if set(ids)-known or any(set(x.get('recipients',[]))-known for x in p['items']):raise ValueError('Unknown recipients')
                    selected=[r for r in c['recipients'] if enabled(c,r) and (r in ids or any(r in c.get('groups',{}).get(g,[]) for g in ids))]
                    if not selected:raise ValueError('No enabled recipients')
                    if not p.get('date'):p['date']=date.today().isoformat()
                    date.fromisoformat(p['date'])
                    docs=[dict(p,recipient=r,items=[x for x in p['items'] if not x.get('recipients') or r in x['recipients'] or any(r in c.get('groups',{}).get(g,[]) for g in x['recipients'])]) for r in selected]
                    button='<form method="post" action="/pdf"><input type="hidden" name="documents" value="'+esc(json.dumps(docs))+'"><button>Print to PDF</button></form>'
                    self.page(importer.view(raw)+'<h3>One-time mission (not saved)</h3>'+button+'<div class="mission-grid">'+''.join(preview(m,c) for m in docs)+'</div>')
                else:
                    new,changes=importer.plan(c,p);self.page(importer.view(raw,changes=changes,token=importer.digest(c,p)))
            elif self.path=='/import-save':
                raw=f['package'][0];p=importer.parse(raw)
                if f.get('token',[''])[0]!=importer.digest(c,p):raise ValueError('Configuration or package changed; preview again before applying')
                new,changes=importer.plan(c,p)
                if any(x[2] in ('Update','Add (same name)') for x in changes) and f.get('allow_updates')!=['1']:raise ValueError('Approve replacements or same-name additions first')
                if any(x[2]!='Unchanged' for x in changes):save(new)
                self.page('<h2>Import applied</h2><p>Configuration saved. No records were deleted.</p><p><a href="/quick">Import another package</a> · <a href="/rules">Rules</a> · <a href="/tickets">Tickets</a></p>')
            elif self.path=='/tickets':
                try:save(tickets.change(c,f))
                except (ValueError,KeyError) as e:
                    self.page(tickets.view(c,{k:f.get(k,[''])[0] for k in ('id','title','estimate_minutes','description','recipient','location_id','priority','session_minutes')},str(e)),400);return
                self.send_response(303);self.send_header('Location','/tickets');self.end_headers()
            elif self.path in ('/sprint-preview','/sprint-print'):
                records=tickets.selected(c,json.loads(f['selection'][0]))
                pdf=make_pdf([tickets.document(t,c) for t in records],c)
                if self.path=='/sprint-print':
                    batch=str(uuid.uuid4())
                    folder=ROOT/'sprints';folder.mkdir(exist_ok=True)
                    artifact=folder/(batch+'.pdf')
                    artifact.write_bytes(pdf)
                    try:save(tickets.close(c,records,batch))
                    except BaseException:
                        artifact.unlink(missing_ok=True);raise
                self.download(pdf,'application/pdf','HomePrint-sprint.pdf')
            elif self.path=='/ticket-reopen':
                save(tickets.reopen(c,f['id'][0]));self.send_response(303);self.send_header('Location','/tickets');self.end_headers()
            elif self.path=='/ticket-reprint':
                t=tickets.get(c,f['id'][0]);self.download(make_pdf([tickets.document(t,c)],c),'application/pdf','HomePrint-ticket.pdf')
            elif self.path=='/sprint-reprint':
                batch=str(uuid.UUID(f['id'][0]))
                if not any(t.get('sprint_id')==batch for t in c.get('tickets',[])):raise ValueError('Unknown sprint')
                self.download((ROOT/'sprints'/(batch+'.pdf')).read_bytes(),'application/pdf','HomePrint-sprint.pdf')
            elif self.path=='/ticket-clone':
                t=dict(tickets.get(c,f['id'][0]));t.pop('id');t['title']+=' (copy)';self.page(tickets.view(c,t))
            elif self.path=='/ticket-delete':
                save(tickets.remove(c,f['id'][0],f['token'][0]));self.send_response(303);self.send_header('Location','/tickets');self.end_headers()
            elif self.path=='/ticket-edit':
                self.page(tickets.view(c,tickets.get(c,f['id'][0])))
            elif self.path=='/ticket-print':
                self.page(tickets.print_view(c,tickets.get(c,f['id'][0])))
            elif self.path=='/ticket-pdf':
                t=tickets.get(c,f['id'][0]);token=f['token'][0]
                if tickets.fingerprint(t)!=token:raise ValueError('Ticket changed; reopen the print preview')
                pdf=make_pdf([tickets.document(t,c)],c)
                self.download(pdf,'application/pdf','HomePrint-ticket.pdf')
                PENDING_TICKETS.add((t['id'],token))
            elif self.path=='/ticket-confirm':
                k,token=f['id'][0],f['token'][0]
                if (k,token) not in PENDING_TICKETS:raise ValueError('Download the current ticket PDF before confirming')
                t=tickets.get(c,k)
                if tickets.fingerprint(t)!=token:raise ValueError('Ticket changed; reopen the print preview')
                save(tickets.close(c,[t]));PENDING_TICKETS.discard((k,token))
                self.send_response(303);self.send_header('Location','/tickets');self.end_headers()
            elif self.path=='/recipients':
                save(importer.validate(change(c,f))); self.send_response(303); self.send_header('Location','/recipients'); self.end_headers()
            elif self.path=='/rule':
                if f.get('op')==['delete']:
                    rid=f['old'][0];c['rules']=[r for r in c['rules'] if r['id']!=rid];save(importer.validate(c));self.json_reply({'deleted':True});return
                if f.get('op')==['toggle']:
                    rid=f['old'][0]; rule=next(r for r in c['rules'] if r['id']==rid); rule['enabled']=not rule.get('enabled',True); save(c); self.json_reply({'enabled':rule['enabled']}); return
                if f.get('inline')==['1'] and not json.loads(f['rule'][0]).get('name','').strip():raise ValueError('Display name required')
                new=rule_change(c,f)
                if f.get('inline')==['1']:
                    if f.get('op')==['save']:save(new)
                    elif f.get('op')==['preview']:
                        day=f.get('day',[''])[0];start=date.fromisoformat(day) if day else CALENDAR.today()
                        events,source=event_source(f,new,start,start+timedelta(days=1 if day else 90))
                        self.json_reply(simulate(new,json.loads(f['rule'][0])['id'],day,events,today=start,source=source)); return
                    self.json_reply({'ok':True}); return
                if f.get('op',[''])[0]=='preview':
                    self.page('<h2>Validated rule (not saved)</h2><pre>'+esc(f['rule'][0])+'</pre><p><a href="/rules">Back to rules</a></p>')
                else:
                    save(new); self.send_response(303); self.send_header('Location','/rules'); self.end_headers()
            elif self.path=='/config':
                new=json.loads(f['config'][0]); assert isinstance(new['rules'],list) and isinstance(new['recipients'],dict); importer.validate(new); save(new);self.page('<p>Saved.</p>')
            else:self.page('Not found',404)
if __name__ == "__main__":
    host = os.environ.get("HOMEPRINT_BIND", "127.0.0.1")
    port = int(os.environ.get("HOMEPRINT_PORT", "8088"))
    if host != "127.0.0.1": raise SystemExit("Prototype must remain on localhost")
    try: server = ThreadingHTTPServer((host,port),Handler)
    except OSError as e: raise SystemExit(f"HomePrint failed to start: {e}")
    print(f"HomePrint v{VERSION} | Running\nWeb interface: http://{host}:{port}\nCalendar: {CALENDAR.label()} | Printer: Preview only\nPress Ctrl+C to stop.",flush=True)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close(); print("HomePrint stopped.",flush=True)

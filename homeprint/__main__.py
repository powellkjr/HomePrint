import json, os, html
from pathlib import Path
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs
from .engine import evaluate
from .ui import page
from .version import VERSION
ROOT=Path(os.environ.get('HOMEPRINT_DATA','data')); ROOT.mkdir(exist_ok=True,parents=True)
CONFIG=ROOT/'config.json'
if not CONFIG.exists(): CONFIG.write_text((Path(__file__).resolve().parents[1]/'examples/config.json').read_text())
def esc(x):return html.escape(str(x))
def preview(m):
    return '<article><h2>'+esc(m['title'])+'</h2><p>'+esc(m.get('recipient',''))+' · '+esc(m.get('date',''))+'</p>'+''.join('<p>'+('□ ' if x.get('checkbox') else '')+esc(x.get('time',''))+' '+esc(x['text'])+(' (ready by '+esc(x['ready_by'])+')' if x.get('ready_by') else '')+'</p>' for x in m['items'])+'</article>'
class Handler(BaseHTTPRequestHandler):
    def page(self,body,status=200):
        b=page(body,self.path).encode('utf-8')
        self.send_response(status); self.send_header('Content-Type','text/html; charset=utf-8'); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path == '/':
            self.page('<h2>Today’s missions</h2><div class="panel"><form method="post" action="/generate"><label>Mission date <input type="date" name="day" value="'+date.today().isoformat()+'"></label><button>Preview missions</button><p>Calendar events (JSON fixture)</p><textarea name="events" rows="5">[]</textarea></form></div><div class="panel">Calendar: Test data mode<br>Printer: Preview only</div>')
        elif self.path == '/quick':
            self.page('<h2>Quick Import</h2><p>Paste mission JSON for a preview.</p><form method="post" action="/import"><textarea name="package" rows="16" placeholder="Paste mission JSON"></textarea><button>Preview import</button></form>')
        elif self.path == '/rules':
            self.page('<h2>Rules configuration</h2><p>JSON editor. Visual editor planned.</p><form method="post" action="/config"><textarea name="config" rows="24">'+esc(json.dumps(json.loads(CONFIG.read_text()),indent=2))+'</textarea><button>Save configuration</button></form>')
        elif self.path == '/recipients':
            c=json.loads(CONFIG.read_text()); self.page('<h2>Recipients and groups</h2><pre>'+esc(json.dumps({k:c.get(k,{}) for k in ('recipients','groups')},indent=2))+'</pre><a href="/rules">Edit configuration</a>')
        elif self.path == '/settings':
            self.page('<h2>Settings</h2><p>Version '+VERSION+'</p><p>Localhost only. No authentication yet.</p><p>Data directory: '+esc(ROOT.resolve())+'</p>')
        elif self.path in ('/equipment','/calendars','/schedules','/history'):
            self.page('<h2>'+esc(self.path[1:].title())+'</h2><p>Not implemented yet.</p>')
        else: self.page('Not found',404)
    def do_POST(self):
        try:
            n=int(self.headers.get('Content-Length','0'))
            if n>1000000:raise ValueError('Request too large')
            f=parse_qs(self.rfile.read(n).decode()); c=json.loads(CONFIG.read_text())
            if self.path=='/generate':
                events=json.loads(f['events'][0]); self.page(''.join(preview(evaluate(c,f['day'][0],r,events)) for r in c['recipients']))
            elif self.path=='/import':
                p=json.loads(f['package'][0]); assert p['schema_version']=='1.0' and p['type']=='mission'; assert isinstance(p['items'],list) and all(isinstance(x['text'],str) for x in p['items']); ids=p['recipients']; selected=[r for r in c['recipients'] if r in ids or any(r in c['groups'].get(g,[]) for g in ids)]; assert selected,'Unknown recipients'; self.page(''.join(preview(dict(p,recipient=r,items=[x for x in p['items'] if not x.get('recipients') or r in x['recipients'] or any(r in c['groups'].get(g,[]) for g in x['recipients'])])) for r in selected))
            elif self.path=='/config':
                new=json.loads(f['config'][0]); assert isinstance(new['rules'],list) and isinstance(new['recipients'],dict); [evaluate(new,date.today(),r,[]) for r in new['recipients']]; tmp=CONFIG.with_suffix('.tmp');tmp.write_text(json.dumps(new,indent=2));tmp.replace(CONFIG);self.page('<p>Saved.</p>')
            else:self.page('Not found',404)
        except Exception as e:self.page('<p>Error: '+esc(e)+'</p>',400)

if __name__ == "__main__":
    host = os.environ.get("HOMEPRINT_BIND", "127.0.0.1")
    port = int(os.environ.get("HOMEPRINT_PORT", "8088"))
    if host != "127.0.0.1": raise SystemExit("Prototype must remain on localhost")
    try: server = ThreadingHTTPServer((host,port),Handler)
    except OSError as e: raise SystemExit(f"HomePrint failed to start: {e}")
    print(f"HomePrint v{VERSION} | Running\nWeb interface: http://{host}:{port}\nCalendar: Test data mode | Printer: Preview only\nPress Ctrl+C to stop.",flush=True)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close(); print("HomePrint stopped.",flush=True)

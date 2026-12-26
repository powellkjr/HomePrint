import json, os, html
from pathlib import Path
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs
from .engine import evaluate
ROOT=Path(os.environ.get('HOMEPRINT_DATA','data')); ROOT.mkdir(exist_ok=True,parents=True)
CONFIG=ROOT/'config.json'
if not CONFIG.exists(): CONFIG.write_text((Path(__file__).resolve().parents[1]/'examples/config.json').read_text())
def esc(x):return html.escape(str(x))
def preview(m):
    return '<article><h2>'+esc(m['title'])+'</h2><p>'+esc(m.get('recipient',''))+' · '+esc(m.get('date',''))+'</p>'+''.join('<p>'+('□ ' if x.get('checkbox') else '')+esc(x.get('time',''))+' '+esc(x['text'])+(' (ready by '+esc(x['ready_by'])+')' if x.get('ready_by') else '')+'</p>' for x in m['items'])+'</article>'
class Handler(BaseHTTPRequestHandler):
    def page(self,body,status=200):
        b=('<meta name="viewport" content="width=device-width"><style>body{font:16px system-ui;max-width:900px;margin:24px auto;padding:12px}textarea{width:100%;box-sizing:border-box}article{width:72mm;background:white;color:black;border:1px solid #aaa;padding:4mm;margin:12px 0}button,input,select{padding:8px}</style><h1>HomePrint</h1><a href="/">Home</a>'+body).encode();self.send_response(status);self.send_header('Content-Type','text/html; charset=utf-8');self.end_headers();self.wfile.write(b)
    def do_GET(self):
        self.page('<h2>Generate mission</h2><form method="post" action="/generate"><input type="date" name="day" value="'+date.today().isoformat()+'"><button>Preview both children</button><p>Calendar events (JSON fixture)</p><textarea name="events" rows="5">[]</textarea></form><h2>Quick import</h2><form method="post" action="/import"><textarea name="package" rows="12" placeholder="Paste mission JSON"></textarea><button>Preview import</button></form><h2>Rules configuration</h2><form method="post" action="/config"><textarea name="config" rows="18">'+esc(CONFIG.read_text())+'</textarea><button>Save configuration</button></form>')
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

    try:
        server = ThreadingHTTPServer((host, port), Handler)
    except OSError as e:
        raise SystemExit(f"HomePrint failed to start: {e}")

    print("=" * 40)
    print(" HomePrint v0.1.0")
    print("=" * 40)
    print(" Status:        Running")
    print(f" Web interface: http://{host}:{port}")
    print(" Calendar:      Test data mode")
    print(" Printer:       Preview only")
    print(f" Bind address:  {host}")
    print("=" * 40)
    print(" Press Ctrl+C to stop HomePrint.", flush=True)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping HomePrint...")
    finally:
        server.server_close()
        print("HomePrint stopped.")

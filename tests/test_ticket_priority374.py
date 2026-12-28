import unittest, json, tempfile, threading, urllib.request
from pathlib import Path
from unittest.mock import patch
from homeprint import tickets, importer
from homeprint.version import VERSION
from homeprint import __main__ as app
from http.server import ThreadingHTTPServer

class TicketPriority(unittest.TestCase):
    def setUp(self):
        self.c={'recipients':{},'rules':[], 'tickets':[{'id':'a','title':'Clean','estimate_minutes':50},{'id':'b','title':'Sort','estimate_minutes':20,'priority':'URGENT'}], 'ticket_groups':{'g':{'name':'Room','members':['a']}}}
    def test_group_render(self):
        html=tickets.view(self.c)
        for value in ('New Group','data-priority="BACKLOG"','data-priority="URGENT"','ticket_groups','management-grid'):
            self.assertIn(value,html)
        self.assertEqual(tickets.sessions(self.c['tickets'][0],self.c),[20,20,10])
    def test_priority(self):
        c=tickets.change(self.c,{'op':['bulk_priority'],'members':['a'],'priority':['NEXT_SPRINT']})
        self.assertEqual(c['tickets'][0]['priority'],'NEXT_SPRINT')
        self.assertNotIn('priority',self.c['tickets'][0])
        self.assertEqual(importer.export(c)['tickets'][0]['priority'],'NEXT_SPRINT')
        with self.assertRaises(ValueError):tickets.change(c,{'op':['bulk_priority'],'members':['a'],'priority':['bad']})
    def test_http(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'config.json';p.write_text(json.dumps(self.c))
            with patch.object(app,'CONFIG',p):
                server=ThreadingHTTPServer(('127.0.0.1',0),app.Handler)
                thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
                try:
                    for route,filename in [('/tickets',None),('/health',None),('/export',f'HomePrint-context-v{VERSION}.json'),('/ticket-ai-prompt',f'HomePrint-ticket-instructions-v{VERSION}.md'),('/ai-prompt',f'HomePrint-AI-instructions-v{VERSION}.md')]:
                        with urllib.request.urlopen(f'http://127.0.0.1:{server.server_port}{route}',timeout=5) as r:
                            self.assertEqual(r.status,200);self.assertTrue(r.read())
                            if filename:self.assertIn(filename,r.headers['Content-Disposition'])
                finally:server.shutdown();server.server_close();thread.join()

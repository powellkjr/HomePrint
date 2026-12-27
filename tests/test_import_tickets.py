import copy,json,unittest
from pathlib import Path
from homeprint import importer,tickets
from homeprint.engine import evaluate
from homeprint.templates import receipt,preview
from homeprint.pdfprint import make_pdf

class ImportTickets(unittest.TestCase):
    def setUp(self):
        self.c=json.loads(Path('examples/config.json').read_text())
        self.p=json.loads(Path('examples/package.json').read_text())
    def test_import_roundtrip(self):
        before=copy.deepcopy(self.c)
        new,changes=importer.plan(self.c,self.p)
        self.assertEqual(self.c,before)
        self.assertEqual({x[2] for x in changes},{'Add'})
        self.assertEqual(len(new['rules']),len(before['rules'])+2)
        new2,changes=importer.plan(new,self.p)
        self.assertEqual(new,new2);self.assertEqual({x[2] for x in changes},{'Unchanged'})
        new3,changes=importer.plan(new,importer.export(new))
        self.assertTrue(all(x[2]=='Unchanged' for x in changes))
    def test_update_no_removal(self):
        p={'schema_version':'1.0','type':'homeprint_package','rules':[dict(self.c['rules'][0],enabled=False)]}
        new,changes=importer.plan(self.c,p)
        self.assertEqual(changes[0][2],'Update');self.assertEqual(len(new['rules']),len(self.c['rules']))
        self.assertNotEqual(importer.digest(self.c,p),importer.digest(new,p))
    def test_bad_references(self):
        self.p['rules'][1]['trigger_rules']=['nonexistent']
        with self.assertRaises(ValueError):importer.plan(self.c,self.p)
    def test_duplicate_keys(self):
        with self.assertRaises(ValueError):importer.parse('{"id":"a","id":"b"}')
        self.p['tickets']*=2
        with self.assertRaises(ValueError):importer.plan(self.c,self.p)
    def test_ticket_lifecycle(self):
        c=tickets.change(self.c,{'title':['Sort drawer'],'estimate_minutes':['120']})
        t=c['tickets'][0]; token=tickets.fingerprint(t)
        self.assertIn('2 hr',preview(tickets.document(t),c))
        self.assertTrue(make_pdf([tickets.document(t)],c).startswith(b'%PDF'))
        self.assertEqual(len(c['tickets']),1)
        with self.assertRaises(ValueError):tickets.remove(c,t['id'],'wrong')
        self.assertEqual(tickets.remove(c,t['id'],token)['tickets'],[])
    def test_ticket_invalid(self):
        with self.assertRaises(ValueError):tickets.change(self.c,{'title':[''],'estimate_minutes':['0']})
    def test_equipment_merge_and_date(self):
        self.c['equipment']={'v':{'name':'Viola','checkbox':False}}
        self.c['rules'][-1]['equipment_ids']=['v']
        self.c['rules'][-1]['equipment_options']={'v':{'ready_by':'09:00'}}
        importer.validate(self.c)
        m=evaluate(self.c,'2026-12-31','older_child',[])
        equip=[x for x in m['items'] if x.get('type')=='equipment']
        self.assertEqual(len(equip),1);self.assertEqual(equip[0]['text'],'Viola');self.assertTrue(equip[0]['checkbox']);self.assertEqual(equip[0]['ready_by'],'09:00')
        r=receipt(m,self.c);self.assertIn('Thursday, December 31, 2026',r['subtitle']);self.assertEqual(r['rows'][-1]['section'],'Equipment')
        self.assertTrue(make_pdf([m],self.c).startswith(b'%PDF'))
    def test_equipment_relative(self):
        self.c['equipment']={'v':{'name':'Viola'}}
        r=self.c['rules'][-1];r['outputs']=[];r['equipment_ids']=['v'];r['equipment_options']={'v':{'offset_minutes':-30,'checkbox':False}}
        importer.validate(self.c)
        m=evaluate(self.c,'2026-12-30','older_child',[{'title':'viola','start':'2026-12-30T10:00:00'}])
        x=next(x for x in m['items'] if x.get('equipment_id'))
        self.assertEqual(x['ready_by'],'09:30');self.assertFalse(x['checkbox'])

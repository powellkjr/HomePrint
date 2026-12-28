import copy,json,unittest,re
from homeprint import locations,tickets,importer
from homeprint.engine import evaluate
from homeprint.pdfprint import make_pdf
from homeprint.preview_page import controls

class LocationsSprints(unittest.TestCase):
    def setUp(self):
        self.c={'recipients':{'kid':'Kid'},'rules':[],'locations':{'gym':{'name':'KidStrong','kind':'external','address':'123 Sample Street','aliases':['Kid Strong Gym']},'kitchen':{'name':'Kitchen','kind':'room'}},'tickets':[]}
    def test_match(self):
        self.assertEqual(locations.match(self.c,'123 sample street, Example City'),'gym')
        self.assertEqual(locations.match(self.c,'KID STRONG GYM'),'gym')
        self.assertIsNone(locations.match(self.c,'Kitchen'))
        self.c['locations']['other']=dict(self.c['locations']['gym'])
        self.assertIsNone(locations.match(self.c,'123 Sample Street'))
    def test_rule_fields_and_link(self):
        self.c['rules']=[
          {'id':'title','condition':{'type':'calendar','contains':'other'},'outputs':[{'text':'Title match'}]},
          {'id':'raw','condition':{'type':'calendar_location','contains':'SAMPLE STREET'},'outputs':[{'text':'Raw match'}],'trigger_rules':['linked']},
          {'id':'place','condition':{'type':'calendar_place','location_id':'gym'},'outputs':[{'text':'Place match'}]},
          {'id':'linked','activation':'linked_only','condition':{'type':'always'},'outputs':[{'text':'Linked match'}]}]
        importer.validate(self.c)
        events=[{'id':'e','title':'Other title','location':'123 Sample Street','start':'2026-12-30T09:00:00','auto_display':{'kid':{'morning':{'show_location':True}}}}]
        items=evaluate(self.c,'2026-12-30','kid',events)['items']
        self.assertTrue({'Title match','Raw match','Place match','Linked match'}<={i['text'] for i in items})
        x=next(i for i in items if i.get('type')=='event');self.assertEqual(x['location'],'KidStrong');self.assertEqual(x['location_id'],'gym')
        events[0]['location']='elsewhere'
        labels={i['text'] for i in evaluate(self.c,'2026-12-30','kid',events)['items']}
        self.assertIn('Title match',labels);self.assertNotIn('Raw match',labels);self.assertNotIn('Place match',labels)
    def test_delete_validation(self):
        c=tickets.change(self.c,{'title':['Cook'],'estimate_minutes':['15'],'location_id':['kitchen']})
        with self.assertRaises(ValueError):locations.change(c,{'id':['kitchen'],'op':['delete']})
        self.assertEqual(importer.export(c)['locations'],c['locations'])
        bad=copy.deepcopy(c);bad['locations']['gym']['parent']='gym'
        with self.assertRaises(ValueError):importer.validate(bad)
    def test_sprint_pack_and_close(self):
        c=self.c
        for i in range(5):c=tickets.change(c,{'title':['Task '+str(i)],'estimate_minutes':['15'],'location_id':['kitchen']})
        selection=[{'id':t['id'],'token':tickets.fingerprint(t)} for t in c['tickets'][:4]]
        records=tickets.selected(c,selection)
        pdf=make_pdf([tickets.document(t,c) for t in records],c)
        self.assertEqual(len(re.findall(rb'/Type /Page\b',pdf)),1)
        self.assertIn('Kitchen',tickets.document(records[0],c)['items'][2]['text'])
        new=tickets.close(c,records,'batch')
        self.assertEqual(sum(t.get('status')=='closed' for t in new['tickets']),4)
        self.assertTrue(all(t.get('status','open')=='open' for t in c['tickets']))
        with self.assertRaises(ValueError):tickets.selected(new,selection)
        self.assertEqual(tickets.reopen(new,records[0]['id'])['tickets'][0].get('status','open'),'open')
        with self.assertRaises(ValueError):tickets.selected(c,[selection[0]]*2)
    def test_preview_and_ticket_ui(self):
        h=controls(self.c,'2026-12-30');self.assertNotIn('Test events',h);self.assertNotIn('Calendar source',h);self.assertIn('print-preview',h)
        c=tickets.change(self.c,{'title':['Clean'],'estimate_minutes':['15'],'location_id':['kitchen']})
        s=tickets.view(c);self.assertIn('Print Sprint',s);self.assertIn('Add to sprint',s);self.assertIn('Kitchen',s)

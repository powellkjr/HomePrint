import unittest, json
from datetime import date
from pathlib import Path
from homeprint.missions import resolve,change,validate
from homeprint.simulation import generate,simulate
from homeprint.pdfprint import make_pdf
class MissionTests(unittest.TestCase):
    def setUp(self):
        self.c={'recipients':{'a':'Alex','b':'Bob'},'groups':{},'rules':[{'id':'daily','outputs':[{'text':'Morning only'}]},{'id':'sat','missions':['morning','day'],'condition':{'type':'weekday','days':[5]},'outputs':[{'text':'Laundry','checkbox':True,'ready_by':'11:00'}]},{'id':'night','missions':['night'],'outputs':[{'text':'Night only'}]}]}
    def test_group(self):
        self.assertEqual(resolve(self.c,['morning','day']),['morning','night'])
        self.assertEqual(resolve(self.c,None),['morning'])
    def test_separate(self):
        docs=generate(self.c,'2027-01-02',[],['morning','night'])
        self.assertEqual(len(docs),4)
        for x in docs:
            texts=[i['text'] for i in x['items']]
            self.assertEqual(texts.count('Laundry'),1)
            self.assertIn('Morning only' if x['mission']=='morning' else 'Night only',texts)
            self.assertNotIn('Night only' if x['mission']=='morning' else 'Morning only',texts)
    def test_next(self):
        s=simulate(self.c,'sat',today=date(2026,12,28))
        self.assertIn('January 02, 2027',s['message'])
        self.assertEqual(len(s['documents']),4)
    def test_custom(self):
        result=change(self.c,{'op':['mission'],'name':['Packing']})
        self.assertIn('Packing',result['missions'].values())
        self.assertNotIn('missions',self.c)
    def test_unknown(self):
        self.c['rules'][0]['missions']=['missing']
        with self.assertRaises(ValueError):validate(self.c)
    def test_pdf(self):
        try:import reportlab
        except ImportError:self.skipTest('Install reportlab to test PDF')
        docs=generate(self.c,'2027-01-02',[],['morning','night'])
        pdf=make_pdf(docs,self.c)
        self.assertTrue(pdf.startswith(b'%PDF'))
        self.assertIn(b'/MediaBox [ 0 0 792 612 ]',pdf)
    def test_tall_item(self):
        try:import reportlab
        except ImportError:self.skipTest('Install reportlab to test PDF')
        docs=generate(self.c,'2027-01-02',[],['morning'])
        docs[0]['items']=[{'text':'very long task '*3000}]
        with self.assertRaises(ValueError):make_pdf(docs,self.c)

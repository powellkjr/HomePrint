import unittest,json
from datetime import date
from homeprint.engine import evaluate
from homeprint.rules import validate
from homeprint.equipment import change as equipment_change
from homeprint.overrides import change as override_change
from homeprint.simulation import simulate
from homeprint.pdfprint import make_pdf

class LinkedOverrides(unittest.TestCase):
    def setUp(self):
        self.c={'recipients':{'a':'Alex','b':'Bob'},'groups':{'kids':['a','b']},
            'equipment':{'viola':{'name':'Viola','checkbox':True},'book':{'name':'Music book'}},
            'equipment_kits':{'music':{'name':'Music kit','items':['viola','book']}},
            'rules':[
                {'id':'daily','name':'Daily','missions':['day'],'outputs':[{'text':'Brush teeth'}]},
                {'id':'lesson','name':'Viola lesson','missions':['morning'],'recipients':['a'],'condition':{'type':'calendar','contains':'viola'},'outputs':[{'type':'event','text':'Viola lesson'},{'text':'Be ready','offset_minutes':-30}],'trigger_rules':['pack'],'kit_ids':['music']},
                {'id':'pack','name':'Pack','activation':'linked_only','equipment_ids':['viola'],'trigger_rules':['extra']},
                {'id':'extra','name':'Extra','activation':'linked_only','equipment_ids':['book']}]}
        self.events=[{'id':'1','title':'Viola class','start':'2027-01-02T10:00:00-05:00'},{'id':'2','title':'Theater','start':'2027-01-02T11:00:00-05:00'}]
    def run_day(self, day='2027-01-02', person='a',events=None,mission='morning'):
        return evaluate(self.c,day,person,self.events if events is None else events,mission)
    def test_link_and_equipment(self):
        validate(self.c);d=self.run_day()
        texts=[x['text'] for x in d['items']]
        self.assertEqual(texts.count('Viola'),1)
        self.assertEqual(texts.count('Music book'),1)
        self.assertEqual(next(x for x in d['items'] if x['text']=='Be ready')['ready_by'],'09:30')
        self.assertEqual(set(next(x for x in d['items'] if x['text']=='Viola')['sources']),{'pack','lesson'})
        self.assertEqual([x['rule'] for x in d['trace'] if x['parent']],['pack','extra'])
    def test_cancel_and_link_only(self):
        events=[dict(self.events[0],cancelled=True),self.events[1]]
        self.assertEqual([x['text'] for x in self.run_day(events=events)['items']],['Brush teeth'])
        self.assertEqual([x['text'] for x in self.run_day(person='b')['items']],['Brush teeth'])
        self.assertEqual([x['text'] for x in self.run_day(mission='night')['items']],['Brush teeth'])
    def test_skip_scope_and_expiry(self):
        self.c=override_change(self.c,{'kind':['skip'],'start':['2027-01-02'],'rule':['lesson'],'recipients':['a'],'missions':['morning'],'reason':['Holiday']})
        self.assertEqual([x['text'] for x in self.run_day()['items']],['Brush teeth'])
        d=self.run_day(day='2027-01-03',events=[dict(self.events[0],start='2027-01-03T10:00:00-05:00')])
        self.assertIn('Viola',[x['text'] for x in d['items']])
        self.assertIn('Holiday',json.dumps(self.run_day()['diagnostics']))
    def test_extra(self):
        self.c=override_change(self.c,{'kind':['extra'],'start':['2027-01-02'],'end':['2027-01-03'],'text':['Return book'],'checkbox':['1'],'ready_by':['12:30'],'recipients':['kids'],'missions':['night']})
        d=self.run_day(person='b',mission='night')
        self.assertIn('Return book',[x['text'] for x in d['items']])
        self.assertNotIn('Return book',[x['text'] for x in self.run_day()['items']])
        self.assertNotIn('Return book',[x['text'] for x in self.run_day(day='2027-01-04',mission='night')['items']])
    def test_cycle(self):
        self.c['rules'][-1]['trigger_rules']=['lesson']
        with self.assertRaises(ValueError):validate(self.c)
    def test_delete_guard(self):
        with self.assertRaises(ValueError):equipment_change(self.c,{'op':['delete_item'],'id':['book']})
    def test_not_calendar(self):
        self.c['rules'].append({'id':'no-viola','condition':{'not':{'type':'calendar','contains':'viola'}},'outputs':[{'text':'No class'}]})
        self.assertNotIn('No class',[x['text'] for x in self.run_day()['items']])
        self.assertIn('No class',[x['text'] for x in self.run_day(events=[])['items']])
    def test_duplicate_occurrences(self):
        d=self.run_day(events=[self.events[0],dict(self.events[0],id='2')])
        self.assertEqual(sum(x['type']=='event' for x in d['items'] if 'type' in x),2)
    def test_missing_timed_event(self):
        d=self.run_day(events=[{'title':'Viola lesson','start':'2027-01-02'}])
        self.assertIn('no timed event',json.dumps(d['diagnostics']))
        self.assertIn('Viola',[x['text'] for x in d['items']])
    def test_preview_highlight_and_diagnostics(self):
        res=simulate(self.c,'lesson',day='2027-01-02',events=self.events)
        self.assertIn('preview-highlight',res['html'])
        self.assertIn('Triggered by Viola lesson',res['diagnostics_html'])
        self.assertNotIn('preview-highlight',res['diagnostics_html'])
    def test_all_skip_and_extra(self):
        self.c=override_change(self.c,{'kind':['skip'],'start':['2027-01-02']})
        self.c=override_change(self.c,{'kind':['extra'],'start':['2027-01-02'],'text':['Special task']})
        self.assertEqual([x['text'] for x in self.run_day()['items']],['Special task'])

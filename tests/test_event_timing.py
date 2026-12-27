import unittest
from homeprint.engine import evaluate
from homeprint.rules import validate, view
from homeprint.templates import receipt, preview
from homeprint.pdfprint import make_pdf
from homeprint.timing import split_label

DAY = '2026-12-27'

def event(start='11:30', end='12:15', **kwargs):
    return {'id':'class', 'title':'KidStrong', 'start':DAY+'T'+start+':00-05:00',
            'end':DAY+'T'+end+':00-05:00','timezone':'America/New_York',**kwargs}

class EventTimingTests(unittest.TestCase):
    def config(self, output):
        return {'recipients':{'a':'Alex','b':'Blake'},'groups':{},
                'rules':[
                    {'id':'daily','outputs':[{'text':'Brush teeth'},{'text':'Make bed'},
                         {'text':'Bath time','start_by':'19:30'}]},
                    {'id':'activity','condition':{'type':'calendar','contains':'kidstrong'},
                     'outputs':[{'type':'event','text':'9:00 AM Kid Strong',**output}],
                     'trigger_rules':['packing']},
                    {'id':'packing','activation':'linked_only','equipment_ids':['shirt']},
                ],'equipment':{'shirt':{'name':'KidStrong shirt'}}}
    def activity(self, output=None, events=None):
        c=self.config(output or {})
        validate(c)
        m=evaluate(c,DAY,'a',[event()] if events is None else events)
        return next(x for x in m['items'] if x.get('type')=='event'), m, c
    def test_legacy_calendar_and_sort(self):
        x,m,c=self.activity({'ready_by':'10:45'})
        self.assertEqual(x['text'],'Kid Strong')
        self.assertEqual((x['time'],x['end_time'],x['duration_minutes']),('11:30','12:15',45))
        self.assertEqual(x['ready_by'],'10:45')
        self.assertEqual([i['text'] for i in m['items']],['Brush teeth','Make bed','Kid Strong','Bath time','KidStrong shirt'])
        html=preview(m,c)
        self.assertIn('11:30 AM – 12:15 PM Kid Strong',html)
        self.assertNotIn('9:00 AM Kid Strong',html)
        self.assertIn('Ready by: 10:45 AM',html)
        self.assertIn('Start by: 7:30 PM',html)
        self.assertEqual(c['rules'][1]['outputs'][0]['text'],'9:00 AM Kid Strong')
        self.assertTrue(make_pdf([m],c).startswith(b'%PDF'))
    def test_shared_fixed_departure(self):
        c=self.config({'ready_by':'10:40','departure_mode':'fixed','leave_by':'10:45','travel_minutes':20})
        events=[event('11:30','12:15',recipients=['a']),event('11:45','12:30',recipients=['b'])]
        a,b=(next(x for x in evaluate(c,DAY,r,events)['items'] if x.get('type')=='event') for r in ('a','b'))
        self.assertEqual((a['time'],b['time']),('11:30','11:45'))
        self.assertEqual(a['leave_by'],b['leave_by'])
        self.assertEqual(a['ready_by'],b['ready_by'])
        self.assertEqual(a['leave_by'],'10:45')
    def test_calculated_travel_and_relative(self):
        x,m,c=self.activity({'time_source':'calendar','departure_mode':'calculated','travel_minutes':20,
                             'offset_minutes':-45,'show_duration':True,'show_end_time':False})
        self.assertEqual((x['ready_by'],x['leave_by']),('10:45','11:10'))
        lines=next(r['lines'] for r in receipt(m,c)['rows'] if 'Kid Strong' in r['lines'][0])
        self.assertEqual(lines,['11:30 AM Kid Strong','Duration: 45 min','Ready by: 10:45 AM','Leave by: 11:10 AM','Travel time: 20 min'])
    def test_manual_end_and_duration(self):
        for opts in ({'end_time':'00:15'},{'duration_minutes':45}):
            x,m,c=self.activity({'time_source':'manual','time':'23:30','departure_mode':'calculated','travel_minutes':15,
                                 'show_duration':True,'start_offset_minutes':-5,**opts})
            self.assertEqual((x['time'],x['end_time'],x['duration_minutes']),('23:30','2026-12-28 00:15',45))
            self.assertEqual((x['leave_by'],x['start_by']),('23:15','23:25'))
            self.assertIn('Mon, Dec 28, 12:15 AM',preview(m,c))
    def test_legacy_manual_and_untimed(self):
        c=self.config({})
        c['rules'][1]['condition']={'type':'always'}
        x=next(x for x in evaluate(c,DAY,'a',[])['items'] if x.get('type')=='event')
        self.assertEqual((x['text'],x['time']),('Kid Strong','09:00'))
        c['rules'][1]['outputs'][0]['time_source']='none'
        x=next(x for x in evaluate(c,DAY,'a',[])['items'] if x.get('type')=='event')
        self.assertNotIn('time',x)
        self.assertEqual(x['text'],'9:00 AM Kid Strong')
    def test_all_day(self):
        x,m,c=self.activity({'departure_mode':'calculated','travel_minutes':20},
                            [{'title':'KidStrong','start':DAY,'end':'2026-12-28','all_day':True}])
        self.assertNotIn('time',x)
        self.assertNotIn('end_time',x)
        self.assertNotIn('leave_by',x)
        self.assertIn('All day Kid Strong',preview(m,c))
        self.assertIn('No timed event for calculated departure',str(m['diagnostics']))
    def test_midnight_and_dst(self):
        x,m,c=self.activity({'travel_minutes':30,'departure_mode':'calculated','offset_minutes':-45},
                            [event('00:15','01:00')])
        self.assertEqual(x['leave_by'],'2026-12-26 23:45')
        self.assertEqual(x['ready_by'],'2026-12-26 23:30')
        self.assertIn('Sat, Dec 26, 11:45 PM',preview(m,c))
        e={'title':'KidStrong','start':'2027-03-14T03:15:00-04:00','end':'2027-03-14T04:00:00-04:00',
           'timezone':'America/New_York'}
        m=evaluate(c,'2027-03-14','a',[e])
        x=next(x for x in m['items'] if x.get('type')=='event')
        self.assertEqual(x['leave_by'],'01:45')
        self.assertEqual(x['ready_by'],'01:30')
        self.assertEqual(x['duration_minutes'],45)
        e.update(start='2027-03-14T01:45:00-05:00',end='2027-03-14T03:15:00-04:00')
        x=next(x for x in evaluate(c,'2027-03-14','a',[e])['items'] if x.get('type')=='event')
        self.assertEqual(x['duration_minutes'],30)
    def test_canceled_and_multiple(self):
        c=self.config({})
        m=evaluate(c,DAY,'a',[event(cancelled=True)])
        self.assertNotIn('Kid Strong',[x['text'] for x in m['items']])
        m=evaluate(c,DAY,'a',[event('16:00','16:45'),event('09:00','09:45')])
        self.assertEqual([x['time'] for x in m['items'] if x.get('type')=='event'],['09:00','16:00'])
        self.assertEqual(sum(x.get('equipment_id')=='shirt' for x in m['items']),1)
    def test_validation_and_warning(self):
        for o in ({'time_source':'manual'}, {'time_source':'calendar','time':'09:00'},
                  {'time_source':'manual','time':'09:00','end_time':'10:00','duration_minutes':60},
                  {'departure_mode':'calculated'}, {'travel_minutes':-1}, {'departure_mode':'fixed'},
                  {'time_source':'manual','time':'25:00'}, {'show_duration':'yes'}):
            with self.subTest(o=o),self.assertRaises(ValueError):validate(self.config(o))
        x,m,c=self.activity({'ready_by':'11:15','leave_by':'10:45','departure_mode':'fixed'})
        self.assertIn('Ready by is later than Leave by',str(m['diagnostics']))
    def test_rule_editor_fields(self):
        html=view(self.config({}))
        for label in ('Event timing','Travel time','Fixed departure','Print event duration'):
            self.assertIn(label,html)
    def test_legacy_prefix(self):
        self.assertEqual(split_label('12:00 AM Breakfast'),('00:00','Breakfast'))
        self.assertEqual(split_label('12:00 PM Lunch'),('12:00','Lunch'))
        self.assertEqual(split_label('19:30 Bath'),('19:30','Bath'))
        self.assertEqual(split_label('30:00 nonsense'),(None,'30:00 nonsense'))

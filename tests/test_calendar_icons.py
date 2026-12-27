import base64, copy, io, json, tempfile, unittest
from pathlib import Path
from PIL import Image, ImageDraw
from homeprint.engine import evaluate
from homeprint import icons, importer
from homeprint.calendar_display import fixture, add_display, merge_display, preferences
from homeprint.google_calendar import GoogleCalendar, private_write
from homeprint.rules import validate
from homeprint.templates import receipt, preview
from homeprint.pdfprint import make_pdf
from homeprint.equipment import change as equipment_change
from homeprint.tickets import change as ticket_change, document

DAY='2026-12-27'
def config():
    return {'recipients':{'a':'Child A','b':'Child B'},'groups':{},
            'rules':[{'id':'routine','outputs':[{'text':'Make your bed'},{'text':'Brush teeth'}]}],
            'equipment':{'shirt':{'name':'KidStrong shirt','icons':['shirt']}}}
def event(c,title='KidStrong',id='one',recipients=['a'],display=None,start='11:30',end='12:15'):
    return fixture(c,{'id':id,'title':title,'start':DAY+'T'+start+':00-05:00','end':DAY+'T'+end+':00-05:00','recipients':recipients,'display':display or {}})
def items(c,events,r='a',mission='morning'):
    return evaluate(c,DAY,r,events,mission)['items']
def events_in(rows):return [x for x in rows if x.get('type')=='event']

class CalendarIcons(unittest.TestCase):
    def test_automatic_and_scope(self):
        c=config(); e=event(c)
        rows=items(c,[e])
        self.assertEqual([x['text'] for x in rows],['Make your bed','Brush teeth','KidStrong'])
        self.assertEqual((rows[-1]['time'],rows[-1]['end_time'],rows[-1]['duration_minutes']),('11:30','12:15',45))
        self.assertFalse(events_in(items(c,[e],'b')))
        self.assertFalse(events_in(items(c,[e],mission='night')))
        self.assertEqual(len(events_in(items(c,[e,e]))),1)
        self.assertFalse(events_in(items(c,[dict(e,cancelled=True)])))
    def test_enhance_not_duplicate(self):
        c=config();c['rules']+=[{'id':'enhance','condition':{'type':'calendar','contains':'KidStrong'},
             'outputs':[{'text':'9:00 AM Kid Strong','type':'event','ready_by':'10:45','departure_mode':'fixed','leave_by':'11:00','icons':['sports','shirt']}],
             'equipment_ids':['shirt']}]
        e=event(c,display={'show_duration':True,'show_end_time':False})
        validate(c)
        rows=items(c,[e]);matches=events_in(rows);self.assertEqual(len(matches),1);x=matches[0]
        self.assertEqual(x['text'],'Kid Strong');self.assertEqual(x['time'],'11:30')
        self.assertEqual(x['ready_by'],'10:45');self.assertEqual(x['leave_by'],'11:00')
        self.assertEqual(x['icons'],['sports','shirt']);self.assertTrue(x['show_duration']);self.assertFalse(x['show_end_time'])
        self.assertEqual(rows[-1]['icons'],['shirt'])
        self.assertEqual(set(x['sources']),{'calendar','enhance'})
        self.assertEqual(len(events_in(items(c,[e,event(c,id='two',start='14:00',end='14:45')]))),2)
    def test_calendar_title(self):
        c=config();c['rules'].append({'id':'extra','condition':{'type':'calendar','contains':'kid'},'outputs':[{'type':'event','text':'','use_calendar_title':True,'icons':['sports']}]})
        validate(c); self.assertEqual(events_in(items(c,[event(c)]))[0]['text'],'KidStrong')
    def test_hide_and_move(self):
        c=config();e=event(c)
        rule={'id':'hide','calendar_action':'hide','condition':{'type':'calendar','contains':'kid'},'outputs':[]}
        c['rules'].append(rule);validate(c)
        self.assertFalse(events_in(items(c,[e])))
        rule.update(calendar_action='move',missions=['night'])
        validate(c);self.assertFalse(events_in(items(c,[e])))
        self.assertEqual(len(events_in(items(c,[e],mission='night'))),1)
        with self.assertRaises(ValueError):
            rule['condition']={'type':'always'};validate(c)
    def test_rules_only_and_all_day(self):
        c=config()
        e=event(c,display={'missions':[]})
        self.assertFalse(events_in(items(c,[e])))
        c['rules'].append({'id':'old','condition':{'type':'calendar','contains':'kid'},'outputs':[{'text':'Class','type':'event'}]})
        self.assertEqual(len(events_in(items(c,[e]))),1)
        c=config()
        raw={'id':'day','title':'Holiday','start':DAY,'end':'2026-12-28','all_day':True,'recipients':['a']}
        self.assertTrue(events_in(items(c,[fixture(c,raw)]))[0]['all_day'])
        self.assertFalse(events_in(items(c,[fixture(c,dict(raw,display={'all_day':False}))])))
    def test_shared_preferences(self):
        c=config();a=event(c)
        b=event(c,recipients=['b'],display={'missions':['night'],'icons':['ball']})
        a['recipients']=['a','b'];merge_display(a,b)
        self.assertFalse(events_in(items(c,[a],'b')))
        self.assertEqual(events_in(items(c,[a],'b','night'))[0]['icons'],['ball'])
    def test_calendar_settings(self):
        c=config()
        with tempfile.TemporaryDirectory() as folder:
            g=GoogleCalendar(folder);private_write(g.root/'calendars.json',[{'id':'kid','name':'Kid','access':'reader'}])
            g.save_settings(c,{'mode':['test'],'map:kid':['a'],'display:kid':['1'],'mission:kid':['night'],'icons:kid':['sports'],'duration:kid':['1']})
            p=g.settings()['display']['kid'];self.assertEqual(p['missions'],['night']);self.assertEqual(p['icons'],['sports']);self.assertFalse(p['all_day']);self.assertTrue(p['show_duration'])
    def test_icons_upload_and_export(self):
        c=config();img=Image.new('RGBA',(40,20),(255,255,255,0));ImageDraw.Draw(img).rectangle((4,4,34,15),fill='black')
        b=io.BytesIO();img.save(b,format='PNG')
        c=icons.change(c,{'name':['My shirt'],'png':[base64.b64encode(b.getvalue()).decode()]})
        k=next(iter(c['icons']))
        self.assertEqual(Image.open(io.BytesIO(icons.png(c,k))).mode,'1')
        c['rules'][0]['outputs'][0]['icons']=[k,'bed']
        validate(c)
        package=importer.export(c);merged,_=importer.plan(config(),package)
        self.assertEqual(merged['icons'],c['icons'])
        self.assertEqual(icons.for_item(c,c['rules'][0]['outputs'][0]),[k,'bed'])
        self.assertEqual(icons.for_item(c,c['rules'][0]['outputs'][1]),['toothbrush'])
        with self.assertRaises(ValueError):icons.change(c,{'name':['bad'],'png':['bm90YW5pbWFnZQ==']})
    def test_all_builtins_and_pdf(self):
        c=config()
        for key in icons.ART:
            self.assertIn('<svg',icons.svg(key))
            self.assertEqual(Image.open(io.BytesIO(icons.png(c,key))).size,(128,128))
        c['rules'][0]['outputs'][0]['icons']=['bed','shirt','toothbrush']
        doc=evaluate(c,DAY,'a',[event(c)])
        self.assertEqual(receipt(doc,c)['rows'][0]['icons'],['bed','shirt','toothbrush'])
        self.assertIn('data:image/png;base64,',preview(doc,c))
        pdf=make_pdf([doc],c);self.assertTrue(pdf.startswith(b'%PDF'));self.assertIn(b'/Subtype /Image',pdf)
        self.assertIn('Search icon library',icons.view(c))
    def test_assign_equipment_and_ticket(self):
        c=config()
        c=equipment_change(c,{'op':['item'],'id':['shirt'],'name':['Shirt'],'checkbox':['1'],'icons':['shirt','sports']})
        self.assertEqual(c['equipment']['shirt']['icons'],['shirt','sports'])
        c=ticket_change(c,{'title':['Read'],'estimate_minutes':['10'],'icons':['book']})
        self.assertEqual(document(c['tickets'][0])['items'][0]['icons'],['book'])
    def test_bad_icons(self):
        c=config(); c['rules'][0]['outputs'][0]['icons']=['nonsense']
        with self.assertRaises(ValueError):validate(c)

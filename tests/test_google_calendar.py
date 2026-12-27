import json,tempfile,unittest
from datetime import date,timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
from homeprint.google_calendar import GoogleCalendar,CalendarError,private_write,normalize_event,bounds
from homeprint.simulation import daily_events,generate,simulate
from homeprint import importer

def event(uid='shared',title='Viola lesson',start='2026-12-31T15:00:00Z',end='2026-12-31T16:00:00Z',**extra):
    return dict(id=uid,iCalUID=uid,summary=title,start={'dateTime':start},end={'dateTime':end},**extra)

class Response:
    def __init__(self,body,status=200):self.body=body;self.status_code=status
    def json(self):return self.body
class Session:
    def __init__(self,responses,calls):self.responses=responses;self.calls=calls
    def get(self,url,params,timeout):
        self.calls.append((url,params));return self.responses.pop(0)
    def close(self):pass

class GoogleTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.c=json.loads(Path('examples/config.json').read_text())
        self.calls=[];self.responses=[]
        self.g=GoogleCalendar(self.tmp.name,lambda token:Session(self.responses,self.calls))
        private_write(self.g.token,{'fake':True})
        private_write(self.g.root/'settings.json',{'mode':'live','timezone':'America/New_York','mappings':{'team@group':['*'],'kid@group':['older_child']}})
        self.d=date(2026,12,31)
    def test_paginated_shared_and_canceled(self):
        self.responses.extend([Response({'items':[event()], 'nextPageToken':'second'}),Response({'items':[event('cancel',status='cancelled')]}),Response({'items':[event(),event('separate','KidStrong',start='2026-12-31T19:00:00Z',end='2026-12-31T20:00:00Z')]})])
        events=self.g.fetch(self.c,self.d,self.d+timedelta(days=1))
        self.assertEqual(len(events),2);self.assertEqual(events[0]['start'],'2026-12-31T10:00:00-05:00')
        self.assertEqual(events[0]['recipients'],['older_child','younger_child']);self.assertEqual(events[1]['recipients'],['older_child'])
        self.assertEqual(self.calls[1][1]['pageToken'],'second');self.assertIn('team%40group',self.calls[0][0]);self.assertEqual(self.calls[0][1]['singleEvents'],'true')
        docs=generate(self.c,self.d,events,['morning'])
        self.assertTrue(any('Viola lesson'==x['text'] for x in docs[0]['items']))
        self.assertTrue(any('Viola lesson'==x['text'] for x in docs[1]['items']))
        self.assertEqual(sum(x['text']=='Viola lesson' for x in docs[0]['items']),1)
        self.assertFalse(any(x.get('type')=='equipment' for x in docs[1]['items']))
        self.assertEqual(len(self.g.fetch(self.c,self.d,self.d+timedelta(days=1))),2);self.assertEqual(len(self.calls),3)
        self.assertIn('last_success',self.g.status())
    def test_failure_no_stale(self):
        self.responses.extend([Response({'items':[]}),Response({'items':[]})])
        self.g.fetch(self.c,self.d,self.d+timedelta(days=1))
        self.responses.extend([Response({'items':[event()]}),Response({},503)])
        with self.assertRaises(CalendarError):self.g.fetch(self.c,self.d,self.d+timedelta(days=1),force=True)
        self.assertIsNone(self.g.cache);self.assertTrue(self.g.status()['error'])
    def test_all_day_and_dst(self):
        tz=ZoneInfo('America/New_York')
        raw={'id':'trip','summary':'Trip','start':{'date':'2026-12-30'},'end':{'date':'2027-01-02'}}
        e=normalize_event(raw,'team',{'older_child'},tz)
        self.assertEqual(daily_events([e],self.d),[e]);self.assertEqual(daily_events([e],date(2027,1,2)),[])
        a,b=bounds(date(2027,3,14),date(2027,3,15),tz)
        self.assertTrue(a.endswith('-05:00'));self.assertTrue(b.endswith('-04:00'))
        self.assertIsNone(normalize_event(event(attendees=[{'self':True,'responseStatus':'declined'}]),'team',{'older_child'},tz))
    def test_coverage(self):
        private_write(self.g.root/'settings.json',{'mode':'live','timezone':'America/New_York','mappings':{'kid':['older_child']}})
        with self.assertRaisesRegex(CalendarError,'Younger child'):self.g.fetch(self.c,self.d,self.d+timedelta(days=1))
        self.assertEqual(self.calls,[])
    def test_discovery_and_mapping(self):
        self.responses.extend([Response({'items':[{'id':'team','summary':'Team','accessRole':'reader'}],'nextPageToken':'n'}),Response({'items':[{'id':'busy','summary':'Busy','accessRole':'freeBusyReader'}]})])
        self.assertEqual(len(self.g.discover()),2)
        with self.assertRaises(CalendarError):self.g.save_settings(self.c,{'mode':['live'],'map:busy':['*']})
        self.g.save_settings(self.c,{'mode':['live'],'map:team':['*']})
        self.assertEqual(self.g.settings()['mappings'],{'team':['*']})
        self.assertNotIn('google-calendar',json.dumps(importer.export(self.c)))
    def test_preview_source(self):
        r=simulate(self.c,'lesson','2026-12-31',[normalize_event(event(),'team',{'older_child'},ZoneInfo('America/New_York'))],source='Google Calendar (live)')
        self.assertIn('Google Calendar (live)',r['message'])
        self.assertIn('10:00',r['html'])
    def test_no_partial_or_malformed(self):
        self.responses.append(Response({}))
        with self.assertRaises(CalendarError):self.g.fetch(self.c,self.d,self.d+timedelta(days=1))
        self.assertIsNone(self.g.cache)

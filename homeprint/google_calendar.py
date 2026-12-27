"""Read-only Google Calendar adapter. Credentials, mappings and status stay outside config.json."""
import copy
import hashlib
import json
import os
import tempfile
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .recipients import esc, enabled, name
from .calendar_display import preferences, add_display, merge_display
from .missions import targets as mission_targets

SCOPES=['https://www.googleapis.com/auth/calendar.readonly']
BASE='https://www.googleapis.com/calendar/v3/'
READABLE={'reader','writer','owner'}
DEFAULT_ZONE='America/New_York'
CACHE_SECONDS=60

class CalendarError(ValueError):
    pass

def private_write(path,value):
    path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    with tempfile.NamedTemporaryFile('w',dir=path.parent,encoding='utf-8',delete=False) as f:
        tmp=Path(f.name)
        try:json.dump(value,f,indent=2,ensure_ascii=False)
        except BaseException:
            f.close();tmp.unlink(missing_ok=True);raise
    try:
        try:tmp.chmod(0o600)
        except OSError:pass
        tmp.replace(path)
    finally:tmp.unlink(missing_ok=True)

def read(path,default):
    if not path.exists():return copy.deepcopy(default)
    try:return json.loads(path.read_text(encoding='utf-8'))
    except (OSError,ValueError):raise CalendarError('Calendar settings or credentials cannot be read. Check the private calendar directory.')

def zone(value):
    try:return ZoneInfo(value)
    except (ZoneInfoNotFoundError,ValueError,TypeError):raise CalendarError('Unknown time zone. Use an IANA name such as America/New_York; install tzdata on Windows.')

def stamp():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')

def google_session(token_path):
    try:
        from google.oauth2.credentials import Credentials
        from google.auth.transport.requests import Request, AuthorizedSession
    except ImportError:raise CalendarError('Install calendar dependencies: python -m pip install -r requirements-calendar.txt')
    if not token_path.exists():raise CalendarError('Google authorization is missing. Run python -m homeprint.calendar_auth.')
    try:
        raw=read(token_path,{})
        if set(raw.get('scopes',[]))!=set(SCOPES):raise CalendarError('Saved token is not the approved read-only scope; authorize HomePrint again.')
        creds=Credentials.from_authorized_user_info(raw,SCOPES)
        if not creds.valid:
            if not creds.refresh_token:raise CalendarError('Google authorization expired. Run calendar_auth again.')
            creds.refresh(Request())
            private_write(token_path,json.loads(creds.to_json()))
        return AuthorizedSession(creds)
    except CalendarError:raise
    except Exception:raise CalendarError('Google authorization could not be refreshed. Check connectivity or run python -m homeprint.calendar_auth again.')

def pages(session,path,params):
    results=[];token=None;seen=set()
    for _ in range(100):
        query=dict(params)
        if token:query['pageToken']=token
        try:
            response=session.get(BASE+path,params=query,timeout=(5,20))
            if response.status_code in (401,403):raise CalendarError('Google denied calendar access. Check authorization and calendar sharing.')
            if response.status_code==404:raise CalendarError('A mapped Google calendar is unavailable. Refresh the calendar list and repair mappings.')
            if response.status_code!=200:raise CalendarError('Google Calendar returned HTTP '+str(response.status_code)+'. No live mission was generated.')
            body=response.json()
            if not isinstance(body,dict) or not isinstance(body.get('items',[]),list) or ('items' not in body and body.get('kind') not in ('calendar#events','calendar#calendarList')):raise ValueError()
            results.extend(body.get('items',[]))
        except CalendarError:raise
        except Exception:raise CalendarError('Google Calendar could not be reached or returned an invalid response. No live mission was generated.')
        token=body.get('nextPageToken')
        if not token:return results
        if token in seen:raise CalendarError('Google Calendar pagination repeated; no partial result will be used.')
        seen.add(token)
    raise CalendarError('Calendar response exceeded the page limit; no partial result will be used.')

def expand_recipients(c,ids):
    known=set(c['recipients'])|set(c.get('groups',{}))
    if not isinstance(ids,list) or not ids or any(x!='*' and x not in known for x in ids):raise CalendarError('Every selected calendar needs a valid recipient, group, or Everyone assignment.')
    if '*' in ids:return set(c['recipients'])
    return {r for r in c['recipients'] if r in ids or any(r in c.get('groups',{}).get(g,[]) for g in ids)}

def mapped_recipients(c,mappings):
    if not isinstance(mappings,dict) or not mappings:raise CalendarError('Map at least one Google calendar on the Calendars page.')
    result={k:expand_recipients(c,v) for k,v in mappings.items()}
    covered=set().union(*result.values())
    missing=[name(c,r) for r in c['recipients'] if enabled(c,r) and r not in covered]
    if missing:raise CalendarError('Live calendar coverage is missing for: '+', '.join(missing)+'. Map a calendar or use explicit test mode.')
    return result

def bounds(start,end,tz):
    a=datetime.combine(start,datetime.min.time(),tzinfo=tz)
    b=datetime.combine(end,datetime.min.time(),tzinfo=tz)
    return a.isoformat(),b.isoformat()

def normalize_event(raw,cid,recipients,tz):
    if raw.get('status')=='cancelled' or any(x.get('self') and x.get('responseStatus')=='declined' for x in raw.get('attendees',[])):return None
    try:
        start=raw['start'];end=raw['end'];title=raw.get('summary') or '(Untitled calendar event)'
        if 'date' in start:
            a=date.fromisoformat(start['date']);b=date.fromisoformat(end['date'])
            if b<=a:raise ValueError()
            value=a.isoformat();end_value=b.isoformat();all_day=True
        else:
            dt=datetime.fromisoformat(start['dateTime'].replace('Z','+00:00'))
            et=datetime.fromisoformat(end['dateTime'].replace('Z','+00:00'))
            if dt.tzinfo is None or et.tzinfo is None or et<dt:raise ValueError()
            value=dt.astimezone(tz).isoformat(timespec='seconds');end_value=et.astimezone(tz).isoformat(timespec='seconds');all_day=False
        uid=raw.get('iCalUID') or cid+':'+raw['id']
        # Copies of the same invitation across calendars share UID and occurrence start.
        identity=json.dumps([uid,value],ensure_ascii=False)
        eid=hashlib.sha256(identity.encode()).hexdigest()
        return {'id':eid,'title':title,'start':value,'end':end_value,'all_day':all_day,'timezone':tz.key,'recipients':sorted(recipients),'calendar_ids':[cid],'location':str(raw.get('location') or '')}
    except (KeyError,ValueError,TypeError,AttributeError):raise CalendarError('A Google event had invalid dates or identifiers. No partial result will be used.')

class GoogleCalendar:
    def __init__(self,root,session_factory=google_session):
        self.root=Path(root)/'google-calendar'
        self.token=self.root/'token.json'
        self.credentials=self.root/'credentials.json'
        self.session_factory=session_factory
        self.cache=None
    def settings(self):
        return read(self.root/'settings.json',{'mode':'test','timezone':DEFAULT_ZONE,'mappings':{}})
    def catalog(self):
        return read(self.root/'calendars.json',[])
    def status(self):
        return read(self.root/'status.json',{})
    def mode(self):
        return self.settings().get('mode','test')
    def today(self):
        try:return datetime.now(zone(self.settings().get('timezone',DEFAULT_ZONE))).date()
        except CalendarError:
            if self.mode()=='test':return date.today()
            raise
    def discover(self):
        session=self.session_factory(self.token)
        try:items=pages(session,'users/me/calendarList',{'maxResults':250,'showHidden':'true','showDeleted':'false'})
        finally:session.close()
        result=[{'id':x['id'],'name':x.get('summaryOverride') or x.get('summary') or x['id'],'access':x.get('accessRole','')} for x in items if not x.get('deleted')]
        result.sort(key=lambda x:x['name'].casefold())
        private_write(self.root/'calendars.json',result);return result
    def save_settings(self,c,f):
        mode=f.get('mode',['test'])[0]
        if mode not in ('test','live'):raise CalendarError('Choose calendar mode.')
        timezone_name=f.get('timezone',[DEFAULT_ZONE])[0].strip();zone(timezone_name)
        catalog={x['id']:x for x in self.catalog()}
        mappings={}
        for k,ids in f.items():
            if not k.startswith('map:') or not ids:continue
            cid=k[4:]
            if cid not in catalog or catalog[cid]['access'] not in READABLE:raise CalendarError('Calendar is no longer available with event read access.')
            mappings[cid]=list(dict.fromkeys(ids));expand_recipients(c,mappings[cid])
        if mode=='live':
            if not self.token.exists():raise CalendarError('Authorize Google before enabling live mode.')
            mapped_recipients(c,mappings)
        display={}
        previous=self.settings().get('display',{})
        for cid in mappings:
            if 'display:'+cid in f:
                display[cid]=preferences(c,{'missions':f.get('mission:'+cid,[]),'all_day':'all-day:'+cid in f,'show_end_time':'end:'+cid in f,'show_duration':'duration:'+cid in f,'show_location':'location:'+cid in f,'icons':f.get('icons:'+cid,['calendar'])})
            else:display[cid]=preferences(c,previous.get(cid))
        private_write(self.root/'settings.json',{'mode':mode,'timezone':timezone_name,'mappings':mappings,'display':display});self.cache=None
    def label(self):
        return 'Google Calendar (live)' if self.mode()=='live' else 'Test data mode'
    def fetch(self,c,start,end,force=False):
        """End is exclusive. Never return stale or partial data after an error."""
        try:
            settings=self.settings();tz=zone(settings.get('timezone',DEFAULT_ZONE))
            assigned=mapped_recipients(c,settings.get('mappings',{}))
            if not self.token.exists():raise CalendarError('Google authorization is missing. Run python -m homeprint.calendar_auth.')
            if not 1<=(end-start).days<=90:raise CalendarError('Live calendar range must be between 1 and 90 days.')
            display={cid:preferences(c,settings.get('display',{}).get(cid)) for cid in assigned}
            sig=json.dumps([settings.get('timezone',DEFAULT_ZONE),{k:sorted(v) for k,v in assigned.items()},display,mission_targets(c)],sort_keys=True)
            if not force and self.cache and self.cache['sig']==sig and self.cache['start']<=start and self.cache['end']>=end and time.monotonic()-self.cache['time']<CACHE_SECONDS:
                return copy.deepcopy(self.cache['events'])
            # Discard any previous cache before a fresh request.
            self.cache=None
            session=self.session_factory(self.token)
            events={}
            try:
                lo,hi=bounds(start,end,tz)
                for cid,rs in assigned.items():
                    rows=pages(session,'calendars/'+quote(cid,safe='')+'/events',{'timeMin':lo,'timeMax':hi,'timeZone':settings.get('timezone',DEFAULT_ZONE),'singleEvents':'true','showDeleted':'false','maxResults':2500})
                    for raw in rows:
                        e=normalize_event(raw,cid,rs,tz)
                        if e is None:continue
                        add_display(c,e,rs,display[cid])
                        k=e['id']
                        if k in events:
                            old=events[k]
                            # The same event can be visible on multiple shared calendars.
                            if old['title']!=e['title'] or old['end']!=e['end']:
                                raise CalendarError('Conflicting copies of a shared calendar event. Check its calendars before generating missions.')
                            old['recipients']=sorted(set(old['recipients'])|set(e['recipients']));old['calendar_ids']=sorted(set(old['calendar_ids'])|set(e['calendar_ids']))
                            merge_display(old,e)
                        else:events[k]=e
            finally:session.close()
            result=sorted(events.values(),key=lambda e:(e['start'],e['title'],e['id']))
            private_write(self.root/'status.json',{'last_success':stamp(),'from':start.isoformat(),'through':(end-timedelta(days=1)).isoformat(),'count':len(result),'error':''})
            self.cache={'sig':sig,'start':start,'end':end,'time':time.monotonic(),'events':result}
            return copy.deepcopy(result)
        except CalendarError as e:
            self.cache=None
            status=self.status();status.update(error=str(e),last_error=stamp())
            private_write(self.root/'status.json',status)
            raise

def view(c,g,message='',error='',events=None):
    settings=g.settings();catalog=g.catalog();status=g.status()
    out='<h2>Calendars</h2><p>Google Calendar is read-only. Share team and individual calendars with the Google account you authorize. Only selected calendars are queried.</p>'
    if error:out+='<p class="rule-error" role="alert">'+esc(error)+'</p>'
    if message:out+='<p role="status">'+esc(message)+'</p>'
    out+='<div class="panel"><h3>Connection</h3><p>Mode: '+esc(g.label())+'</p><p>Authorization: '+('Token saved (validate using Refresh calendar list)' if g.token.exists() else 'Not connected')+'</p>'
    if status.get('last_success'):out+='<p>Last successful event refresh: '+esc(status['last_success'])+' · '+esc(status.get('from',''))+' to '+esc(status.get('through',''))+' · '+esc(status.get('count',0))+' events</p>'
    if status.get('error'):out+='<p class="rule-error">Last event refresh failed: '+esc(status['error'])+'</p>'
    out+='<p><a href="/calendar-setup">Google setup instructions</a></p><form method="post" action="/calendars"><button name="op" value="discover">Refresh calendar list</button></form></div>'
    out+='<form class="panel" method="post" action="/calendars"><h3>Calendar mappings</h3><label class="control">Household time zone <input name="timezone" required value="'+esc(settings.get('timezone',DEFAULT_ZONE))+'"></label>'
    for x in catalog:
        cid=x['id'];selected=settings.get('mappings',{}).get(cid,[])
        out+='<fieldset class="rule-frame"><legend>'+esc(x['name'])+'</legend>'
        if x['access'] not in READABLE:out+='<p>Not available for event-title reading ('+esc(x['access'])+').</p>'
        else:
            for k,n in [('*','Everyone')]+[(k,name(c,k)) for k in c['recipients']]+[(k,k+' (group)') for k in c.get('groups',{})]:
                out+=f'<label class="control"><input type="checkbox" name="map:{esc(cid)}" value="{esc(k)}" {"checked" if k in selected else ""}>{esc(n)}</label>'
            out+='<p>Leave all unchecked to ignore this calendar.</p>'
            p=preferences(c,settings.get('display',{}).get(cid))
            out+='<input type="hidden" name="display:'+esc(cid)+'" value="1"><p><strong>Automatically include events in:</strong> (no missions = rules only)</p>'
            for mid,label in mission_targets(c):
                out+=f'<label class="control"><input type="checkbox" name="mission:{esc(cid)}" value="{esc(mid)}" {"checked" if mid in p["missions"] else ""}>{esc(label)}</label>'
            for field,label,key in [('all-day','Include all-day events','all_day'),('end','Show end time','show_end_time'),('duration','Show duration','show_duration'),('location','Show location','show_location')]:
                out+=f'<label class="control"><input type="checkbox" name="{field}:{esc(cid)}" value="1" {"checked" if p[key] else ""}>{label}</label>'
            from .icons import picker
            out+=picker(c,'icons:'+cid,p['icons'])

        out+='</fieldset>'
    if not catalog:out+='<p>Authorize Google and refresh the calendar list first.</p>'
    missing=set(settings.get('mappings',{}))-{x['id'] for x in catalog}
    if missing:out+='<p class="rule-error">Some previously mapped calendars are no longer listed. Saving removes their mappings. Review coverage.</p>'
    out+='<fieldset><legend>Default calendar source</legend>'
    for k,n in [('test','Test data'),('live','Live Google Calendar')]:
        out+=f'<label class="control"><input type="radio" name="mode" value="{k}" {"checked" if settings.get("mode","test")==k else ""}>{n}</label>'
    out+='</fieldset><button name="op" value="save">Save mappings</button></form>'
    out+='<form class="panel" method="post" action="/calendars"><h3>Test live event retrieval</h3><label class="control">Starting date <input type="date" name="day" value="'+g.today().isoformat()+'"></label><button name="op" value="test">Fetch next 7 days</button></form>'
    if events is not None:
        out+='<div class="panel"><h3>Retrieved events ('+str(len(events))+')</h3>'
        for e in events:out+='<p><strong>'+esc(e['title'])+'</strong> · '+esc(e['start'])+' · '+esc(', '.join(name(c,r) for r in e['recipients']))+'</p>'
        if not events:out+='<p>Google returned no events in the selected range.</p>'
        out+='</div>'
    return out

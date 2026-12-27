"""Normalize event times and share ordering/formatting between mission renderers."""
import re
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

# Old activities sometimes stored the start time at the beginning of their label.
PREFIX = re.compile(r'^\s*(\d{1,2}:\d{2})(?:\s*(AM|PM))?\s+(?:[-–:]\s*)?(.+)$', re.I)

def split_label(text):
    m = PREFIX.match(text)
    if not m:
        return None, text
    h, minute = map(int, m[1].split(':'))
    if minute > 59 or (m[2] and not 1 <= h <= 12) or (not m[2] and h > 23):
        return None, text
    if m[2]:
        h = h % 12 + (12 if m[2].upper() == 'PM' else 0)
    return f'{h:02}:{minute:02}', m[3]

def clock(value, day):
    """Parse internal time values; accept dated values crossing midnight."""
    if not value or not isinstance(value, str):
        return None
    try:
        if len(value) <= 8 and ':' in value:
            return datetime.combine(day, time.fromisoformat(value))
        if len(value) > 10:
            return datetime.fromisoformat(value)
    except ValueError:
        pass
    return None

def calendar_clock(event, key):
    if not event or event.get('all_day'):
        return None
    value = event.get(key)
    if not isinstance(value, str) or len(value) <= 10:
        return None
    try:
        dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
        if event.get('timezone') and dt.tzinfo:
            dt = dt.astimezone(ZoneInfo(event['timezone']))
        return dt
    except ValueError:
        return None

def plus_minutes(dt, minutes):
    if dt.tzinfo:
        return (dt.astimezone(timezone.utc) + timedelta(minutes=minutes)).astimezone(dt.tzinfo)
    return dt + timedelta(minutes=minutes)

def elapsed(start, end):
    if start.tzinfo and end.tzinfo:
        start, end = start.astimezone(timezone.utc), end.astimezone(timezone.utc)
    elif bool(start.tzinfo) != bool(end.tzinfo):
        return None
    return int((end - start).total_seconds() // 60)

def serialize(dt, day):
    return dt.strftime('%H:%M') if dt.date() == day else dt.strftime('%Y-%m-%d %H:%M')

def event_timing(x, event, day):
    """Return the effective start and enrich a generated copy, never the stored rule."""
    prefix, label = split_label(x['text'])
    explicit = x.get('time_source')
    calendar = explicit == 'calendar' or (explicit is None and event is not None)
    if calendar or explicit != 'none' and (x.get('time') or prefix):
        x['text'] = label
    if calendar:
        start, end = calendar_clock(event, 'start'), calendar_clock(event, 'end')
        # Never fall back to stale manual times for a calendar-driven event.
        for k in ('time', 'end_time', 'duration_minutes'):
            x.pop(k, None)
    else:
        start = clock(x.get('time') or prefix, day) if explicit != 'none' else None
        end = clock(x.get('end_time'), day) if start else None
        if start and end and end <= start:
            end += timedelta(days=1)
        if start and not end and type(x.get('duration_minutes')) is int:
            end = plus_minutes(start, x['duration_minutes'])
    if not start:
        for k in ('time','end_time','duration_minutes'):
            x.pop(k, None)
        if calendar and event and (event.get('all_day') or len(str(event.get('start',''))) == 10):
            x['all_day'] = True
    else:
        x['time'] = serialize(start, day)
        if end:
            duration = elapsed(start, end)
            if duration is not None and duration >= 0:
                x['end_time'] = serialize(end, day)
                x['duration_minutes'] = duration
    return start

def sort_key(item, day):
    if item.get('type') == 'equipment':
        return (2, datetime.min)
    times = [clock(item.get(k), day) for k in ('start_by','ready_by','leave_by','time')]
    times = [t.replace(tzinfo=None) for t in times if t is not None]
    return (1, min(times)) if times else (0, datetime.min)

def format_clock(value, day=None):
    if not value:
        return ''
    day = day or date(2000,1,1)
    dt = clock(value, day)
    if dt is None:
        return str(value)
    label = f'{dt.hour % 12 or 12}:{dt.minute:02} {"AM" if dt.hour < 12 else "PM"}'
    if dt.date() != day:
        label = f'{dt:%a, %b} {dt.day}, {label}'
    return label

def validate_event(o):
    mode = o.get('time_source')
    if mode not in (None, 'calendar', 'manual', 'none'):
        raise ValueError('Choose a valid event time source')
    departure = o.get('departure_mode')
    if departure not in (None, 'none', 'fixed', 'calculated'):
        raise ValueError('Choose a valid departure mode')
    for k in ('time', 'end_time', 'leave_by'):
        if k in o:
            if not isinstance(o[k], str) or not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d', o[k]):
                raise ValueError(k + ' must be HH:MM')
    for k in ('duration_minutes', 'travel_minutes'):
        if k in o and (type(o[k]) is not int or not (1 if k == 'duration_minutes' else 0) <= o[k] <= 10080):
            raise ValueError(k + ' must be a valid whole number of minutes')
    if mode == 'manual' and not o.get('time'):
        raise ValueError('Manual event start time required')
    if mode in ('calendar','none') and any(k in o for k in ('time','end_time','duration_minutes')):
        raise ValueError('Manual times require manual event timing')
    if 'end_time' in o and 'duration_minutes' in o:
        raise ValueError('Enter event end time or duration, not both')
    if ('end_time' in o or 'duration_minutes' in o) and not o.get('time'):
        raise ValueError('Event start time required for end or duration')
    if departure == 'fixed' and not o.get('leave_by'):
        raise ValueError('Fixed departure time required')
    if departure == 'calculated' and 'travel_minutes' not in o:
        raise ValueError('Calculated departure needs travel minutes')
    if departure in ('none','calculated') and 'leave_by' in o:
        raise ValueError('Leave by time requires fixed departure')
    for k in ('show_end_time','show_duration'):
        if k in o and type(o[k]) is not bool:
            raise ValueError(k + ' must be true or false')

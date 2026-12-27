"""Local display preferences; never writes Google Calendar."""
from .missions import definitions, resolve, targets

def defaults(c):
    return {'missions':['morning' if 'morning' in definitions(c) else next(iter(definitions(c)))],
            'all_day':True,'show_end_time':True,'show_duration':False,'show_location':False,'icons':['calendar']}

def preferences(c, value):
    p={**defaults(c),**(value or {})}
    if not isinstance(p['missions'],list):raise ValueError('Calendar missions must be a list')
    resolve(c,p['missions'])
    for k in ('all_day','show_end_time','show_duration','show_location'):
        if type(p[k]) is not bool:raise ValueError('Invalid calendar display setting')
    from .icons import validate_ids
    validate_ids(c,p['icons'])
    return p

def add_display(c,e,recipients,p):
    """Attach per-recipient per-mission options to this source copy."""
    e['auto_display']={}
    if e.get('all_day') and not p['all_day']:return e
    for r in sorted(recipients):
        e['auto_display'][r]={m:{k:p[k] for k in ('show_end_time','show_duration','show_location','icons')}
                              for m in resolve(c,p['missions'])}
    return e

def merge_display(old,new):
    for r,ms in new.get('auto_display',{}).items():
        dest=old.setdefault('auto_display',{}).setdefault(r,{})
        for m,p in ms.items():dest.setdefault(m,p)

def fixture(c,e):
    """Test fixture behaves like a mapped calendar unless explicitly rules-only."""
    if 'auto_display' in e:return e
    from .google_calendar import expand_recipients
    recipients=expand_recipients(c,e.get('recipients') or ['*'])
    copy=dict(e)
    return add_display(c,copy,recipients,preferences(c,e.get('display')))

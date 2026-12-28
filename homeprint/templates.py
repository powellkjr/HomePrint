import html
from datetime import date
from .recipients import name
from .timing import sort_key, format_clock
from . import icons, layouts

def esc(x):return html.escape(str(x))

def date_label(value):
    if not value:return ''
    try:d=date.fromisoformat(value)
    except (ValueError,TypeError):return str(value)
    return f'{d:%A, %B} {d.day}, {d.year}'

def receipt(m,c):
    """Common receipt content for browser and PDF."""
    rows=[];equipment=False; layout=layouts.for_document(c,m)
    try:day=date.fromisoformat(m['date'])
    except (KeyError,ValueError,TypeError):day=date(2000,1,1)
    ordered=sorted(enumerate(m['items']),key=lambda v:sort_key(v[1],day))
    for i,x in ordered:
        start=format_clock(x.get('time'),day)
        end=format_clock(x.get('end_time'),day) if x.get('show_end_time',True) else ''
        timing=start+(' – '+end if start and end else '')
        if x.get('all_day'):timing='All day'
        lines=[(timing+' '+x['text']).strip()]
        if x.get('show_duration') and x.get('duration_minutes') is not None:
            lines.append('Duration: '+str(x['duration_minutes'])+' min')
        for label,key in [('Start by','start_by'),('Ready by','ready_by'),('Leave by','leave_by')]:
            if x.get(key):lines.append(label+': '+format_clock(x[key],day))
        if 'travel_minutes' in x:lines.append('Travel time: '+str(x['travel_minutes'])+' min')
        if x.get('location'):lines.append('Location: '+str(x['location']))
        section=''
        if x.get('type')=='equipment' and not equipment:section='Equipment';equipment=True
        rows.append({'lines':lines,'checkbox':bool(x.get('checkbox')),'section':section,'index':i,'bold':x.get('type')=='ticket_title','icons':icons.for_item(c,x) if not m.get('atomic') or 'icons' in x else []})
    for row in rows:
        item=m['items'][row['index']]
        if item.get('type')=='equipment' and not layout['show_equipment_icons']:row['icons']=[]
        if not layout['show_text'] and row['icons'] and item.get('type') not in ('event','ticket_title') and not any(item.get(k) for k in ('time','ready_by','start_by','leave_by','location')):row['lines']=row['lines'][1:]
        if not layout['show_checkboxes']:row['checkbox']=False
    parts=[m.get('subtitle',''),name(c,m['recipient']) if m.get('recipient') else '',date_label(m.get('date'))]
    if m.get('mission') and m.get('date') and m.get('recipient'):
        return {'title':f"{name(c,m['recipient'])} - {day:%A} - {day.isoformat()}",'subtitle':m['title'],'rows':rows,'layout':layout}
    return {'title':m['title'],'subtitle':' · '.join(x for x in parts if x),'rows':rows,'layout':layout}

def preview(m,c,highlight=None):
    r=receipt(m,c);parts=[]; l=r['layout']
    for row in r['rows']:
        item=m['items'][row['index']]
        marked=highlight and (highlight in item.get('sources',[]) or highlight in item.get('trigger_chain',[]))
        if item.get('session_boxes'):
            parts.append('<div class="session-boxes">'+''.join('<span>'+esc(n)+'</span>' for n in item['session_boxes'])+'</div>');continue
        if row['section']:parts.append('<div class="receipt-section">'+esc(row['section'])+'</div>')
        parts.append('<div class="receipt-item'+(' preview-highlight' if marked else '')+(' receipt-bold' if row['bold'] else '')+'">'+('<span class="receipt-check"></span>' if row['checkbox'] else '')+('<span class="receipt-icons">'+''.join(icons.markup(c,k,30,decorative=True) for k in row['icons'])+'</span>' if row['icons'] else '')+'<div>'+'<br>'.join(esc(line).replace('\n','<br>') for line in row['lines'])+'</div></div>')
    style=f'--hp-icon:{l["icon_mm"]}mm;--hp-text:{l["text_pt"]}pt;--hp-check:{l["checkbox_pt"]}pt;--hp-space:{l["spacing_pt"]}pt'
    return f'<article class="receipt layout-{l["position"]} {"no-dividers" if not l["show_dividers"] else ""}" style="{style}"><h2>'+esc(r['title'])+'</h2><p class="receipt-subtitle">'+esc(r['subtitle'])+'</p>'+''.join(parts)+'</article>'

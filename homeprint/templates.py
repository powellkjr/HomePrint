import html
from datetime import date
from .recipients import name

def esc(x):return html.escape(str(x))

def date_label(value):
    if not value:return ''
    try:d=date.fromisoformat(value)
    except (ValueError,TypeError):return str(value)
    return f'{d:%A, %B} {d.day}, {d.year}'

def receipt(m,c):
    """Common receipt content for browser and PDF."""
    rows=[];equipment=False
    ordered=sorted(enumerate(m['items']),key=lambda v:v[1].get('type')=='equipment')
    for i,x in ordered:
        lines=[(str(x.get('time',''))+' '+x['text']).strip()]
        for label,key in [('Start by','start_by'),('Ready by','ready_by')]:
            if x.get(key):lines.append(label+': '+str(x[key]))
        section=''
        if x.get('type')=='equipment' and not equipment:section='Equipment';equipment=True
        rows.append({'lines':lines,'checkbox':bool(x.get('checkbox')),'section':section,'index':i,'bold':x.get('type')=='ticket_title'})
    parts=[m.get('subtitle',''),name(c,m['recipient']) if m.get('recipient') else '',date_label(m.get('date'))]
    return {'title':m['title'],'subtitle':' · '.join(x for x in parts if x),'rows':rows}

def preview(m,c,highlight=None):
    r=receipt(m,c);parts=[]
    for row in r['rows']:
        item=m['items'][row['index']]
        marked=highlight and (highlight in item.get('sources',[]) or highlight in item.get('trigger_chain',[]))
        if row['section']:parts.append('<div class="receipt-section">'+esc(row['section'])+'</div>')
        parts.append('<div class="receipt-item'+(' preview-highlight' if marked else '')+(' receipt-bold' if row['bold'] else '')+'">'+('<span class="receipt-check"></span>' if row['checkbox'] else '')+'<div>'+'<br>'.join(esc(line).replace('\n','<br>') for line in row['lines'])+'</div></div>')
    return '<article class="receipt"><h2>'+esc(r['title'])+'</h2><p class="receipt-subtitle">'+esc(r['subtitle'])+'</p>'+''.join(parts)+'</article>'

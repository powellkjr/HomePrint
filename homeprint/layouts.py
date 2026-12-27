"""Validated recipient receipt presentation, shared by HTML and PDF."""
DEFAULT={'icon_mm':8,'text_pt':10,'checkbox_pt':8,'spacing_pt':7,'position':'left','show_text':True,'show_equipment_icons':True,'show_dividers':True,'show_checkboxes':True}
RANGES={'icon_mm':(4,16),'text_pt':(8,18),'checkbox_pt':(6,18),'spacing_pt':(3,18)}
FLAGS=('show_text','show_equipment_icons','show_dividers','show_checkboxes')
def normalize(value):
    if not isinstance(value,dict):raise ValueError('Layout must be an object')
    result=dict(DEFAULT)
    for k,(lo,hi) in RANGES.items():
        v=value.get(k,result[k])
        if type(v) is not int or not lo<=v<=hi:raise ValueError(f'{k} must be {lo} to {hi}')
        result[k]=v
    for k in FLAGS:
        v=value.get(k,result[k])
        if type(v) is not bool:raise ValueError(f'{k} must be boolean')
        result[k]=v
    result['position']=value.get('position','left')
    if result['position'] not in ('left','above'):raise ValueError('Invalid icon position')
    return result

def for_document(c,m):
    p=c.get('recipients',{}).get(m.get('recipient'),{})
    return normalize(p.get('layout',{})) if isinstance(p,dict) and not m.get('atomic') else dict(DEFAULT)

def from_form(f):
    return normalize(dict({k:int(f[k][0]) for k in RANGES},position=f['position'][0],**{k:f.get(k)==['1'] for k in FLAGS}))

def editor(value):
    v=normalize(value); out='<fieldset class="layout-editor"><legend>Mission layout</legend>'
    labels={'icon_mm':'Icon size (mm)','text_pt':'Text size (pt)','checkbox_pt':'Checkbox size (pt)','spacing_pt':'Row spacing (pt)'}
    for k,(lo,hi) in RANGES.items():out+=f'<label>{labels[k]} <input type="number" name="{k}" min="{lo}" max="{hi}" value="{v[k]}" required></label>'
    out+='<label>Icon position <select name="position">'+''.join(f'<option value="{k}" {"selected" if v["position"]==k else ""}>{k.title()}</option>' for k in ('left','above'))+'</select></label>'
    for k in FLAGS:out+=f'<label><input type="checkbox" name="{k}" value="1" {"checked" if v[k] else ""}>{k.replace("_"," ").capitalize()}</label>'
    return out+'<div class="layout-sample"></div></fieldset>'

"""Original monochrome pictograms; custom SVG/PNG normalized to safe PNG data."""
import base64, binascii, html, io, re, copy, uuid
from functools import lru_cache
from PIL import Image, ImageDraw

# Coordinates in a 64-point square. The same primitives define SVG and PNG.
def L(*p):return ('line',p)
def R(x,y,a,b):return ('rect',(x,y,a,b))
def C(x,y,r):return ('circle',(x,y,r))
def P(*p):return ('polygon',p)
ART={
 'bed':('Make bed', [L(5,54,5,24,5,48,59,48,59,54),R(5,34,59,47),R(9,25,24,34),L(24,34,24,29,55,29,59,34)]),
 'toothbrush':('Brush teeth',[R(27,5,36,58),R(15,5,27,24),L(15,10,27,10),L(15,15,27,15),L(15,20,27,20),L(31,30,31,50)]),
 'toothpaste':('Toothpaste',[P(20,9,44,9,40,47,24,47,20,9),R(24,47,40,57),L(23,23,41,23),L(26,30,38,30)]),
 'bath':('Bath',[L(5,29,5,39,11,49,53,49,59,39,59,29,5,29),L(12,49,9,55),L(52,49,55,55),L(16,29,16,12,22,8,28,12,28,17),C(42,20,4),C(52,13,3)]),
 'shirt':('Clothing',[P(21,8,12,12,3,27,15,34,20,24,20,57,44,57,44,24,49,34,61,27,52,12,43,8,39,15,25,15,21,8)]),
 'backpack':('Backpack',[R(12,18,52,57),L(24,18,24,8,40,8,40,18),R(19,35,45,50),L(12,24,5,28,5,49,12,52),L(52,24,59,28,59,49,52,52)]),
 'meal':('Meal or breakfast',[C(32,32,16),C(32,32,10),L(5,6,5,25,10,30,10,58),L(10,6,10,25),L(15,6,15,25,10,30),L(55,6,48,20,48,34,55,34,55,58)]),
 'book':('Reading',[L(32,14,9,8,4,12,4,52,32,57,60,52,60,12,55,8,32,14,32,57),L(11,22,25,26),L(39,26,53,22),L(11,34,25,38),L(39,38,53,34)]),
 'music':('Music',[C(17,47,9),C(45,39,9),L(26,47,26,14,54,6,54,39),L(26,22,54,14)]),
 'violin':('Violin or viola',[P(32,7,36,13,34,29,44,24,51,31,48,39,54,47,49,56,32,60,15,56,10,47,16,39,13,31,20,24,30,29,28,13,32,7),L(32,13,32,54),L(43,18,59,53)]),
 'sports':('Sports or exercise',[R(6,24,15,40),R(15,19,23,45),R(41,19,49,45),R(49,24,58,40),L(23,32,41,32)]),
 'ball':('Ball',[C(32,32,25),P(32,20,43,28,39,41,25,41,21,28,32,20),L(32,7,32,20),L(43,28,56,22),L(39,41,47,53),L(25,41,17,53),L(21,28,8,22)]),
 'dog':('Pet care',[C(18,19,7),C(32,13,7),C(46,19,7),C(11,35,6),P(19,49,23,38,32,31,41,38,45,49,40,56,32,53,24,56,19,49)]),
 'trash':('Trash',[L(10,15,54,15),R(17,18,47,56),L(23,15,23,8,41,8,41,15),L(26,24,26,49),L(38,24,38,49)]),
 'laundry':('Laundry',[R(8,7,56,58),L(8,19,56,19),C(32,39,14),L(20,40,27,34,36,44,44,38),C(47,13,2)]),
 'car':('Car or travel',[P(7,29,16,12,48,12,57,29,60,35,60,48,4,48,4,35,7,29),L(8,29,56,29),C(15,49,5),C(49,49,5),L(9,38,17,38),L(47,38,55,38)]),
 'calendar':('Calendar event',[R(8,12,56,57),L(8,23,56,23),L(20,6,20,18),L(44,6,44,18),R(18,31,27,40),R(36,31,45,40),R(18,44,27,51)]),
 'task':('Task',[R(12,8,52,58),L(22,8,22,4,42,4,42,8),L(20,25,25,30,34,20),L(37,27,45,27),L(20,42,25,47,34,37),L(37,44,45,44)]),
 'shoes':('Shoes',[P(8,15,24,15,26,34,43,38,55,43,58,52,6,52,6,36,8,15),L(27,35,35,32),L(32,39,40,36),L(7,46,55,46)]),
 'water':('Water bottle',[R(24,6,40,14),P(24,14,24,20,18,28,18,54,22,58,42,58,46,54,46,28,40,20,40,14),L(18,34,46,34),L(18,45,46,45)]),
 'school':('School',[P(5,25,32,6,59,25,59,57,5,57,5,25),R(25,38,39,57),R(12,31,21,40),R(43,31,52,40),C(32,21,5)]),
 'clean':('Cleaning',[L(45,5,25,34),P(25,34,15,30,5,50,25,60,38,41,25,34),L(14,37,7,51),L(21,40,14,54),L(28,43,21,57)]),
 'birthday':('Birthday cake',[R(8,33,56,53),L(8,39,16,43,24,39,32,43,40,39,48,43,56,39),L(19,33,19,19),L(32,33,32,15),L(45,33,45,19),C(19,14,3),C(32,10,3),C(45,14,3)]),
 'dentist':('Dentist',[P(32,13,21,8,11,13,8,25,14,38,17,54,24,58,29,40,35,40,40,58,47,54,50,38,56,25,53,13,43,8,32,13)]),
}

def svg(key):
    label,shapes=ART[key]
    parts=[]
    for kind,v in shapes:
        if kind=='circle':parts.append(f'<circle cx="{v[0]}" cy="{v[1]}" r="{v[2]}"/>')
        elif kind=='rect':parts.append(f'<rect x="{v[0]}" y="{v[1]}" width="{v[2]-v[0]}" height="{v[3]-v[1]}"/>')
        else:parts.append(f'<{"polygon" if kind=="polygon" else "polyline"} points="'+ ' '.join(f'{a},{b}' for a,b in zip(v[::2],v[1::2]))+'"/>')
    return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" fill="none" stroke="black" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round">' + ''.join(parts)+'</svg>'

@lru_cache(maxsize=64)
def builtin_png(key):
    im=Image.new('1',(128,128),1);d=ImageDraw.Draw(im)
    for kind,v in ART[key][1]:
        a=tuple(x*2 for x in v)
        if kind=='circle':
            x,y,r=a;d.ellipse((x-r,y-r,x+r,y+r),outline=0,width=7)
        elif kind=='rect':d.rectangle(a,outline=0,width=7)
        else:
            points=list(zip(a[::2],a[1::2]))
            if kind=='polygon':points.append(points[0])
            d.line(points,fill=0,width=7,joint='curve')
    b=io.BytesIO();im.save(b,format='PNG');return b.getvalue()

def catalog(c):
    return [(k,v[0]) for k,v in ART.items()]+[(k,v['name']) for k,v in c.get('icons',{}).items()]

def validate_ids(c,ids):
    if not isinstance(ids,list) or len(ids)>3 or any(not isinstance(i,str) for i in ids) or len(ids)!=len(set(ids)):
        raise ValueError('Choose up to three distinct icons')
    known=set(ART)|set(c.get('icons',{}))
    if set(ids)-known:raise ValueError('Unknown icon: '+', '.join(sorted(set(ids)-known)))
    return ids

def png(c,key):
    if key in ART:return builtin_png(key)
    return base64.b64decode(c['icons'][key]['png'],validate=True)

def uri(c,key):
    return 'data:image/png;base64,'+base64.b64encode(png(c,key)).decode()

def markup(c,key,size=32,decorative=False):
    if key not in ART and key not in c.get('icons',{}):return ''
    label='' if decorative else dict(catalog(c))[key]
    return f'<img class="hp-icon" src="{uri(c,key)}" alt="{html.escape(label,quote=True)}" width="{size}" height="{size}">'

def normalize_png(data):
    if len(data)>500000:raise ValueError('Icon file is too large')
    with Image.open(io.BytesIO(data)) as original:
        if original.format!='PNG' or max(original.size)>2048 or min(original.size)<1:raise ValueError('Use a PNG up to 2048 pixels per side')
        original.load()
        rgba=original.convert('RGBA')
        white=Image.new('RGBA',rgba.size,'white');white.alpha_composite(rgba)
        gray=white.convert('L');gray.thumbnail((120,120),Image.Resampling.LANCZOS)
        canvas=Image.new('L',(128,128),255)
        canvas.paste(gray,((128-gray.width)//2,(128-gray.height)//2))
        out=canvas.point(lambda v:0 if v<160 else 255,mode='1')
        if out.getextrema()[0]!=0:raise ValueError('No visible dark marks in icon')
        b=io.BytesIO();out.save(b,format='PNG');return b.getvalue()

def validate(c):
    custom=c.get('icons',{})
    if not isinstance(custom,dict) or len(custom)>50:raise ValueError('Up to 50 custom icons are supported')
    for key,v in custom.items():
        if not re.fullmatch(r'custom_[A-Za-z0-9_-]+',key) or not isinstance(v,dict) or not isinstance(v.get('name'),str) or not 1<=len(v['name'].strip())<=80:raise ValueError('Invalid custom icon')
        try:
            raw=base64.b64decode(v['png'],validate=True)
            if len(raw)>8192:raise ValueError()
            with Image.open(io.BytesIO(raw)) as im:
                if im.format!='PNG' or im.size!=(128,128) or im.mode!='1':raise ValueError()
                im.verify()
        except (KeyError,ValueError,TypeError,OSError,binascii.Error):raise ValueError('Invalid monochrome icon PNG')
    for r in c.get('rules',[]):
        for o in r.get('outputs',[]): 
            if 'icons' in o:validate_ids(c,o['icons'])
        for o in r.get('equipment_options',{}).values():
            if 'icons' in o:validate_ids(c,o['icons'])
    for o in c.get('equipment',{}).values():
        if 'icons' in o:validate_ids(c,o['icons'])
    for o in c.get('tickets',[]):
        if 'icons' in o:validate_ids(c,o['icons'])
    return c

def guess(text,kind):
    s=text.casefold()
    for words,key in [(['brush teeth','brush your teeth','toothbrush'],'toothbrush'),(['toothpaste'],'toothpaste'),(['make bed','make your bed','make the bed'],'bed'),(['bath','shower'],'bath'),(['shirt','get dressed','clothes'],'shirt'),(['backpack','school bag'],'backpack'),(['breakfast','lunch','dinner','eat','snack'],'meal'),(['viola','violin'],'violin'),(['music','piano'],'music'),(['kidstrong','kid strong','exercise','gym'],'sports'),(['soccer','basketball'],'ball'),(['birthday'],'birthday'),(['dentist'],'dentist'),(['read','book'],'book'),(['laundry'],'laundry'),(['trash','garbage'],'trash'),(['dog','pet'],'dog'),(['shoes'],'shoes'),(['water bottle'],'water'),(['school'],'school'),(['clean','sweep'],'clean'),(['car','travel'],'car')]:
        if any(re.search(r'\b'+re.escape(w)+r'\b',s) for w in words):return [key]
    return ['calendar' if kind=='event' else 'task']

def for_item(c,item):
    if 'icons' in item:
        ids=item['icons']
        if isinstance(ids,list):
            return [k for k in ids[:3] if isinstance(k,str) and (k in ART or k in c.get('icons',{}))]
    return guess(item.get('text',''),item.get('type'))

def picker(c,field,selected):
    e=lambda v:html.escape(str(v),quote=True)
    out='<details class="icon-picker"><summary>Choose icons (up to 3)</summary><input type="search" placeholder="Search icons" oninput="for(const x of this.nextElementSibling.children)x.hidden=!x.textContent.toLowerCase().includes(this.value.toLowerCase())"><div class="icon-choices">'
    for key,label in catalog(c):
        out+=f'<label><input type="checkbox" name="{e(field)}" value="{e(key)}" {"checked" if key in selected else ""}>{markup(c,key)}{e(label)}</label>'
    return out+'</div></details>'

def change(c,f):
    c=copy.deepcopy(c); name=f.get('name',[''])[0].strip()
    if not 1<=len(name)<=80:raise ValueError('Enter an icon name (1 to 80 characters)')
    raw=f.get('png',[''])[0]
    try:data=base64.b64decode(raw,validate=True)
    except (ValueError,binascii.Error):raise ValueError('Choose an SVG or PNG first')
    key='custom_'+uuid.uuid4().hex[:12]
    try:normalized=normalize_png(data)
    except (OSError,Image.DecompressionBombError):raise ValueError('Cannot decode this PNG icon')
    c.setdefault('icons',{})[key]={'name':name,'png':base64.b64encode(normalized).decode()}
    return validate(c)

def view(c):
    from pathlib import Path
    e=lambda v:html.escape(str(v),quote=True)
    out='<h2>Icons</h2><p>High contrast pictures for receipts. Assign icons in Rules, Equipment or Calendars. Existing routine text receives a suggested icon automatically.</p><form class="panel" method="post" action="/icons" id="icon-upload"><label>Name <input required maxlength="80" name="name"></label><label>SVG or PNG <input required type="file" id="icon-file" accept=".svg,.png,image/svg+xml,image/png"></label><input type="hidden" name="png" id="icon-png"><p id="icon-status" role="status"></p><img id="icon-preview" width="80" height="80" hidden alt="Monochrome preview"><button id="icon-save" disabled>Save custom icon</button></form><input type="search" placeholder="Search icon library" oninput="for(const x of this.nextElementSibling.children)x.hidden=!x.textContent.toLowerCase().includes(this.value.toLowerCase())"><div class="icon-choices">'
    for key,label in catalog(c):
        link=('<a download="'+key+'.svg" href="data:image/svg+xml;base64,'+base64.b64encode(svg(key).encode()).decode()+'">SVG</a>') if key in ART else ''
        out+=f'<div>{markup(c,key,48)}<span>{e(label)}</span><small>{e(key)}</small>{link}</div>'
    return out+'</div><script>'+Path(__file__).with_name('icons.js').read_text(encoding='utf-8')+'</script>'

"""Letter PDF imposition. Dimensions in points; one receipt is 80 mm wide."""
import io
from .templates import receipt
from . import icons
MM=72/25.4
WIDTH=80*MM
MARGIN=18
PAD=4*MM
FONT=10
LEADING=13
ICON=8*MM
ICON_GAP=3

def make_pdf(documents,config):
    try:
        from reportlab.pdfgen import canvas
        from reportlab.pdfbase.pdfmetrics import stringWidth
        from reportlab.pdfbase import pdfmetrics
        from reportlab.lib.utils import ImageReader
        from reportlab.pdfbase.ttfonts import TTFont
        import reportlab, pathlib
    except ImportError:
        raise ValueError('PDF support needs ReportLab. Run: python -m pip install reportlab')
    if not documents:raise ValueError('No missions to print')
    fonts=pathlib.Path(reportlab.__file__).parent/'fonts'
    for alias,file in [('HP','Vera.ttf'),('HPBold','VeraBd.ttf')]:
        if alias not in pdfmetrics.getRegisteredFontNames():pdfmetrics.registerFont(TTFont(alias,str(fonts/file)))
    def wrap(text,w,font='HP',size=FONT):
        # Character-safe wrapping also covers very long unbroken strings.
        result=[]
        for line in str(text).splitlines() or ['']:
            current=''
            for word in line.split():
                trial=(current+' '+word).strip()
                if stringWidth(trial,font,size)<=w:current=trial;continue
                if current:result.append(current);current=''
                for char in word:
                    if stringWidth(current+char,font,size)>w:
                        result.append(current);current=''
                    current+=char
            result.append(current)
        return result
    def prepare(d):
        r=receipt(d,config); head=wrap(r['title'],WIDTH-2*PAD,'HPBold',14); sub=wrap(r['subtitle'],WIDTH-2*PAD); rows=[]
        for row in r['rows']:
            ids=row['icons']
            iw=len(ids)*(ICON+ICON_GAP)
            lines=[l for x in row['lines'] for l in wrap(x,WIDTH-2*PAD-(15 if row['checkbox'] else 0)-iw,'HPBold' if row['bold'] else 'HP')]
            body=max(len(lines)*LEADING,ICON if ids else 0)
            rows.append((lines,row['checkbox'],body+7+(20 if row['section'] else 0),row['section'],row['bold'],ids,body))
        return head,sub,rows,d.get('atomic',False)
    prepared=[prepare(d) for d in documents]
    def header_height(head,sub):return 2*PAD+17*len(head)+LEADING*len(sub)+6
    def plan(w,h):
        maxh=h-2*MARGIN; cols=int((w-2*MARGIN)//WIDTH); fragments=[]; splits=0
        for head,sub,rows,atomic in prepared:
            # continuation heading is repeated; no individual item can be split
            pos=0; part=1
            while True:
                title=head if part==1 else head+[f'(continued {part})']
                hh=header_height(title,sub); take=[]; height=hh
                if hh>maxh:return None
                while pos<len(rows) and height+rows[pos][2]<=maxh:
                    take.append(rows[pos]);height+=rows[pos][2];pos+=1
                if pos<len(rows) and (not take or atomic):return None
                fragments.append((height,title,sub,take))
                if pos==len(rows):break
                splits+=1;part+=1
        # First-fit decreasing packs whole receipts and shares column edges.
        pages=[]
        for f in sorted(fragments,key=lambda x:-x[0]):
            dest=None
            for page in pages:
                for col in page:
                    if sum(x[0] for x in col)+f[0]<=maxh+1e-7:dest=col;break
                if dest is not None:break
            if dest is None:
                pages.append([[] for _ in range(cols)]);dest=pages[-1][0]
            dest.append(f)
        return (len(pages),splits,w,h,pages)
    options=[x for x in (plan(792,612),plan(612,792)) if x]
    if not options:raise ValueError('An individual task or heading is too tall for a Letter sheet. Shorten it before printing.')
    _,_,w,h,pages=min(options,key=lambda x:(x[0],x[1]))
    buf=io.BytesIO(); pdf=canvas.Canvas(buf,pagesize=(w,h))
    pdf.setTitle('HomePrint missions')
    for page in pages:
        x0=(w-len(page)*WIDTH)/2; edges=set()
        for i,col in enumerate(page):
            x=x0+i*WIDTH;y=h-MARGIN
            for height,head,sub,rows in col:
                bottom=y-height
                for a,b,c,d in [(x,y,x+WIDTH,y),(x,bottom,x+WIDTH,bottom),(x,bottom,x,y),(x+WIDTH,bottom,x+WIDTH,y)]:
                    edges.add((round(a,4),round(b,4),round(c,4),round(d,4)))
                cursor=y-PAD
                pdf.setFillColorRGB(0,0,0)
                pdf.setFont('HPBold',14)
                for line in head:cursor-=17;pdf.drawCentredString(x+WIDTH/2,cursor,line)
                pdf.setFont('HP',FONT)
                for line in sub:cursor-=LEADING;pdf.drawCentredString(x+WIDTH/2,cursor,line)
                cursor-=6;pdf.setDash();pdf.setLineWidth(.6);pdf.line(x+PAD,cursor,x+WIDTH-PAD,cursor)
                for lines,check,_,section,bold,ids,body in rows:
                    if section:
                        cursor-=15;pdf.setFont('HPBold',FONT);pdf.drawString(x+PAD,cursor,section);cursor-=5
                    pdf.setFont('HPBold' if bold else 'HP',FONT)
                    top=cursor
                    cursor-=LEADING
                    offset=15 if check else 0
                    if check:pdf.rect(x+PAD,cursor-1,8,8,stroke=1,fill=0)
                    for key in ids:
                        pdf.drawImage(ImageReader(io.BytesIO(icons.png(config,key))),x+PAD+offset,top-ICON,ICON,ICON)
                        offset+=ICON+ICON_GAP
                    for j,line in enumerate(lines):
                        if j:cursor-=LEADING
                        pdf.drawString(x+PAD+offset,cursor,line)
                    cursor=top-body-7
                y=bottom
        # Merge collinear shared edges so nothing is drawn twice.
        groups={}
        for a,b,c,d in edges:
            key=('h',b) if b==d else ('v',a)
            groups.setdefault(key,[]).append((min(a,c),max(a,c)) if b==d else (min(b,d),max(b,d)))
        pdf.setDash(1,2);pdf.setLineWidth(.55);pdf.setStrokeGray(.35)
        for (axis,k),intervals in groups.items():
            merged=[]
            for lo,hi in sorted(intervals):
                if merged and lo<=merged[-1][1]+.001:merged[-1][1]=max(hi,merged[-1][1])
                else:merged.append([lo,hi])
            for lo,hi in merged:
                if axis=='h':pdf.line(lo,k,hi,k)
                else:pdf.line(k,lo,k,hi)
        pdf.showPage()
    pdf.save();return buf.getvalue()

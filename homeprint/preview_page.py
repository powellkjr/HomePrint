from html import escape
from .missions import targets
from .recipients import name,enabled

def controls(c,today,choices=None,sources=None):
    people='<option value="*">All recipients</option>'+''.join(f'<option value="{escape(k,quote=True)}">{escape(name(c,k))}</option>' for k in c['recipients'] if enabled(c,k))
    ms='<option value="*">All missions</option>'+''.join(f'<option value="{escape(k,quote=True)}" {"selected" if k=="morning" else ""}>{escape(v)}</option>' for k,v in targets(c))
    return '''<form class="panel compact-preview" id="mission-controls" method="post" action="/generate">
    <div class="preview-date"><button type="button" id="prev">&lt; PREV</button><div><strong id="weekday"></strong><input type="date" required name="day" aria-label="Mission date" value="'''+escape(today)+'''"></div><button type="button" id="next">NEXT &gt;</button><button type="button" id="today">Today</button></div>
    <div class="preview-filters"><label>Recipient <select name="recipient">'''+people+'''</select></label><label>Mission <select name="mission_choice">'''+ms+'''</select></label><button type="button" id="print-preview" disabled>Print PDF</button><button type="submit" title="Refresh calendar and missions">Refresh</button></div>
    </form><p id="preview-status" role="status"></p><div id="mission-output"></div><script>
const form=document.getElementById('mission-controls'), day=form.elements.day, initial=day.value, output=document.getElementById('mission-output'), status=document.getElementById('preview-status'), printButton=document.getElementById('print-preview');let seq=0;
async function refresh(){const n=++seq;output.replaceChildren();printButton.disabled=true;status.textContent='Loading preview…';if(!day.value){status.textContent='Choose a date';return;}document.getElementById('weekday').textContent=new Date(day.value+'T00:00:00Z').toLocaleDateString('en-US',{weekday:'long',timeZone:'UTC'});try{const r=await fetch('/preview-fragment',{method:'POST',body:new URLSearchParams(new FormData(form))});const data=await r.json();if(n!==seq)return;if(!r.ok)throw Error(data.error);output.innerHTML=data.html;printButton.disabled=!output.querySelector('form[action="/pdf"]');status.textContent='';}catch(e){if(n===seq)status.textContent=e.message;}}
function shift(n){const d=new Date((day.value||initial)+'T00:00:00Z');d.setUTCDate(d.getUTCDate()+n);day.value=d.toISOString().slice(0,10);refresh();}
document.getElementById('prev').onclick=()=>shift(-1);document.getElementById('next').onclick=()=>shift(1);document.getElementById('today').onclick=()=>{day.value=initial;refresh();};printButton.onclick=()=>output.querySelector('form[action="/pdf"]')?.requestSubmit();form.onchange=refresh;form.onsubmit=e=>{e.preventDefault();refresh();};refresh();</script>'''

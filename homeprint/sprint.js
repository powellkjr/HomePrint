(()=>{
 const buttons=[...document.querySelectorAll('.sprint-toggle')], byId=new Map(buttons.map(b=>[b.dataset.id,b]));
 const selected=new Set();try{for(const id of JSON.parse(sessionStorage.getItem('homeprint-sprint')||'[]'))if(byId.has(id))selected.add(id)}catch(e){}
 const cards=document.getElementById('sprint-cards'), total=document.getElementById('sprint-total'), status=document.getElementById('sprint-status'), print=document.getElementById('sprint-print'), sheet=document.getElementById('sheet-preview'), frame=document.getElementById('sheet-frame');let url=null,busy=false;
 function clearFrame(){frame.replaceChildren();if(url){URL.revokeObjectURL(url);url=null}}
 function refresh(){clearFrame();cards.replaceChildren();let mins=0;
  for(const b of buttons){const yes=selected.has(b.dataset.id);b.textContent=yes?'✓':'▤';b.title=yes?'Remove from Bulk':'Add to Bulk';b.setAttribute('aria-label',b.title);b.classList.toggle('sprint-selected',yes);b.setAttribute('aria-pressed',String(yes));b.disabled=busy;}
  for(const id of selected){mins+=Number(byId.get(id).dataset.minutes);cards.append(document.getElementById('sprint-'+id).content.cloneNode(true))}
  total.textContent=selected.size?selected.size+' tickets · '+Math.floor(mins/60)+' hr '+mins%60+' min estimated':'No tickets selected.';
  sheet.disabled=print.disabled=busy||!selected.size;try{sessionStorage.setItem('homeprint-sprint',JSON.stringify([...selected]))}catch(e){}
 }
 for(const b of buttons)b.onclick=()=>{if(selected.has(b.dataset.id))selected.delete(b.dataset.id);else selected.add(b.dataset.id);status.textContent='';refresh()};
 for(const b of document.querySelectorAll('.group-add'))b.onclick=()=>{if(busy)return;for(const id of JSON.parse(b.dataset.members))if(byId.has(id))selected.add(id);refresh()};
 async function request(close){busy=true;refresh();status.textContent=close?'Creating PDF and closing tickets…':'Preparing letter sheets…';
  try{
   const selection=[...selected].map(id=>({id,token:byId.get(id).dataset.token}));
   const r=await fetch(close?'/sprint-print':'/sprint-preview',{method:'POST',body:new URLSearchParams({selection:JSON.stringify(selection)})});
   if(!r.ok)throw Error((await r.json()).error);
   const blob=await r.blob();url=URL.createObjectURL(blob);
   if(close){const a=document.createElement('a');a.href=url;a.download='HomePrint-sprint.pdf';document.body.append(a);a.click();a.remove();selected.clear();try{sessionStorage.removeItem('homeprint-sprint')}catch(e){}status.textContent='Tickets closed. If the download failed, reprint the sprint from Closed tickets.';setTimeout(()=>location.reload(),1200);return}
   const iframe=document.createElement('iframe');iframe.className='sprint-sheet';iframe.title='Packed Letter PDF preview';iframe.src=url;frame.append(iframe);status.textContent='Letter sheets ready. Print at actual size (100%).';
  }catch(e){status.textContent=e.message}
  busy=false;for(const b of buttons)b.disabled=false;sheet.disabled=print.disabled=!selected.size;
 }
 const filter=document.getElementById('ticket-filters');
 if(filter){const c=JSON.parse(filter.dataset.config), rows=buttons.map(b=>b.closest('.ticket-compact'));const controls={};
 const make=(key,label,options)=>{const wrap=document.createElement('label');wrap.textContent=label+' ';const e=document.createElement('select');for(const [v,n] of options)e.add(new Option(n,v));wrap.append(e);filter.append(wrap);controls[key]=e;return e};
 const loc=make('location','Location',[['*','All locations'],['none','No location'],...Object.entries(c.locations).map(([k,v])=>['id:'+k,v.name]),...Object.entries(c.location_groups).map(([k,v])=>['group:'+k,v.name+' (group)'])]);
 const rec=make('recipient','Assigned',[['*','Anyone'],['none','Unassigned'],...Object.entries(c.recipients).map(([k,v])=>['id:'+k,v]),...Object.keys(c.groups).map(k=>['group:'+k,k+' (group)'])]);
 const sort=make('sort','Sort',[['manual','Manual order'],['new','Newest added'],['old','Oldest added'],['az','Title A–Z'],['za','Title Z–A'],['short','Shortest duration'],['long','Longest duration'],['location','Location'],['assigned','Assigned to'],['modified','Last modified']]);
 const search=document.createElement('input');search.type='search';search.placeholder='Search tickets';search.setAttribute('aria-label','Search tickets');filter.append(search);controls.search=search;
 const add=document.createElement('button');add.type='button';add.textContent='Add all filtered to Bulk';filter.append(add);const reset=document.createElement('button');reset.type='button';reset.textContent='Reset filters';filter.append(reset);
 try{const saved=JSON.parse(sessionStorage.getItem('hp-ticket-filters')||'{}');for(const [k,e] of Object.entries(controls))if(saved[k]!==undefined){e.value=saved[k];if(e.tagName==='SELECT'&&e.selectedIndex<0)e.selectedIndex=0}}catch(e){}
 const match=(v,id,groups)=>v==='*'||(v==='none'?!id:v.startsWith('id:')?id===v.slice(3):(groups[v.slice(6)]?.members||groups[v.slice(6)]||[]).includes(id));
 function apply(){const title=r=>r.querySelector('.ticket-copy strong').textContent;const cmp=(a,b)=>String(a).localeCompare(String(b),undefined,{numeric:true});const chronological=(a,b,key)=>cmp(a.dataset[key],b.dataset[key])||rows.indexOf(a)-rows.indexOf(b);const sorted=[...rows].sort((a,b)=>{switch(sort.value){case 'manual':return rows.indexOf(a)-rows.indexOf(b);case 'old':return chronological(a,b,'created');case 'az':return cmp(title(a),title(b));case 'za':return cmp(title(b),title(a));case 'short':return Number(a.querySelector('.sprint-toggle').dataset.minutes)-Number(b.querySelector('.sprint-toggle').dataset.minutes);case 'long':return Number(b.querySelector('.sprint-toggle').dataset.minutes)-Number(a.querySelector('.sprint-toggle').dataset.minutes);case 'location':return cmp(c.locations[a.dataset.location]?.name||'',c.locations[b.dataset.location]?.name||'');case 'assigned':return cmp(c.recipients[a.dataset.recipient]||'',c.recipients[b.dataset.recipient]||'');case 'modified':return chronological(b,a,'updated');default:return chronological(b,a,'created')}});const anchor=document.getElementById('sprint');for(const row of sorted)anchor.before(row);let count=0;for(const row of rows){row.hidden=!(match(loc.value,row.dataset.location,c.location_groups)&&match(rec.value,row.dataset.recipient,c.groups)&&row.querySelector('.ticket-copy').textContent.toLowerCase().includes(search.value.toLowerCase()));if(!row.hidden)count++}document.getElementById('open-ticket-count').textContent='Open tickets ('+count+(count===rows.length?'':' of '+rows.length)+')';add.disabled=!count;try{sessionStorage.setItem('hp-ticket-filters',JSON.stringify(Object.fromEntries(Object.entries(controls).map(([k,e])=>[k,e.value]))))}catch(e){}}
 filter.addEventListener('input',apply);reset.onclick=()=>{loc.value=rec.value='*';sort.value='manual';search.value='';apply()};add.onclick=()=>{if(busy)return;const ids=buttons.filter((b,i)=>!rows[i].hidden).map(b=>b.dataset.id);if(new Set([...selected,...ids]).size>100)return alert('A sprint can contain at most 100 tickets.');ids.forEach(id=>selected.add(id));refresh()};apply();}
 sheet.onclick=()=>request(false);print.onclick=()=>request(true);refresh();
})();

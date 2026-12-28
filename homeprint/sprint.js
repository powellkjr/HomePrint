(()=>{
 const buttons=[...document.querySelectorAll('.sprint-toggle')], byId=new Map(buttons.map(b=>[b.dataset.id,b]));
 const selected=new Set();try{for(const id of JSON.parse(sessionStorage.getItem('homeprint-sprint')||'[]'))if(byId.has(id))selected.add(id)}catch(e){}
 const cards=document.getElementById('sprint-cards'), total=document.getElementById('sprint-total'), status=document.getElementById('sprint-status'), print=document.getElementById('sprint-print'), sheet=document.getElementById('sheet-preview'), frame=document.getElementById('sheet-frame');let url=null,busy=false;
 function clearFrame(){frame.replaceChildren();if(url){URL.revokeObjectURL(url);url=null}}
 function refresh(){clearFrame();cards.replaceChildren();let mins=0;
  for(const b of buttons){const yes=selected.has(b.dataset.id);b.textContent=yes?'Remove from sprint':'Add to sprint';b.classList.toggle('sprint-selected',yes);b.setAttribute('aria-pressed',String(yes));b.disabled=busy;}
  for(const id of selected){mins+=Number(byId.get(id).dataset.minutes);cards.append(document.getElementById('sprint-'+id).content.cloneNode(true))}
  total.textContent=selected.size?selected.size+' tickets · '+Math.floor(mins/60)+' hr '+mins%60+' min estimated':'No tickets selected.';
  sheet.disabled=print.disabled=busy||!selected.size;try{sessionStorage.setItem('homeprint-sprint',JSON.stringify([...selected]))}catch(e){}
 }
 for(const b of buttons)b.onclick=()=>{if(selected.has(b.dataset.id))selected.delete(b.dataset.id);else selected.add(b.dataset.id);status.textContent='';refresh()};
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
 sheet.onclick=()=>request(false);print.onclick=()=>request(true);refresh();
})();

(()=>{for(const section of document.querySelectorAll('[data-location-editor]')){
 const kind=section.dataset.locationEditor,f=section.querySelector('form'),e=f.elements;
 const sync=()=>{const ext=f.querySelector('[data-external]');if(ext)ext.hidden=e.kind.value!=='external';};
 const clear=()=>{f.reset();e.id.value='';f.querySelector('h3').textContent='New '+kind;f.querySelector('[type=submit]').textContent='Create '+kind;sync();};
 f.querySelector('[data-clear]').onclick=clear;f.addEventListener('change',sync);sync();
 for(const row of section.querySelectorAll('[data-record]')){const p=JSON.parse(row.dataset.record);for(const b of row.querySelectorAll('[data-action]'))b.onclick=()=>{
 const action=b.dataset.action;
 if(action==='View'){const d=row.nextElementSibling;d.hidden=!d.hidden;d.textContent=kind==='group'?'Members: '+(p.members||[]).map(id=>[...f.querySelectorAll("input[name=members]")].find(x=>x.value===id)?.parentElement.textContent.trim()||id).join(', '):[p.kind,p.address,...(p.aliases||[])].filter(Boolean).join(' · ');return;}
 if(action==='Delete'){if(!confirm('Delete '+p.name+'?'))return;const del=document.createElement('form');del.method='post';del.action='/locations';for(const [name,value] of Object.entries({id:p.id,op:kind==='group'?'delete_group':'delete'})){const x=document.createElement('input');x.type='hidden';x.name=name;x.value=value;del.append(x)}document.body.append(del);del.submit();return;}
 if(e.name.value&&!confirm('Replace unsaved form contents?'))return;clear();e.id.value=action==='Edit'?p.id:'';e.name.value=p.name+(action==='Clone'?' (copy)':'');
 if(kind==='location'){e.kind.value=p.kind||'external';e.address.value=p.address||'';e.aliases.value=(p.aliases||[]).join('\n');}
 for(const x of f.querySelectorAll('input[type=checkbox]'))x.checked=(p[x.name]||[]).includes(x.value);
 f.querySelector('h3').textContent=action==='Edit'?'Editing: '+p.name:'New '+kind+' (clone)';f.querySelector('[type=submit]').textContent=action==='Edit'?'Save changes':'Create '+kind;sync();f.scrollIntoView({block:'start'});};}
}})();

const data=JSON.parse(document.getElementById('ruledata').dataset.json), form=document.getElementById('editor'), fields=document.getElementById('fields');
let rule, old, dirty=false, timer, generation=0;
function uuid(){return crypto.randomUUID();}
window.addEventListener("beforeunload",e=>{if(dirty){e.preventDefault();e.returnValue="";}});
form.addEventListener("input",()=>dirty=true);
function el(tag,parent,text){let e=document.createElement(tag);if(text!==undefined)e.textContent=text;parent.append(e);return e;}
function btn(p,t,fn){let b=el('button',p,t);b.type='button';b.onclick=fn;return b;}
function input(p,label,value,fn,type='text'){let l=el('label',p,label+' '),e=el('input',l);l.className='control';e.type=type;if(type==='checkbox')e.checked=!!value;else e.value=value??'';e.oninput=()=>{fn(type==='checkbox'?e.checked:e.value);schedule(type==='text'||type==='number'?300:0);};return e;}
function select(p,label,values,value,fn){let l=el('label',p,label+' '),s=el('select',l);l.className='control';for(let [k,t] of values){let o=el('option',s,t);o.value=k;}s.value=value;s.onchange=()=>{fn(s.value);schedule(0);};return s;}
function list(){let root=document.getElementById('rulelist');root.replaceChildren();for(let [i,r] of data.rules.entries()){let p=el('div',root);p.className='rule-row';el('strong',p,r.name||r.id);let toggle=btn(p,r.enabled===false?'Disabled':'Enabled',async()=>{toggle.disabled=true;try{let res=await request({op:'toggle',old:r.id});r.enabled=res.enabled;list();if(rule&&old===r.id){rule.enabled=r.enabled;draw();}}catch(e){alert(e.message);toggle.disabled=false;}});toggle.setAttribute('aria-pressed',String(r.enabled!==false));btn(p,'◉',()=>alert(JSON.stringify(r,null,2))).title='View';btn(p,'✎',()=>edit(i)).title='Edit';btn(p,'⧉',()=>edit(i,true)).title='Clone';btn(p,'×',async()=>{if(confirm('Delete rule?'))try{await request({op:'delete',old:r.id});location.reload()}catch(e){alert(e.message)}}).title='Delete';}}
list();
function edit(i,duplicate=false){if(dirty&&!confirm('Discard unsaved changes?'))return;dirty=false;document.getElementById('result').replaceChildren();rule=i<0?{id:uuid(),name:'',condition:{type:'always'},outputs:[],recipients:[],missions:['morning']}:JSON.parse(JSON.stringify(data.rules[i]));old=i<0||duplicate?'':rule.id;if(duplicate){rule.id=uuid();rule.name=(rule.name||data.rules[i].id)+' copy';rule.enabled=false;}dirty=true;form.hidden=false;draw();}
function condition(p,c,set){let box=el('fieldset',p);let kind=['all','any','not'].find(k=>k in c)||(c.type==='calendar_title'?'calendar':c.type)||'always';select(box,'Condition',[['always','Every day'],['weekday','Weekdays'],['date','Specific date'],['range','Date range'],['calendar','Calendar title contains'],['calendar_location','Calendar location contains'],['calendar_place','Calendar matches saved location'],['calendar_absent','Calendar title does not contain'],['all','AND'],['any','OR'],['not','NOT']],kind,k=>{set(k==='all'||k==='any'?{[k]:[{type:'always'}]}:k==='not'?{not:{type:'always'}}:{type:k});draw();});if(kind==='all'||kind==='any'){c[kind].forEach((x,i)=>{condition(box,x,v=>c[kind][i]=v);btn(box,'Remove condition',()=>{c[kind].splice(i,1);draw();});});btn(box,'Add condition',()=>{c[kind].push({type:'always'});draw();});}else if(kind==='not')condition(box,c.not,v=>c.not=v);else if(kind==='weekday'){c.days??=[];let row=el('div',box);row.className='weekdays';['Sun','Mon','Tue','Wed','Thu','Fri','Sat'].forEach((d,n)=>{let i=(n+6)%7;input(row,d,c.days.includes(i),v=>{c.days=c.days.filter(x=>x!==i);if(v)c.days.push(i);},'checkbox');});}else if(kind==='date')input(box,'Date',c.date,v=>c.date=v,'date');else if(kind==='range'){input(box,'Start',c.start,v=>c.start=v,'date');input(box,'End',c.end,v=>c.end=v,'date');}else if(kind==='calendar_place')select(box,'Location',[['','Choose a location'],...data.calendarLocations],c.location_id||'',v=>c.location_id=v);else if(kind.startsWith('calendar'))input(box,kind==='calendar_location'?'Event location contains':'Event title contains',c.contains,v=>c.contains=v);}
function deadline(p,o,label,key,offset){let box=el('div',p);box.className='deadline';let on=key in o||offset in o;input(box,label,on,v=>{if(v)o[key]='';else{delete o[key];delete o[offset];}draw();},'checkbox');if(!on)return;let relative=offset in o;select(box,'Timing',[['fixed','Fixed time'],['relative','Relative to event']],relative?'relative':'fixed',v=>{delete o[key];delete o[offset];if(v==='relative')o[offset]=0;else o[key]='';draw();});if(relative)input(box,'Minutes from event (negative = before)',o[offset],v=>o[offset]=v===''?null:Number(v),'number');else input(box,'Time',o[key],v=>o[key]=v,'time');}
const eventKeys=['time_source','time','end_time','duration_minutes','departure_mode','leave_by','travel_minutes','show_end_time','show_duration'];
function numeric(p,label,value,fn,min=0){let e=input(p,label,value,v=>fn(v===''?null:Number(v)),'number');e.min=min;e.max=10080;e.step=1;return e;}
function eventTiming(p,o){
 let box=frame(p,'Event timing');
 let source=o.time_source||'auto';
 select(box,'Start time source',[['auto','Automatic (calendar or existing time)'],['calendar','Matched calendar event'],['manual','Fixed event time'],['none','Untimed event']],source,v=>{
   if(v==='auto')delete o.time_source;else o.time_source=v;
   if(v==='manual')o.time??='';else{delete o.time;delete o.end_time;delete o.duration_minutes;}
   draw();
 });
 if(source==='manual'){
   input(box,'Event start',o.time,v=>o.time=v,'time');
   let end='end_time' in o?'end':'duration_minutes' in o?'duration':'none';
   select(box,'Event length',[['none','Not specified'],['end','End time'],['duration','Duration in minutes']],end,v=>{
     delete o.end_time;delete o.duration_minutes;
     if(v==='end')o.end_time='';if(v==='duration')o.duration_minutes=45;draw();
   });
   if(end==='end')input(box,'Event end (earlier time = next day)',o.end_time,v=>o.end_time=v,'time');
   if(end==='duration')numeric(box,'Duration (minutes)',o.duration_minutes,v=>o.duration_minutes=v,1);
 }else if(source==='auto'||source==='calendar'){
   el('p',box,'Start, end and duration come from the matched calendar event when available. Keep the description free of times.');
 }
 input(box,'Print event end time',o.show_end_time!==false,v=>o.show_end_time=v,'checkbox');
 input(box,'Print event duration',o.show_duration===true,v=>o.show_duration=v,'checkbox');
 let departure=o.departure_mode||('leave_by' in o?'fixed':'travel_minutes' in o?'calculated':'none');
 let travel='travel_minutes' in o;
 input(box,'Travel time',travel,v=>{
   if(v){o.travel_minutes=15;if(departure==='none')o.departure_mode='calculated';}
   else{delete o.travel_minutes;if(departure==='calculated')o.departure_mode='none';}
   draw();
 },'checkbox');
 if(travel)numeric(box,'Travel time (minutes)',o.travel_minutes,v=>o.travel_minutes=v);
 let modes=[['none','None'],['fixed','Fixed departure'],['calculated','Event start minus travel time']];
 select(box,'Leave by',modes,departure,v=>{
   o.departure_mode=v;delete o.leave_by;
   if(v==='fixed')o.leave_by='';
   if(v==='calculated')o.travel_minutes??=15;
   draw();
 });
 if(departure==='fixed')input(box,'Departure time',o.leave_by,v=>o.leave_by=v,'time');
 if(departure==='calculated'&&source==='none')el('p',box,'Calculated departure requires an event start time.');
 if(departure==='fixed')el('p',box,'Use the same fixed departure time for siblings traveling together.');
}
function frame(p,title){let f=el('fieldset',p);f.className='rule-frame';el('legend',f,title);return f;}
function choose(p,targets,selected,set){let grid=el('div',p);grid.className='choice-grid';for(let [k,t] of targets)input(grid,t,selected.includes(k),v=>{let next=selected.filter(x=>x!==k);if(v)next.push(k);selected=next;set(next);},'checkbox');}
function iconPicker(p,o){
 let box=el('details',p);box.open='icons' in o;el('summary',box,'Icons (up to 3)');
 let search=el('input',box);search.type='search';search.placeholder='Search icons';
 let grid=el('div',box);grid.className='icon-choices';
 let selected=o.icons||[],automatic=!('icons' in o);
 input(box,'Use suggested or inherited icons',automatic,v=>{if(v)delete o.icons;else o.icons=[];draw();},'checkbox');
 if(automatic)return;
 for(let [k,label,src] of data.iconCatalog){
  let wrap=el('label',grid),check=el('input',wrap);check.type='checkbox';check.checked=selected.includes(k);
  let img=el('img',wrap);img.src=src;img.width=32;img.height=32;img.alt=label;el('span',wrap,label);
  check.onchange=()=>{let next=o.icons.filter(v=>v!==k);if(check.checked){if(next.length>=3){check.checked=false;alert('Choose up to three icons');return;}next.push(k);}o.icons=next;dirty=true;schedule(0);};
 }
 search.oninput=()=>{for(let child of grid.children)child.hidden=!child.textContent.toLowerCase().includes(search.value.toLowerCase());};
}
function draw(){
 dirty=true;fields.replaceChildren();
 input(fields,'Display name',rule.name??(old?rule.id:''),v=>rule.name=v);if(rule.name===undefined)rule.name=rule.id;
 input(fields,'Enabled',rule.enabled!==false,v=>rule.enabled=v,'checkbox');
 let people=frame(fields,'Recipients');rule.recipients??=[];
 choose(people,data.targets,rule.recipients,v=>rule.recipients=v);
 let missionFrame=frame(fields,'Missions');rule.missions??=['morning'];
 choose(missionFrame,data.missionTargets,rule.missions,v=>rule.missions=v);
 let conditions=frame(fields,'Conditions');rule.condition??={type:'always'};condition(conditions,rule.condition,v=>rule.condition=v);
 select(conditions,'Calendar event action',[['enhance','Include and enhance'],['hide','Hide in assigned missions'],['move','Move to assigned missions']],rule.calendar_action||'enhance',v=>rule.calendar_action=v);

 let links=frame(fields,'Linked rules');
 select(links,'Activation',[['automatic','Automatic or linked'],['linked_only','Linked only']],rule.activation==='linked_only'?'linked_only':'automatic',v=>rule.activation=v);
 rule.trigger_rules??=[];choose(links,data.rules.filter(r=>r.id!==rule.id).map(r=>[r.id,r.name||r.id]),rule.trigger_rules,v=>rule.trigger_rules=v);
 let equipment=frame(fields,'Equipment');rule.equipment_ids??=[];rule.kit_ids??=[];
 let ef=frame(equipment,'Individual items');choose(ef,data.equipmentTargets,rule.equipment_ids,v=>{rule.equipment_ids=v;draw();});
 let kf=frame(equipment,'Kits');choose(kf,data.kitTargets,rule.kit_ids,v=>{rule.kit_ids=v;draw();});
 if(!data.equipmentTargets.length)el('p',ef,'Add reusable items in Equipment.');
 if(!data.kitTargets.length)el('p',kf,'No kits yet.');
 let assigned=[...new Set([...rule.equipment_ids,...rule.kit_ids.flatMap(k=>data.kits[k]?.items||[])])];
 rule.equipment_options??={};
 for(let k of Object.keys(rule.equipment_options))if(!assigned.includes(k))delete rule.equipment_options[k];
 if(assigned.length){
   let options=frame(equipment,'Packing options (for this rule)');
   for(let k of assigned){
     let o=rule.equipment_options[k]??={},p=frame(options,data.equipmentDetails[k]?.name||k);
     select(p,'Printed checkbox',[['default','Use equipment default'],['yes','Yes'],['no','No']],o.checkbox===undefined?'default':o.checkbox?'yes':'no',v=>{if(v==='default')delete o.checkbox;else o.checkbox=v==='yes';});
     iconPicker(p,o);deadline(p,o,'Start by','start_by','start_offset_minutes');deadline(p,o,'Ready by','ready_by','offset_minutes');
   }
 }
 let outputs=frame(fields,'Outputs');rule.outputs??=[];if(rule.outputs.some(o=>o.type==='equipment'))el('p',outputs,'Legacy equipment output: assign the reusable item above instead. Matching packing lines are combined in the mission.');
 rule.outputs.forEach((o,i)=>{let p=frame(outputs,'Output '+(i+1));input(p,'Text',o.text,v=>o.text=v);select(p,'Type',(o.type==='equipment'?['task','event','equipment','instruction']:['task','event','instruction']).map(x=>[x,x==='equipment'?'Equipment (legacy)':x]),o.type||'task',v=>{o.type=v;if(v!=='event')for(let k of eventKeys)delete o[k];draw();});if(o.type==='event'){input(p,'Use calendar event title',o.use_calendar_title,v=>{o.use_calendar_title=v;},'checkbox');eventTiming(p,o);select(p,'Location',[['','Calendar location / none'],...data.locations],o.location_id||'',v=>{if(v)o.location_id=v;else delete o.location_id;});}iconPicker(p,o);input(p,'Checkbox',o.checkbox,v=>o.checkbox=v,'checkbox');deadline(p,o,'Start by','start_by','start_offset_minutes');deadline(p,o,'Ready by','ready_by','offset_minutes');btn(p,'Remove output',()=>{rule.outputs.splice(i,1);draw();});});
 btn(outputs,'Add output',()=>{rule.outputs.push({text:'',checkbox:true});draw();});schedule(0);
}
async function request(values){let res=await fetch('/rule',{method:'POST',body:new URLSearchParams({...values,inline:'1'})});let body=await res.json();if(!res.ok)throw Error(body.error);return body;}
function conditionText(c){if(!c)return 'Every day';if(c.all)return '('+c.all.map(conditionText).join(' AND ')+')';if(c.any)return '('+c.any.map(conditionText).join(' OR ')+')';if(c.not)return 'NOT '+conditionText(c.not);if(c.type==='weekday')return ['Sun','Mon','Tue','Wed','Thu','Fri','Sat'].filter((d,i)=>(c.days||[]).includes((i+6)%7)).join(', ')||'No weekdays';if(c.type==='date')return c.date||'Date not set';if(c.type==='range')return (c.start||'?')+' to '+(c.end||'?');if(c.type==='calendar_place')return 'Calendar location: '+(data.locations.find(x=>x[0]===c.location_id)?.[1]||'?');if((c.type||'').startsWith('calendar'))return (c.type==='calendar_absent'?'Calendar title excludes ':c.type==='calendar_location'?'Calendar location contains ':'Calendar title contains ')+(c.contains||'?');return 'Every day';}
function schedule(delay){clearTimeout(timer);let token=++generation;document.getElementById('previewpdf').disabled=true;let summary=document.getElementById('summary');summary.replaceChildren();el('p',summary,(rule.name||'Untitled')+' · '+(rule.enabled===false?'Disabled':'Enabled')+' · '+conditionText(rule.condition));el('p',summary,'Recipients: '+(rule.recipients.map(k=>data.targets.find(x=>x[0]===k)?.[1]||k).join(', ')||'Everyone'));el('p',summary,'Missions: '+(rule.missions.map(k=>data.missionTargets.find(x=>x[0]===k)?.[1]||k).join(', ')||'None'));el('p',summary,'Activation: '+(rule.activation==='linked_only'?'Linked only':'Automatic or linked'));
 let selectedLinks=(rule.trigger_rules||[]).map(k=>data.rules.find(r=>r.id===k)?.name||data.rules.find(r=>r.id===k)?.id||k);
 if(selectedLinks.length)el('p',summary,'Triggers: '+selectedLinks.join(', '));
 for(let [label,ids,values] of [['Equipment',rule.equipment_ids,data.equipmentTargets],['Kits',rule.kit_ids,data.kitTargets]])if(ids?.length)el('p',summary,label+': '+ids.map(k=>values.find(x=>x[0]===k)?.[1]||k).join(', '));
 for(let [k,o] of Object.entries(rule.equipment_options||{})){let bits=[];if(o.checkbox!==undefined)bits.push(o.checkbox?'Checkbox':'No checkbox');for(let [label,key,offset] of [['Start by','start_by','start_offset_minutes'],['Ready by','ready_by','offset_minutes']]){if(key in o)bits.push(label+': '+(o[key]||'?'));if(offset in o)bits.push(label+': '+o[offset]+' min from event');}if(bits.length)el('p',summary,(data.equipmentDetails[k]?.name||k)+': '+bits.join(' · '));}
 for(let o of rule.outputs){let bits=[(o.type||'task')+': '+(o.text||'Untitled'),o.checkbox?'Checkbox':''];if(o.type==='event'){if(o.time_source==='calendar')bits.push('Calendar time');if(o.time)bits.push('Event start: '+o.time);if(o.end_time)bits.push('End: '+o.end_time);if(o.duration_minutes!==undefined)bits.push('Duration: '+o.duration_minutes+' min');if(o.travel_minutes!==undefined)bits.push('Travel: '+o.travel_minutes+' min');if(o.leave_by)bits.push('Leave by: '+o.leave_by);else if(o.departure_mode==='calculated')bits.push('Calculated departure');}for(let [label,key,offset] of [['Start by','start_by','start_offset_minutes'],['Ready by','ready_by','offset_minutes']]){if(key in o)bits.push(label+': '+(o[key]||'?'));if(offset in o)bits.push(label+': '+o[offset]+' min from event');}el('p',summary,bits.filter(Boolean).join(' · '));}document.getElementById('result').textContent='Updating preview…';timer=setTimeout(async()=>{try{let body=await request({op:'preview',old,rule:JSON.stringify(rule),day:document.getElementById('previewday').value});if(token!==generation)return;let result=document.getElementById('result');result.replaceChildren();el('p',result,body.message);let cards=el('div',result);cards.className='mission-grid';cards.innerHTML=body.html||'';if(body.diagnostics_html){let d=el('div',result);d.innerHTML=body.diagnostics_html;}let pdf=document.getElementById('previewpdf');pdf.disabled=!body.documents?.length;pdf.onclick=()=>downloadPDF(body.documents);}catch(e){if(token===generation)document.getElementById('result').textContent='Preview: '+e.message;}},delay);}
document.getElementById('previewday').onchange=()=>schedule(0);
form.onsubmit=async e=>{e.preventDefault();let error=document.getElementById('saveerror');error.textContent='';try{await request({op:'save',old,rule:JSON.stringify(rule)});dirty=false;location.href='/rules';}catch(err){error.textContent=err.message;}};

async function downloadPDF(documents){
 let button=document.getElementById('previewpdf');button.disabled=true;
 try{let response=await fetch('/pdf',{method:'POST',body:new URLSearchParams({documents:JSON.stringify(documents)})});
 if(!response.ok)throw Error((await response.json()).error);
 let url=URL.createObjectURL(await response.blob()),a=document.createElement('a');a.href=url;a.download='HomePrint-missions.pdf';a.click();setTimeout(()=>URL.revokeObjectURL(url),30000);
 }catch(err){document.getElementById('saveerror').textContent=err.message;}finally{button.disabled=false;}
}

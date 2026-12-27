for (const editor of document.querySelectorAll('.layout-editor')) {
 const sample=editor.querySelector('.layout-sample');
 const field=k=>editor.querySelector(`[name="${k}"]`);
 function update(){
 for(const [k,prop,unit] of [['icon_mm','icon','mm'],['text_pt','text','pt'],['checkbox_pt','check','pt'],['spacing_pt','space','pt']]) {const e=field(k);sample.style.setProperty('--hp-'+prop,Math.max(+e.min,Math.min(+e.max,+e.value))+unit);}
 sample.classList.toggle('layout-above',field('position').value==='above');
 sample.classList.toggle('no-dividers',!field('show_dividers').checked);
 for(const row of sample.querySelectorAll('.receipt-item')){
 const icon=row.querySelector('.receipt-icons');icon.hidden=row.classList.contains('sample-equipment')&&!field('show_equipment_icons').checked;
 row.querySelector('.receipt-check').hidden=!field('show_checkboxes').checked;
 row.querySelector('div').hidden=!field('show_text').checked&&!icon.hidden&&!!icon.querySelector('img');
 }
 }
 editor.addEventListener('input',update);update();
}

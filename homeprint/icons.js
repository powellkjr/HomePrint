/* Parse a safe subset of SVG, rasterize in the browser, never store executable SVG. */
const pick=document.getElementById('icon-file'),saveIcon=document.getElementById('icon-save'),statusIcon=document.getElementById('icon-status'),previewIcon=document.getElementById('icon-preview'),pngInput=document.getElementById('icon-png');
let ticket=0;
function safeSvg(text){
 const doc=new DOMParser().parseFromString(text,'image/svg+xml'),root=doc.documentElement;
 const tags=new Set(['svg','g','path','rect','circle','ellipse','line','polyline','polygon','title','desc']);
 const attrs=new Set(['viewBox','width','height','x','y','x1','x2','y1','y2','cx','cy','r','rx','ry','d','points','transform','fill','fill-rule','stroke','stroke-width','stroke-linecap','stroke-linejoin','stroke-miterlimit','opacity','fill-opacity','stroke-opacity','clip-rule','xmlns','preserveAspectRatio']);
 if(root.localName!=='svg'||root.namespaceURI!=='http://www.w3.org/2000/svg'||doc.querySelector('parsererror')||/<!DOCTYPE|<!ENTITY/i.test(text))throw Error('Invalid SVG');
 for(const node of [root,...root.querySelectorAll('*')]){
   if(!tags.has(node.localName)||node.namespaceURI!=='http://www.w3.org/2000/svg')throw Error('SVG uses unsupported element: '+node.localName);
   for(const a of Array.from(node.attributes)){
     if(!attrs.has(a.name)||/url\s*\(|javascript:|https?:|data:|\\/i.test(a.value)&&a.name!=='xmlns')throw Error('SVG uses unsupported attribute: '+a.name);
   }
 }
 if(!root.hasAttribute('viewBox')){
   const w=parseFloat(root.getAttribute('width')),h=parseFloat(root.getAttribute('height'));
   if(!Number.isFinite(w)||!Number.isFinite(h)||w<=0||h<=0)throw Error('SVG needs a viewBox or numeric width and height.');
   root.setAttribute('viewBox','0 0 '+w+' '+h);
 }
 root.setAttribute('width','512');root.setAttribute('height','512');
 return new Blob([new XMLSerializer().serializeToString(root)],{type:'image/svg+xml'});
}
pick.onchange=async()=>{
 const token=++ticket;saveIcon.disabled=true;previewIcon.hidden=true;pngInput.value='';statusIcon.textContent='';
 let url;
 try{
  let f=pick.files[0];if(!f)return;if(f.size>500000)throw Error('Choose a file under 500 KB.');
  const src=f.name.toLowerCase().endsWith('.svg')?safeSvg(await f.text()):f.name.toLowerCase().endsWith('.png')?f:null;
  if(!src)throw Error('Choose an SVG or PNG.');
  url=URL.createObjectURL(src);const img=new Image();await new Promise((ok,no)=>{img.onload=ok;img.onerror=()=>no(Error('Cannot decode icon'));img.src=url;});
  if(!img.naturalWidth||!img.naturalHeight||Math.max(img.naturalWidth,img.naturalHeight)>2048)throw Error('Icon dimensions exceed 2048 pixels.');
  const canvas=document.createElement('canvas');canvas.width=canvas.height=128;const ctx=canvas.getContext('2d');
  ctx.fillStyle='white';ctx.fillRect(0,0,128,128);
  let scale=120/Math.max(img.naturalWidth,img.naturalHeight),w=img.naturalWidth*scale,h=img.naturalHeight*scale;
  ctx.drawImage(img,(128-w)/2,(128-h)/2,w,h);
  const bits=ctx.getImageData(0,0,128,128);for(let i=0;i<bits.data.length;i+=4){const b=(.299*bits.data[i]+.587*bits.data[i+1]+.114*bits.data[i+2])<160?0:255;bits.data[i]=bits.data[i+1]=bits.data[i+2]=b;}ctx.putImageData(bits,0,0);
  if(token!==ticket)return;
  const data=canvas.toDataURL('image/png');previewIcon.src=data;previewIcon.hidden=false;pngInput.value=data.split(',')[1];saveIcon.disabled=false;statusIcon.textContent='Ready to save.';
 }catch(e){if(token===ticket)statusIcon.textContent=e.message;}finally{if(url)URL.revokeObjectURL(url);}
};

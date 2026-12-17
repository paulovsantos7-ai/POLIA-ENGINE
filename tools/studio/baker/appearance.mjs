// CHRONOS Appearance: preview styles are transient; only explicit opaque baseColor edits enter bake.
export const LIMITS=Object.freeze({bytes:8*1024*1024,edge:2048,slots:8});
export const STYLES=Object.freeze(['original','toon','clay','unlit']);
export function editable(mesh,material){
 return !!mesh.geometry?.attributes?.uv && !!material?.color && !material.transparent && !(material.alphaTest>0) && !material.alphaMap && (material.opacity??1)===1 && (!material.map || (material.map.channel??0)===0);
}
export function collectSlots(model){
 const slots=[]; model.traverse(mesh=>{if(!mesh.isMesh)return;for(let p=mesh;p;p=p.parent)if(!p.visible)return;
  const arr=Array.isArray(mesh.material)?mesh.material:[mesh.material];
  arr.forEach((material,index)=>{if(material)slots.push({mesh,index,original:material,id:slots.length,label:`${mesh.name||'Mesh'} / ${material.name||'Material'} [${index}]`});});
 });return slots;
}
export function validateImage(file,width,height){
 if(!file||!['image/png','image/jpeg','image/webp'].includes(file.type)||file.size<=0||file.size>LIMITS.bytes)throw Error('PNG/JPEG/WebP, máximo 8 MiB.');
 if(width!==undefined&&(!Number.isInteger(width)||!Number.isInteger(height)||width<1||height<1||width>LIMITS.edge||height>LIMITS.edge))throw Error('Dimensão máxima: 2048 × 2048.');
}
export class Appearance {
 constructor(T,model,hooks){
  this.T=T;this.hooks=hooks;this.slots=collectSlots(model);this.overrides=new Map();this.style='original';this.pending=false;this.busy=false;
  const d=new Uint8Array([55,155,255]);this.gradient=new T.DataTexture(d,3,1,T.RedFormat);this.gradient.minFilter=T.NearestFilter;this.gradient.magFilter=T.NearestFilter;this.gradient.generateMipmaps=false;this.gradient.needsUpdate=true;
  const $=id=>document.getElementById(id);this.ui={style:$('lookStyle'),slot:$('lookSlot'),file:$('lookFile'),reset:$('lookReset'),info:$('lookInfo')};
  for(const s of this.slots){const opt=document.createElement('option');opt.value=String(s.id);opt.textContent=`${s.id+1}. ${s.label}${editable(s.mesh,s.original)?'':' · protegido'}`;this.ui.slot.append(opt);}
  this.ui.style.onchange=()=>{if(this.busy||this.pending)return;this.style=this.ui.style.value;hooks.refresh();this.update();};
  this.ui.slot.onchange=()=>this.update();this.ui.file.onchange=()=>this.load(this.ui.file.files[0]);this.ui.reset.onclick=()=>this.reset();this.update();
 }
 slot(){return this.slots[Number(this.ui.slot.value)];}
 update(){const s=this.slot(), locked=this.busy||this.pending, allowed=s&&editable(s.mesh,s.original);this.ui.style.disabled=locked;this.ui.slot.disabled=locked||!this.slots.length;this.ui.file.disabled=locked||!allowed;this.ui.reset.disabled=locked||!s||!this.overrides.has(s.id);this.ui.info.textContent=!s?'Nenhuma malha visível.':!allowed?'Protegido: MASK/BLEND, material sem cor ou UV0.':this.overrides.has(s.id)?`Aplicado: ${this.overrides.get(s.id).name} · entra no próximo bake candidato.`:'Selecione uma imagem para substituir o albedo deste slot.';}
 setBusy(b){this.busy=b;this.update();}
 assign(s,m){if(Array.isArray(s.mesh.material)){const arr=s.mesh.material.slice();arr[s.index]=m;s.mesh.material=arr;}else{s.mesh.material=m;}}
 async load(file){
  const s=this.slot();if(!file||this.busy||this.pending||!s||!editable(s.mesh,s.original))return;
  this.pending=true;this.update();let url,tex,mat;
  try{
   validateImage(file);if(!this.overrides.has(s.id)&&this.overrides.size>=LIMITS.slots)throw Error('Máximo de 8 slots com substituição.');
   url=URL.createObjectURL(file);const image=new Image();image.src=url;await image.decode();validateImage(file,image.naturalWidth,image.naturalHeight);
   const digest=await crypto.subtle.digest('SHA-256',await file.arrayBuffer());const hash=Array.from(new Uint8Array(digest),n=>n.toString(16).padStart(2,'0')).join('');
   const T=this.T,old=s.original.map;tex=new T.Texture(image);tex.colorSpace=T.SRGBColorSpace;tex.flipY=false;tex.channel=0;tex.wrapS=old?.wrapS??T.RepeatWrapping;tex.wrapT=old?.wrapT??T.RepeatWrapping;tex.minFilter=T.LinearMipmapLinearFilter;tex.magFilter=T.LinearFilter;
   if(old){tex.offset.copy(old.offset);tex.repeat.copy(old.repeat);tex.center.copy(old.center);tex.rotation=old.rotation;tex.matrixAutoUpdate=old.matrixAutoUpdate;tex.matrix.copy(old.matrix);}tex.needsUpdate=true;
   mat=s.original.clone();mat.map=tex;mat.needsUpdate=true;this.hooks.restore();const previous=this.overrides.get(s.id);this.assign(s,mat);this.overrides.set(s.id,{material:mat,texture:tex,name:file.name,hash,width:image.naturalWidth,height:image.naturalHeight});mat=null;tex=null;
   if(previous){previous.material.dispose();previous.texture.dispose();}this.hooks.refresh();this.hooks.log(`APPEARANCE_TEXTURE_OK slot=${s.id} sha256=${hash}`);
  }catch(e){this.hooks.log('ERROR aparência: '+e.message);this.ui.info.textContent=e.message;alert(e.message);}finally{mat?.dispose();tex?.dispose();if(url)URL.revokeObjectURL(url);this.pending=false;this.ui.file.value='';this.update();}
 }
 reset(){const s=this.slot(),old=s&&this.overrides.get(s.id);if(!old||this.busy||this.pending)return;this.hooks.restore();this.assign(s,s.original);this.overrides.delete(s.id);old.material.dispose();old.texture.dispose();this.hooks.refresh();this.update();}
 preview(){
  if(this.style==='original')return null;const T=this.T,store=new Map();
  const make=m=>{const common={color:m.color?.clone()||new T.Color(0xffffff),map:m.map||null,alphaMap:m.alphaMap||null,alphaTest:m.alphaTest,transparent:m.transparent,opacity:m.opacity,side:m.side,depthWrite:m.depthWrite,depthTest:m.depthTest,vertexColors:m.vertexColors};
   if(this.style==='toon')return new T.MeshToonMaterial({...common,gradientMap:this.gradient,normalMap:m.normalMap||null,normalScale:m.normalScale?.clone()||new T.Vector2(1,1)});
   if(this.style==='clay'){// Keep cutout maps on masked materials; never replace their coverage.
    if(!m.alphaTest&&!m.transparent&&!m.alphaMap){common.map=null;common.color=new T.Color(0xb9b5ae);}return new T.MeshStandardMaterial({...common,roughness:.85,metalness:0});}
   return new T.MeshBasicMaterial(common);
  };
  for(const s of this.slots){const o=s.mesh;if(store.has(o))continue;const orig=o.material;const mats=[].concat(orig).map(make);store.set(o,orig);o.material=Array.isArray(orig)?mats:mats[0];}return store;
 }
 report(){return {version:1,preview_style:this.style,style_baked:false,albedo_overrides:Array.from(this.overrides,([id,x])=>({slot:id,object:this.slots[id].mesh.name,material:this.slots[id].original.name,filename:x.name,sha256:x.hash,width:x.width,height:x.height}))};}
}

import * as THREE from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
const $=id=>document.getElementById(id);
const log=s=>{$('log').textContent=s+'\n'+$('log').textContent;console.log(s);};
const S=192,N=16,W=S*N;
let model,mixer,clip,shaderError=null;
const scene=new THREE.Scene();
const renderer=new THREE.WebGLRenderer({alpha:true,antialias:false,premultipliedAlpha:false});
renderer.setPixelRatio(1);renderer.setSize(S,S);renderer.setClearColor(0,0);renderer.toneMapping=THREE.NoToneMapping;
renderer.debug.onShaderError=(gl,p,v,f)=>{shaderError=gl.getProgramInfoLog(p)+' '+gl.getShaderInfoLog(v)+' '+gl.getShaderInfoLog(f);};
$('preview').appendChild(renderer.domElement);
function visit(fn){model.traverse(o=>{if(o.isMesh&&isVisible(o))fn(o);});}
function isVisible(o){for(let p=o;p;p=p.parent)if(!p.visible)return false;return true;}
function restore(store){if(!store)return;for(const [o,orig] of store){for(const m of [].concat(o.material))m.dispose();o.material=orig;}}
// Both passes use the exact same cutout predicate; body/eyes ignore texture alpha as glTF OPAQUE.
function materialFor(m,mode,o){
  if(m.transparent)throw Error('BLEND não suportado pelo contrato binário de cobertura: '+m.name);
  const masked=m.alphaTest>0;
  const cutoff=masked&&/feather/i.test(m.name)?m.alphaTest:m.alphaTest;
  if(masked&&(!m.map||m.map.channel!==0||m.alphaMap||o.geometry.attributes.color?.itemSize===4))throw Error('MASK requer baseColor UV0 e sem alpha de vértice: '+m.name);
  if(masked&&(!Number.isFinite(cutoff)||cutoff<=0||cutoff>1))throw Error('Cutoff inválido');
  const common={side:m.side,transparent:false,opacity:1,depthWrite:true,depthTest:true,toneMapped:false,blending:THREE.NoBlending};
  const mat=mode==='normal'?new THREE.MeshNormalMaterial({...common,normalMap:m.normalMap||null,normalScale:m.normalScale?.clone()||new THREE.Vector2(1,1),normalMapType:m.normalMapType??THREE.TangentSpaceNormalMap,flatShading:!!m.flatShading}):new THREE.MeshBasicMaterial({...common,color:m.color?.clone()||new THREE.Color(0xffffff),map:m.map||null,vertexColors:!!m.vertexColors,fog:false});
  mat.customProgramCacheKey=()=>`chronos-r170-${mode}-${masked?'mask':'opaque'}`;
  mat.onBeforeCompile=s=>{
    if(masked){
      m.map.updateMatrix();s.uniforms.cookMask={value:m.map};s.uniforms.cookUV={value:m.map.matrix.clone()};s.uniforms.cookCutoff={value:cutoff};s.uniforms.cookOpacity={value:m.opacity};
      if(!s.vertexShader.includes('void main() {')||!s.fragmentShader.includes('void main() {'))throw Error('Shader r170 incompatível');
      s.vertexShader=s.vertexShader.replace('void main() {','varying vec2 vCookUV; uniform mat3 cookUV;\nvoid main() {\nvCookUV=(cookUV*vec3(uv,1.0)).xy;');
      s.fragmentShader=s.fragmentShader.replace('void main() {','varying vec2 vCookUV; uniform sampler2D cookMask; uniform float cookCutoff; uniform float cookOpacity;\nvoid main() {\nif(texture2D(cookMask,vCookUV).a*cookOpacity<cookCutoff) discard;');
    }
    if(mode==='albedo'){
      const marker='#include <alphatest_fragment>';if(!s.fragmentShader.includes(marker))throw Error('Shader albedo incompatível');
      s.fragmentShader=s.fragmentShader.replace(marker,marker+'\ndiffuseColor.a=1.0;');
    }
  };return mat;
}
function swap(mode){const store=new Map();try{visit(o=>{const orig=o.material;const mats=[].concat(orig).map(m=>materialFor(m,mode,o));store.set(o,orig);o.material=Array.isArray(orig)?mats:mats[0];});return store;}catch(e){restore(store);throw e;}}

function sample(i){mixer.setTime(clip.duration*i/N);model.updateMatrixWorld(true);}
function encode(x){const v=x/255;return Math.round(255*(v<=.0031308?12.92*v:1.055*v**(1/2.4)-.055));}
const pause=()=>new Promise(r=>setTimeout(r,0));
const blob=c=>new Promise((r,j)=>c.toBlob(b=>b?r(b):j(Error('PNG')), 'image/png'));
async function upload(path,body){const r=await fetch(path,{method:'POST',body});const j=await r.json();if(!r.ok)throw Error(j.error);return j;}
async function bake(){
 if(THREE.REVISION!=='170')throw Error('Three.js r170 necessário');
 const gltf=await new GLTFLoader().loadAsync('model.glb');model=gltf.scene;scene.add(model);
 model.traverse(o=>{if(/^(Plane|Cylinder)(_|$)/i.test(o.name))o.visible=false;});
 clip=gltf.animations.find(c=>c.name==='Bird|air_fly_A0');if(!clip||Math.abs(clip.duration-1)>0.001)throw Error('Clipe/duração divergente');
 mixer=new THREE.AnimationMixer(model);mixer.clipAction(clip).play();
 const bounds=new THREE.Box3();for(let i=0;i<N;i++){sample(i);visit(o=>bounds.union(new THREE.Box3().setFromObject(o,true)));}
 if(bounds.isEmpty())throw Error('Bounds vazios');
 const center=bounds.getCenter(new THREE.Vector3()),half=bounds.getSize(new THREE.Vector3()).length()*.55,d=Math.max(half*6,1);
 const cam=new THREE.OrthographicCamera(-half,half,half,-half,.001,d*4);
 const rt=new THREE.WebGLRenderTarget(S,S,{format:THREE.RGBAFormat,type:THREE.UnsignedByteType,depthBuffer:true,stencilBuffer:false});rt.texture.colorSpace=THREE.NoColorSpace;
 const pixels=new Uint8Array(S*S*4),alpha=new Uint8Array(W*W);let mismatch=0;
 for(const mode of ['albedo','normal']){
  const atlas=document.createElement('canvas');atlas.width=atlas.height=W;const ctx=atlas.getContext('2d');const store=swap(mode);
  try{for(let row=0;row<N;row++){
   const a=row*2*Math.PI/N,e=17*Math.PI/180;
   cam.position.copy(center).add(new THREE.Vector3(Math.sin(a)*Math.cos(e),Math.sin(e),Math.cos(a)*Math.cos(e)).multiplyScalar(d));cam.lookAt(center);cam.updateMatrixWorld(true);
   for(let frame=0;frame<N;frame++){
    sample(frame);renderer.setRenderTarget(rt);renderer.clear(true,true,true);renderer.render(scene,cam);if(shaderError)throw Error(shaderError);
    renderer.readRenderTargetPixels(rt,0,0,S,S,pixels);const im=ctx.createImageData(S,S);let count=0;
    for(let y=0;y<S;y++)for(let x=0;x<S;x++){
      const src=((S-1-y)*S+x)*4,dst=(y*S+x)*4,ix=(row*S+y)*W+frame*S+x,a=pixels[src+3];
      if(mode==='albedo')alpha[ix]=a;else if(alpha[ix]!==a)mismatch++;
      if(!a)continue;count++;for(let c=0;c<3;c++)im.data[dst+c]=mode==='albedo'?encode(pixels[src+c]):pixels[src+c];im.data[dst+3]=a;
    }
    if(count===0)throw Error('Célula vazia '+row+':'+frame);ctx.putImageData(im,frame*S,row*S);
   }
   renderer.setRenderTarget(null);renderer.clear();renderer.render(scene,cam);
   log(`${mode} ${row+1}/16 ângulos`);await pause();
  }}finally{restore(store);renderer.setRenderTarget(null);}
  if(mismatch)throw Error('Alfa divergente '+mismatch);await upload(mode==='albedo'?'atlas.png':'normal.png',await blob(atlas));
 }
 rt.dispose();const result=await upload('commit',JSON.stringify({clip:clip.name,duration:clip.duration,views:16,frames:16,cell:192,elevation:17,alpha_mismatch:mismatch,front:'+Z',angle:'atan2(x,z)',layout:'row=view,column=frame'}));
 log('AVIS_DIRECTIONAL_OK: '+result.path+' — feche esta página e execute Jogar_Robin.sh');
}
$('start').onclick=async()=>{$('start').disabled=true;try{await bake();}catch(e){log('ERRO: '+e.message);$('start').disabled=false;}};

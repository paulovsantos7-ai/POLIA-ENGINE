struct Camera { eye:vec4<f32>, right:vec4<f32>, up:vec4<f32>, forward:vec4<f32>, params:vec4<f32> };
@group(0) @binding(0) var<uniform> cam:Camera;
struct Sprite { sheet:vec4<f32>, cell:vec4<f32> };
@group(1) @binding(0) var tex:texture_2d<f32>;
@group(1) @binding(1) var samp:sampler;
@group(1) @binding(2) var<uniform> sprite:Sprite;
fn project(p:vec3<f32>)->vec4<f32>{
 let rel=p-cam.eye.xyz; let z=dot(rel,cam.forward.xyz);
 return vec4<f32>(dot(rel,cam.right.xyz)/(cam.params.x*cam.params.y),dot(rel,cam.up.xyz)/cam.params.y, z*4000.0/3999.8-0.2*4000.0/3999.8,z);
}
fn display(c:vec3<f32>)->vec3<f32>{return select(c,pow(max(c,vec3<f32>(0.0)),vec3<f32>(1.0/2.2)),cam.params.w>0.5);}
fn quad(i:u32)->vec2<f32>{var a=array<vec2<f32>,6>(vec2<f32>(0.,0.),vec2<f32>(1.,0.),vec2<f32>(0.,1.),vec2<f32>(0.,1.),vec2<f32>(1.,0.),vec2<f32>(1.,1.));return a[i];}
struct VOut { @builtin(position) pos:vec4<f32>, @location(0) uv:vec2<f32>, @location(1) @interpolate(flat) rate:f32 };
@vertex fn vs_sprite(@builtin(vertex_index) i:u32,@location(0) transform:vec4<f32>,@location(1) rate:f32)->VOut{
 let q=quad(i);let h=transform.w;let width=h*sprite.cell.x/sprite.cell.y;
 let p=transform.xyz+cam.right.xyz*((q.x-0.5)*width)+vec3<f32>(0.,q.y*h,0.);
 var o:VOut;o.pos=project(p);o.uv=vec2<f32>(q.x,1.-q.y);o.rate=rate;return o;
}
@fragment fn fs_sprite(v:VOut)->@location(0) vec4<f32>{
 let frame=u32(floor(fract(cam.params.z*v.rate/sprite.cell.z)*sprite.sheet.w));let cols=u32(sprite.sheet.z);
 let base=vec2<f32>(f32(frame%cols),f32(frame/cols))*sprite.cell.xy;
 let uv=(base+vec2<f32>(0.5)+v.uv*(sprite.cell.xy-vec2<f32>(1.0)))/sprite.sheet.xy;
 let color=textureSample(tex,samp,uv);if color.a<0.35{discard;}return vec4<f32>(display(color.rgb),1.0);
}
@vertex fn vs_ground(@builtin(vertex_index) i:u32)->VOut{
 let q=quad(i);let xz=(q-vec2<f32>(0.5))*1600.;var o:VOut;o.pos=project(vec3<f32>(xz.x,-0.04,xz.y));o.uv=xz;o.rate=0.;return o;
}
@fragment fn fs_ground(v:VOut)->@location(0) vec4<f32>{
 let p=v.uv/5.;let d=abs(fract(p+0.5)-0.5)/max(fwidth(p),vec2<f32>(0.0001));let line=1.-clamp(min(d.x,d.y),0.,1.);
 let color=mix(vec3<f32>(0.075,0.115,0.09),vec3<f32>(0.17,0.24,0.19),line*0.45);return vec4<f32>(display(color),1.);
}

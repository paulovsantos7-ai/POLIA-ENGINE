use super::camera::V3;
use crate::ffi::EntitySnapshot;
use wgpu::util::DeviceExt;
const CAP:usize=32768;
// GAIA_MATERIALS_01: two immutable sRGB albedos, prefiltered offline.
const MATERIAL_SIZE:u32=1024;
const MATERIAL_MIPS:u32=11;
const MATERIAL_BYTES:&[u8]=include_bytes!("../../../assets/gaia_materials_01/terrain.rgba");
fn material_texture(device:&wgpu::Device,queue:&wgpu::Queue)->wgpu::Texture {
 let tex=device.create_texture(&wgpu::TextureDescriptor{
  label:Some("GAIA forest + pebbles"),size:wgpu::Extent3d{width:MATERIAL_SIZE,height:MATERIAL_SIZE,depth_or_array_layers:2},
  mip_level_count:MATERIAL_MIPS,sample_count:1,dimension:wgpu::TextureDimension::D2,
  format:wgpu::TextureFormat::Rgba8UnormSrgb,usage:wgpu::TextureUsages::TEXTURE_BINDING|wgpu::TextureUsages::COPY_DST,view_formats:&[]
 });
 let mut offset=0usize;
 for layer in 0..2u32 {for mip in 0..MATERIAL_MIPS {
  let side=(MATERIAL_SIZE>>mip).max(1);let len=(side*side*4)as usize;
  queue.write_texture(wgpu::ImageCopyTexture{texture:&tex,mip_level:mip,origin:wgpu::Origin3d{x:0,y:0,z:layer},aspect:wgpu::TextureAspect::All},
   &MATERIAL_BYTES[offset..offset+len],wgpu::ImageDataLayout{offset:0,bytes_per_row:Some(side*4),rows_per_image:Some(side)},
   wgpu::Extent3d{width:side,height:side,depth_or_array_layers:1});offset+=len;
 }}
 assert_eq!(offset,MATERIAL_BYTES.len(),"GAIA material pack size");
 eprintln!("GAIA_MATERIALS_READY: layers=2 size=1024 mips=11 rgba_bytes={offset}");
 tex
}
#[repr(C)]
#[derive(Clone,Copy,bytemuck::Pod,bytemuck::Zeroable)]
struct Vertex{pos:[f32;3],color:[f32;3],kind:f32}
fn v(out:&mut Vec<Vertex>,p:V3,c:[f32;3],kind:f32){out.push(Vertex{pos:p.arr(),color:c,kind});}
fn tri(out:&mut Vec<Vertex>,p:[V3;3],c:[f32;3],kind:f32){for x in p{v(out,x,c,kind)}}
fn quad(out:&mut Vec<Vertex>,p:[V3;4],c:[f32;3],kind:f32){tri(out,[p[0],p[1],p[2]],c,kind);tri(out,[p[0],p[2],p[3]],c,kind);}
pub(super) fn height(x:f32,z:f32)->f32{let d=x-20.*(z*0.012).sin();4.+2.8*(x*0.045).sin()*(z*0.033).cos()+1.5*(z*0.075).sin()+0.00035*d*d-3.5*(-(d/12.).powi(2)).exp()}
fn terrain(x:f32,z:f32)->V3{
 let far=((x.abs()-220.).max(0.)+(z.abs()-270.).max(0.))*0.24;
 V3::new(x,height(x,z)+far*(1.+0.6*(x*0.028+z*0.019).sin()),z)
}
fn tree(out:&mut Vec<Vertex>,x:f32,z:f32,h:f32,dead:bool){
 let p=terrain(x,z);let top=p+V3::new(0.,h,0.);let trunk=[0.18,0.12,0.075];
 for k in 0..6 {let a=k as f32*std::f32::consts::TAU/6.;let b=(k+1)as f32*std::f32::consts::TAU/6.;let d=V3::new(a.cos(),0.,a.sin());let e=V3::new(b.cos(),0.,b.sin());quad(out,[p+d*0.32,p+e*0.32,top+e*0.13,top+d*0.13],trunk,0.);}
 if !dead {for j in 0..3{let y=h*(0.28+j as f32*0.20);let r=h*(0.35-j as f32*0.075);let c=[0.085+j as f32*0.018,0.20+j as f32*0.026,0.12];for k in 0..7{let a=k as f32*std::f32::consts::TAU/7.;let b=(k+1)as f32*std::f32::consts::TAU/7.;tri(out,[p+V3::new(r*a.cos(),y,r*a.sin()),p+V3::new(r*b.cos(),y,r*b.sin()),p+V3::new(0.,y+h*0.50,0.)],c,0.);}}}
 else {for k in 0..4 {let a=k as f32*1.57;let b=p+V3::new(0.,h*0.62,0.);let t=b+V3::new(a.cos()*h*0.44,h*0.25,a.sin()*h*0.44);tri(out,[b+V3::new(0.15,0.,0.),b-V3::new(0.15,0.,0.),t],trunk,0.);}}
}
fn ring(out:&mut Vec<Vertex>,p:V3,r:f32,t:f32,c:[f32;3],horizontal:bool){
 let at=|a:f32,r:f32|{if horizontal{p+V3::new(a.cos()*r,0.,a.sin()*r)}else{p+V3::new(a.cos()*r,a.sin()*r,0.)}};
 for k in 0..48 {let a=k as f32*std::f32::consts::TAU/48.;let b=(k+1)as f32*std::f32::consts::TAU/48.;quad(out,[at(a,r-t),at(b,r-t),at(b,r+t),at(a,r+t)],c,1.);}
}
fn seed(out:&mut Vec<Vertex>,p:V3,t:f32){let top=p+V3::new(0.,1.5,0.);let bot=p-V3::new(0.,1.5,0.);for k in 0..4 {let a=k as f32*1.5708+t;let b=(k+1)as f32*1.5708+t;let l=p+V3::new(a.cos(),0.,a.sin());let r=p+V3::new(b.cos(),0.,b.sin());tri(out,[top,l,r],[1.,0.76,0.17],1.);tri(out,[bot,r,l],[0.95,0.35,0.06],1.);}}
fn make_terrain()->Vec<Vertex>{
 let mut out=Vec::new();let step=5.;for iz in -100..100 {for ix in -100..100{let x=ix as f32*step;let z=iz as f32*step;let d=x-20.*(z*0.012).sin();let alt=height(x,z);let c=if x.abs()>320. && alt>45.{[0.45,0.48,0.49]}else{[0.19+0.07*(x*0.02).sin().abs(),0.30+0.065*(z*0.03).cos(),0.135]};quad(&mut out,[terrain(x,z),terrain(x+step,z),terrain(x+step,z+step),terrain(x,z+step)],c,3.);if d.abs()<16. && z.abs()<280.{let water=1.9;quad(&mut out,[V3::new(x,water,z),V3::new(x+step,water,z),V3::new(x+step,water,z+step),V3::new(x,water,z+step)],[0.075,0.26,0.31],2.);}}}
 // Stable, deterministic scatter. Reserve the restoration sites for dynamic trees.
 for i in 0..1500u32 {let a=i.wrapping_mul(1664525).wrapping_add(1013904223);let b=a.wrapping_mul(1664525).wrapping_add(1013904223);let x=(a%56000)as f32/100.-280.;let z=(b%56000)as f32/100.-280.;if (x-20.*(z*0.012).sin()).abs()<18. || (x*x+(z-93.).powi(2)).sqrt()<17. || ((x-145.).powi(2)+(z-170.).powi(2)).sqrt()<20. {continue;}tree(&mut out,x,z,4.5+(a%500)as f32/100.,false);}
 out
}
pub(super) struct Valley{pipeline:wgpu::RenderPipeline,uniform:wgpu::Buffer,group:wgpu::BindGroup,terrain:wgpu::Buffer,terrain_count:u32,dynamic:wgpu::Buffer,vertices:Vec<Vertex>}
impl Valley{
 pub fn new(device:&wgpu::Device,queue:&wgpu::Queue,format:wgpu::TextureFormat)->Self{
  let shader=device.create_shader_module(wgpu::ShaderModuleDescriptor{label:Some("GAIA valley"),source:wgpu::ShaderSource::Wgsl(include_str!("../robin.wgsl").into())});
  let uniform=device.create_buffer(&wgpu::BufferDescriptor{label:Some("robin camera"),size:80,usage:wgpu::BufferUsages::UNIFORM|wgpu::BufferUsages::COPY_DST,mapped_at_creation:false});
  let materials=material_texture(device,queue);
  let material_view=materials.create_view(&wgpu::TextureViewDescriptor{dimension:Some(wgpu::TextureViewDimension::D2Array),..Default::default()});
  let material_sampler=device.create_sampler(&wgpu::SamplerDescriptor{label:Some("GAIA repeat trilinear"),address_mode_u:wgpu::AddressMode::Repeat,address_mode_v:wgpu::AddressMode::Repeat,mag_filter:wgpu::FilterMode::Linear,min_filter:wgpu::FilterMode::Linear,mipmap_filter:wgpu::FilterMode::Linear,..Default::default()});
  let layout=device.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor{label:Some("valley camera layout"),entries:&[wgpu::BindGroupLayoutEntry{binding:0,visibility:wgpu::ShaderStages::VERTEX_FRAGMENT,ty:wgpu::BindingType::Buffer{ty:wgpu::BufferBindingType::Uniform,has_dynamic_offset:false,min_binding_size:wgpu::BufferSize::new(80)},count:None},
   wgpu::BindGroupLayoutEntry{binding:1,visibility:wgpu::ShaderStages::FRAGMENT,ty:wgpu::BindingType::Texture{sample_type:wgpu::TextureSampleType::Float{filterable:true},view_dimension:wgpu::TextureViewDimension::D2Array,multisampled:false},count:None},
   wgpu::BindGroupLayoutEntry{binding:2,visibility:wgpu::ShaderStages::FRAGMENT,ty:wgpu::BindingType::Sampler(wgpu::SamplerBindingType::Filtering),count:None}]});
  let group=device.create_bind_group(&wgpu::BindGroupDescriptor{label:Some("valley camera group"),layout:&layout,entries:&[wgpu::BindGroupEntry{binding:0,resource:uniform.as_entire_binding()},wgpu::BindGroupEntry{binding:1,resource:wgpu::BindingResource::TextureView(&material_view)},wgpu::BindGroupEntry{binding:2,resource:wgpu::BindingResource::Sampler(&material_sampler)}]});
  let pl=device.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor{label:Some("valley layout"),bind_group_layouts:&[&layout],push_constant_ranges:&[]});
  let pipeline=device.create_render_pipeline(&wgpu::RenderPipelineDescriptor{label:Some("valley pipeline"),layout:Some(&pl),vertex:wgpu::VertexState{module:&shader,entry_point:"vs_main",buffers:&[wgpu::VertexBufferLayout{array_stride:28,step_mode:wgpu::VertexStepMode::Vertex,attributes:&wgpu::vertex_attr_array![0=>Float32x3,1=>Float32x3,2=>Float32]}]},fragment:Some(wgpu::FragmentState{module:&shader,entry_point:"fs_main",targets:&[Some(wgpu::ColorTargetState{format,blend:None,write_mask:wgpu::ColorWrites::ALL})]}),primitive:wgpu::PrimitiveState::default(),depth_stencil:Some(wgpu::DepthStencilState{format:wgpu::TextureFormat::Depth32Float,depth_write_enabled:true,depth_compare:wgpu::CompareFunction::Less,stencil:wgpu::StencilState::default(),bias:wgpu::DepthBiasState::default()}),multisample:wgpu::MultisampleState::default(),multiview:None});
  let data=make_terrain();let terrain_count=data.len()as u32;let terrain=device.create_buffer_init(&wgpu::util::BufferInitDescriptor{label:Some("GAIA terrain"),contents:bytemuck::cast_slice(&data),usage:wgpu::BufferUsages::VERTEX});let dynamic=device.create_buffer(&wgpu::BufferDescriptor{label:Some("VITA objects"),size:(CAP*28)as u64,usage:wgpu::BufferUsages::VERTEX|wgpu::BufferUsages::COPY_DST,mapped_at_creation:false});
  Self{pipeline,uniform,group,terrain,terrain_count,dynamic,vertices:Vec::with_capacity(CAP)}
 }
 pub fn update(&mut self,queue:&wgpu::Queue,uniform:&[[f32;4];5],records:&[EntitySnapshot],pos:V3,roll:f32,speed:f32,t:f32){
  queue.write_buffer(&self.uniform,0,bytemuck::cast_slice(uniform));let out=&mut self.vertices;out.clear();
  for o in records {let p=V3::new(o.x,o.y,o.z);let used=o.flags==2;match o.state{
   1 if !used=>seed(out,p,t),
   2 if !used=>ring(out,p,o.vx,0.27,[0.19,0.85,0.88],false),
   3=>{for k in 0..9{let phase=(t*0.42+k as f32/9.).fract();let y=height(p.x,p.z)+3.+phase*58.;ring(out,V3::new(p.x,y,p.z),o.vx*(0.58+0.27*phase),0.11,[0.48,0.77,0.72],true);}},
   4=>{let c=if used{[0.36,0.79,0.19]}else{[0.33,0.33,0.29]};let r=o.vx;for k in 0..40 {let a=k as f32*std::f32::consts::TAU/40.;let b=(k+1)as f32*std::f32::consts::TAU/40.;let q=|a:f32|{let x=p.x+r*a.cos();let z=p.z+r*a.sin();V3::new(x,height(x,z)+0.18,z)};tri(out,[V3::new(p.x,height(p.x,p.z)+0.18,p.z),q(a),q(b)],c,0.);}for k in 0..8 {let a=k as f32*std::f32::consts::TAU/8.;tree(out,p.x+r*0.65*a.cos(),p.z+r*0.65*a.sin(),4.5,!used);}
    if used{for k in 0..18{let a=k as f32*2.399;let rr=r*(k as f32/18.).sqrt();let x=p.x+rr*a.cos();let z=p.z+rr*a.sin();seed(out,V3::new(x,height(x,z)+0.6+(t*2.+k as f32).sin().abs()*0.5,z),t);}}
   },_=>{}
  }}
  // Short world-space wind ribbons. Cosmetic, never authoritative gameplay.
  if speed>21.||roll.abs()>0.45{let right=V3::new(uniform[1][0],uniform[1][1],uniform[1][2]);let f=V3::new(uniform[3][0],0.,uniform[3][2]).norm();for side in [-1.,1.] {let p=pos+right*(side*2.4);let q=p-f*(3.+speed*0.14);quad(out,[p,p+V3::new(0.,0.12,0.),q+V3::new(0.,0.045,0.),q],[0.67,0.83,0.84],1.);}}
  assert!(out.len()<=CAP);if !out.is_empty(){queue.write_buffer(&self.dynamic,0,bytemuck::cast_slice(out));}
 }
 pub fn draw(&self,encoder:&mut wgpu::CommandEncoder,view:&wgpu::TextureView,depth:&wgpu::TextureView){let mut pass=encoder.begin_render_pass(&wgpu::RenderPassDescriptor{label:Some("GAIA / VITA"),color_attachments:&[Some(wgpu::RenderPassColorAttachment{view,resolve_target:None,ops:wgpu::Operations{load:wgpu::LoadOp::Load,store:wgpu::StoreOp::Store}})],depth_stencil_attachment:Some(wgpu::RenderPassDepthStencilAttachment{view:depth,depth_ops:Some(wgpu::Operations{load:wgpu::LoadOp::Clear(1.),store:wgpu::StoreOp::Discard}),stencil_ops:None}),occlusion_query_set:None,timestamp_writes:None});pass.set_pipeline(&self.pipeline);pass.set_bind_group(0,&self.group,&[]);pass.set_vertex_buffer(0,self.terrain.slice(..));pass.draw(0..self.terrain_count,0..1);if !self.vertices.is_empty(){pass.set_vertex_buffer(0,self.dynamic.slice(..));pass.draw(0..self.vertices.len()as u32,0..1);}}
}

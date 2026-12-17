//! Owns GPU resources only; no game, Go, file parsing or authoring state.
use super::packet::Scene;
use wgpu::util::DeviceExt;
const DEPTH:wgpu::TextureFormat=wgpu::TextureFormat::Depth32Float;
fn uniform(device:&wgpu::Device,n:&str,data:&[f32])->wgpu::Buffer{device.create_buffer_init(&wgpu::util::BufferInitDescriptor{label:Some(n),contents:bytemuck::cast_slice(data),usage:wgpu::BufferUsages::UNIFORM|wgpu::BufferUsages::COPY_DST})}
fn uentry(binding:u32,visibility:wgpu::ShaderStages,size:u64)->wgpu::BindGroupLayoutEntry{wgpu::BindGroupLayoutEntry{binding,visibility,ty:wgpu::BindingType::Buffer{ty:wgpu::BufferBindingType::Uniform,has_dynamic_offset:false,min_binding_size:wgpu::BufferSize::new(size)},count:None}}
fn ugroup(d:&wgpu::Device,l:&wgpu::BindGroupLayout,b:&wgpu::Buffer)->wgpu::BindGroup{d.create_bind_group(&wgpu::BindGroupDescriptor{label:None,layout:l,entries:&[wgpu::BindGroupEntry{binding:0,resource:b.as_entire_binding()}]})}
fn pipeline(d:&wgpu::Device,format:wgpu::TextureFormat,shader:&wgpu::ShaderModule,layouts:&[&wgpu::BindGroupLayout],vs:&str,fs:&str,buffers:&[wgpu::VertexBufferLayout],sky:bool)->wgpu::RenderPipeline{
 let l=d.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor{label:None,bind_group_layouts:layouts,push_constant_ranges:&[]});
 d.create_render_pipeline(&wgpu::RenderPipelineDescriptor{label:Some(vs),layout:Some(&l),vertex:wgpu::VertexState{module:shader,entry_point:vs,buffers},fragment:Some(wgpu::FragmentState{module:shader,entry_point:fs,targets:&[Some(wgpu::ColorTargetState{format,blend:None,write_mask:wgpu::ColorWrites::ALL})]}),primitive:wgpu::PrimitiveState::default(),depth_stencil:Some(wgpu::DepthStencilState{format:DEPTH,depth_write_enabled:!sky,depth_compare:if sky{wgpu::CompareFunction::Always}else{wgpu::CompareFunction::Less},stencil:Default::default(),bias:Default::default()}),multisample:Default::default(),multiview:None})
}
struct Batch{_texture:wgpu::Texture,_uniform:wgpu::Buffer,group:wgpu::BindGroup,instances:wgpu::Buffer,count:u32}
pub struct Renderer{camera:wgpu::Buffer,cam_group:wgpu::BindGroup,sky_uniform:wgpu::Buffer,sky_group:wgpu::BindGroup,sky:wgpu::RenderPipeline,ground:wgpu::RenderPipeline,sprite:wgpu::RenderPipeline,batches:Vec<Batch>,slots:Vec<(usize,u64)>,depth:wgpu::TextureView}
fn depth(d:&wgpu::Device,w:u32,h:u32)->wgpu::TextureView{d.create_texture(&wgpu::TextureDescriptor{label:Some("scene depth"),size:wgpu::Extent3d{width:w,height:h,depth_or_array_layers:1},mip_level_count:1,sample_count:1,dimension:wgpu::TextureDimension::D2,format:DEPTH,usage:wgpu::TextureUsages::RENDER_ATTACHMENT,view_formats:&[]}).create_view(&Default::default())}
impl Renderer{
 pub fn new(d:&wgpu::Device,q:&wgpu::Queue,fmt:wgpu::TextureFormat,w:u32,h:u32,scene:&Scene)->Self{
  let cam_layout=d.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor{label:None,entries:&[uentry(0,wgpu::ShaderStages::VERTEX_FRAGMENT,80)]});
  let sky_layout=d.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor{label:None,entries:&[uentry(0,wgpu::ShaderStages::FRAGMENT,32)]});
  let atlas_layout=d.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor{label:None,entries:&[
   wgpu::BindGroupLayoutEntry{binding:0,visibility:wgpu::ShaderStages::FRAGMENT,ty:wgpu::BindingType::Texture{sample_type:wgpu::TextureSampleType::Float{filterable:true},view_dimension:wgpu::TextureViewDimension::D2,multisampled:false},count:None},
   wgpu::BindGroupLayoutEntry{binding:1,visibility:wgpu::ShaderStages::FRAGMENT,ty:wgpu::BindingType::Sampler(wgpu::SamplerBindingType::Filtering),count:None},uentry(2,wgpu::ShaderStages::VERTEX_FRAGMENT,32)]});
  let camera=uniform(d,"scene camera",&[0.;20]);let cam_group=ugroup(d,&cam_layout,&camera);
  let sky_uniform=uniform(d,"sky camera",&[0.;8]);let sky_group=ugroup(d,&sky_layout,&sky_uniform);
  let shader=d.create_shader_module(wgpu::ShaderModuleDescriptor{label:Some("scene shader"),source:wgpu::ShaderSource::Wgsl(include_str!("scene.wgsl").into())});
  let sky_shader=d.create_shader_module(wgpu::ShaderModuleDescriptor{label:Some("caelum shader"),source:wgpu::ShaderSource::Wgsl(include_str!("../caelum.wgsl").into())});
  let sky=pipeline(d,fmt,&sky_shader,&[&sky_layout],"vs_sky","fs_sky",&[],true);
  let ground=pipeline(d,fmt,&shader,&[&cam_layout],"vs_ground","fs_ground",&[],false);
  let attrs=wgpu::vertex_attr_array![0=>Float32x4,1=>Float32];
  let sprite=pipeline(d,fmt,&shader,&[&cam_layout,&atlas_layout],"vs_sprite","fs_sprite",&[wgpu::VertexBufferLayout{array_stride:24,step_mode:wgpu::VertexStepMode::Instance,attributes:&attrs}],false);
  let sampler=d.create_sampler(&wgpu::SamplerDescriptor{label:Some("scene sampler"),mag_filter:wgpu::FilterMode::Linear,min_filter:wgpu::FilterMode::Linear,..Default::default()});
  let mut batches=Vec::with_capacity(scene.assets.len());let mut slots=vec![(0usize,0u64);scene.instances.len()];
  for (i,a) in scene.assets.iter().enumerate(){
   let size=wgpu::Extent3d{width:a.w,height:a.h,depth_or_array_layers:1};
   let texture=d.create_texture(&wgpu::TextureDescriptor{label:Some("shared sprite sheet"),size,mip_level_count:1,sample_count:1,dimension:wgpu::TextureDimension::D2,format:wgpu::TextureFormat::Rgba8UnormSrgb,usage:wgpu::TextureUsages::TEXTURE_BINDING|wgpu::TextureUsages::COPY_DST,view_formats:&[]});
   q.write_texture(wgpu::ImageCopyTexture{texture:&texture,mip_level:0,origin:wgpu::Origin3d::ZERO,aspect:wgpu::TextureAspect::All},&a.pixels,wgpu::ImageDataLayout{offset:0,bytes_per_row:Some(a.w*4),rows_per_image:Some(a.h)},size);
   let view=texture.create_view(&Default::default());let ub=uniform(d,"sprite geometry",&[a.w as f32,a.h as f32,a.cols as f32,a.frames as f32,a.cw as f32,a.ch as f32,a.duration,0.]);
   let group=d.create_bind_group(&wgpu::BindGroupDescriptor{label:None,layout:&atlas_layout,entries:&[wgpu::BindGroupEntry{binding:0,resource:wgpu::BindingResource::TextureView(&view)},wgpu::BindGroupEntry{binding:1,resource:wgpu::BindingResource::Sampler(&sampler)},wgpu::BindGroupEntry{binding:2,resource:ub.as_entire_binding()}]});
   let mut instances=Vec::new();for (idx,v) in scene.instances.iter().enumerate(){if v.asset==i{slots[idx]=(i,instances.len() as u64*24);let p=v.transform;instances.push([p[0],p[1],p[2],p[3],v.rate,0.]);}}
   let b=d.create_buffer_init(&wgpu::util::BufferInitDescriptor{label:Some("scene instance transforms"),contents:bytemuck::cast_slice(&instances),usage:wgpu::BufferUsages::VERTEX|wgpu::BufferUsages::COPY_DST});
   batches.push(Batch{_texture:texture,_uniform:ub,group,instances:b,count:instances.len() as u32});
  }
  Self{camera,cam_group,sky_uniform,sky_group,sky,ground,sprite,batches,slots,depth:depth(d,w,h)}
 }
 pub fn update_instance(&self,q:&wgpu::Queue,idx:usize,pose:[f32;4]){let (batch,offset)=self.slots[idx];q.write_buffer(&self.batches[batch].instances,offset,bytemuck::cast_slice(&pose));}
 pub fn resize(&mut self,d:&wgpu::Device,w:u32,h:u32){self.depth=depth(d,w,h)}
 pub fn draw(&self,d:&wgpu::Device,q:&wgpu::Queue,target:&wgpu::TextureView,cam:&[f32;20],sky:&[f32;8],sky_on:bool){
  q.write_buffer(&self.camera,0,bytemuck::cast_slice(cam));q.write_buffer(&self.sky_uniform,0,bytemuck::cast_slice(sky));
  let mut enc=d.create_command_encoder(&wgpu::CommandEncoderDescriptor{label:Some("scene frame")});
  {let mut pass=enc.begin_render_pass(&wgpu::RenderPassDescriptor{label:Some("SCENA"),color_attachments:&[Some(wgpu::RenderPassColorAttachment{view:target,resolve_target:None,ops:wgpu::Operations{load:wgpu::LoadOp::Clear(wgpu::Color{r:0.015,g:0.02,b:0.025,a:1.}),store:wgpu::StoreOp::Store}})],depth_stencil_attachment:Some(wgpu::RenderPassDepthStencilAttachment{view:&self.depth,depth_ops:Some(wgpu::Operations{load:wgpu::LoadOp::Clear(1.),store:wgpu::StoreOp::Discard}),stencil_ops:None}),timestamp_writes:None,occlusion_query_set:None});
   if sky_on{pass.set_pipeline(&self.sky);pass.set_bind_group(0,&self.sky_group,&[]);pass.draw(0..3,0..1);}
   pass.set_pipeline(&self.ground);pass.set_bind_group(0,&self.cam_group,&[]);pass.draw(0..6,0..1);
   if !self.batches.is_empty(){pass.set_pipeline(&self.sprite);pass.set_bind_group(0,&self.cam_group,&[]);for b in &self.batches{pass.set_bind_group(1,&b.group,&[]);pass.set_vertex_buffer(0,b.instances.slice(..));pass.draw(0..6,0..b.count);}}
  }q.submit(Some(enc.finish()));
 }
}

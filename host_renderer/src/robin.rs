//! Native first playable vertical slice. Gameplay belongs to Go; this module only
//! owns the fixed-step bridge and presentation. No web server, no Blender.
use crate::ffi::EntitySnapshot;
use std::time::Instant;
mod camera;
mod valley;
mod hud;
use camera::{Camera, V3};
use valley::Valley;
const COUNT: usize = 15;
const DT: f64 = 1.0 / 60.0;
const MAX_STEPS: usize = 5;
// Game camera uses a left-handed screen basis; the GLB bake uses Three.js RH.
fn wrap_angle(a:f32)->f32{a.sin().atan2(a.cos())}
fn direction_row(heading:f32, bearing:f32)->u32{
    let step=std::f32::consts::TAU/16.0;
    ((wrap_angle(heading-bearing)/step).round() as i32).rem_euclid(16) as u32
}
#[cfg(test)]
mod direction_tests {
    use super::*;
    #[test] fn rear_front_and_sides(){
        use std::f32::consts::PI;
        assert_eq!(direction_row(0.,PI),8);
        assert_eq!(direction_row(PI,PI),0);
        assert_eq!(direction_row(PI/2.,PI),12);
        assert_eq!(direction_row(-PI/2.,PI),4);
        assert_eq!(direction_row(PI*2.,PI),8);
    }
}
#[link(name="simcore")]
extern "C" {
    fn RobinInit();
    fn RobinStep(input: u32, buffer: *mut EntitySnapshot, capacity: i32) -> i32;
}
struct FlightSession {
    records: [EntitySnapshot; COUNT],
    previous: [EntitySnapshot; COUNT],
    held: u32,
    edges: u32,
    clock: Instant,
    accumulator: f64,
    dropped: u64,
}
impl FlightSession {
    fn new() -> Self {
        unsafe { RobinInit() };
        let mut s=Self{records:[EntitySnapshot::default();COUNT],previous:[EntitySnapshot::default();COUNT],held:0,edges:0,clock:Instant::now(),accumulator:0.0,dropped:0};
        s.step(0);s.previous=s.records;s
    }
    fn step(&mut self, input:u32){
        self.previous=self.records;
        // SAFETY: fixed-size owned aligned buffer, serialized calls, ABI v1.
        let n=unsafe{RobinStep(input,self.records.as_mut_ptr(),COUNT as i32)};
        assert_eq!(n,COUNT as i32,"Robin ABI mismatch");
        assert!(self.records.iter().all(|r| [r.x,r.y,r.z,r.vx,r.vy].iter().all(|v| v.is_finite())),"Robin nonfinite state");
        if self.records[0].state<self.previous[0].state {self.previous=self.records;}
    }
    fn advance(&mut self, now:Instant)->f32{
        let elapsed=now.saturating_duration_since(self.clock).as_secs_f64();self.clock=now;
        self.accumulator+=elapsed;
        for _ in 0..MAX_STEPS {if self.accumulator<DT{break;}let mask=self.held|self.edges;self.edges=0;self.step(mask);self.accumulator-=DT;}
        if self.accumulator>=DT{self.dropped+=(self.accumulator/DT).floor() as u64;self.accumulator%=DT;}
        (self.accumulator/DT) as f32
    }
    fn key(&mut self,bit:u32,down:bool){if down {if self.held&bit==0 {self.edges|=bit;}self.held|=bit;}else{self.held&=!bit;}}
    fn position(&self,a:f32)->V3{let p=self.previous[0];let q=self.records[0];V3::new(p.x,p.y,p.z).lerp(V3::new(q.x,q.y,q.z),a)}
}
pub struct Robin {
    session: FlightSession,
    camera: Camera,
    valley: Valley,
    hud: hud::Hud,
    depth: wgpu::TextureView,
    depth_size: (u32,u32),
    last: Instant,
    title_at: Instant,
    elapsed: f32,
    pub sky: [f32;8],
    pub sprite: [f32;12],
    visual_heading: f32,
}
impl Robin {
    pub fn new(device:&wgpu::Device,queue:&wgpu::Queue,format:wgpu::TextureFormat,w:u32,h:u32)->Self{
        let session=FlightSession::new();let camera=Camera::new(session.position(1.0));
        let now=Instant::now();
        Self{session,camera,valley:Valley::new(device,queue,format),hud:hud::Hud::new(device,format),depth:Self::depth(device,w,h),depth_size:(w,h),last:now,title_at:now,elapsed:0.0,sky:[0.;8],sprite:[0.;12],visual_heading:0.0}
    }
    fn depth(device:&wgpu::Device,w:u32,h:u32)->wgpu::TextureView{
        device.create_texture(&wgpu::TextureDescriptor{label:Some("robin_depth"),size:wgpu::Extent3d{width:w.max(1),height:h.max(1),depth_or_array_layers:1},mip_level_count:1,sample_count:1,dimension:wgpu::TextureDimension::D2,format:wgpu::TextureFormat::Depth32Float,usage:wgpu::TextureUsages::RENDER_ATTACHMENT,view_formats:&[]}).create_view(&Default::default())
    }
    pub fn key(&mut self,bit:u32,down:bool){self.session.key(bit,down);}
    pub fn clear(&mut self){self.session.held=0;self.session.edges=0;}
    pub fn update(&mut self,device:&wgpu::Device,queue:&wgpu::Queue,now:Instant,size:(u32,u32),manual:f32,clouds:bool){
        if self.depth_size!=size {self.depth=Self::depth(device,size.0,size.1);self.depth_size=size;}
        let dt=now.saturating_duration_since(self.last).as_secs_f32().min(0.1);self.last=now;self.elapsed+=dt;
        let old_tick = self.session.records[0].state;
        let alpha=self.session.advance(now);let p=self.session.records[0];let meta=self.session.records[1];let pos=self.session.position(alpha);
        if p.state < old_tick { self.camera=Camera::new(pos); self.visual_heading=meta.x; }
        let aspect=size.0 as f32/size.1 as f32;
        self.camera.update(pos,meta.x,p.vx,dt,aspect);
        self.sky=[aspect,self.camera.yaw(),self.camera.pitch(),manual,self.elapsed,if clouds{1.0}else{0.0},self.camera.tan_half,1.0];
        let projected=self.camera.project(pos);
        // Heading follows actual horizontal displacement, not the camera or a fixed side sprite.
        let prev=self.session.previous[0];
        let dx=p.x-prev.x; let dz=p.z-prev.z;
        let target=if dx.hypot(dz)>0.001 {dx.atan2(dz)} else {meta.x};
        self.visual_heading=wrap_angle(self.visual_heading+wrap_angle(target-self.visual_heading)*(1.0-(-12.0*dt).exp()));
        let row=direction_row(self.visual_heading,self.camera.bearing_to_eye(pos));
        let bank=(meta.y*0.72-p.vy*0.55).clamp(-0.95,0.95);
        let frame_time=if self.session.held&32!=0 {0.20} else {self.elapsed*0.60};
        self.sprite=[aspect,frame_time,manual,0.5/192.0,projected[0],projected[1],0.38,bank,row as f32,1.0,0.0,0.0];
        let uniform=self.camera.uniform(aspect,self.elapsed,manual);
        self.valley.update(queue,&uniform,&self.session.records[2..],pos,meta.y,p.vx,self.elapsed);
        self.hud.update(queue,[p.hp as f32/1000.,p.flags as f32,meta.flags as f32,aspect,meta.state as f32,manual,0.,0.]);
    }
    pub fn draw(&self,encoder:&mut wgpu::CommandEncoder,view:&wgpu::TextureView){self.valley.draw(encoder,view,&self.depth);}
    pub fn draw_hud<'a>(&'a self, pass: &mut wgpu::RenderPass<'a>) { self.hud.draw(pass); }
    pub fn title(&mut self,now:Instant)->Option<String>{
        if now.duration_since(self.title_at).as_secs_f32()<0.5{return None;}self.title_at=now;
        let p=self.session.records[0];let m=self.session.records[1];
        let label = if m.flags == 2 { "VALE RESTAURADO" } else { "Sinais de Aurora" };
        Some(format!("ROBIN • {label} | Sementes {} | Vale {}/2 | Combo {} | Energia {}% | {:0.0} m/s | ticks descartados {}",p.flags,m.flags,m.state,p.hp/10,p.vx,self.session.dropped))
    }
}

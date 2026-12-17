//! Actor input and bounded transform updates. No GPU resource ownership.
use super::packet::{Scene, Instance};
#[derive(Default)]
pub struct Input { pub forward:bool,pub back:bool,pub left:bool,pub right:bool,pub up:bool,pub down:bool }
impl Input {
 pub fn active(&self)->bool { self.forward||self.back||self.left||self.right||self.up||self.down }
}
pub struct Motion { actors:Vec<usize>, poses:Vec<Instance>, selected:usize, pub input:Input }
impl Motion {
 pub fn new(scene:&Scene)->Self {
  let actors=scene.instances.iter().enumerate().filter_map(|(i,v)| (v.speed>0.).then_some(i)).collect();
  Self{actors,poses:scene.instances.clone(),selected:0,input:Input::default()}
 }
 pub fn selected(&self)->Option<usize>{self.actors.get(self.selected).copied()}
 pub fn cycle(&mut self){if !self.actors.is_empty(){self.selected=(self.selected+1)%self.actors.len();}}
 pub fn title(&self)->String{match self.selected(){Some(i)=>format!("POLIA | Actor {}/{} (instance {}) | WASD Q/E | Tab | F follow | arrows zoom",self.selected+1,self.actors.len(),i+1),None=>"POLIA | No controlled actors | arrows zoom".into()}}
 pub fn active(&self)->bool{self.selected().is_some()&&self.input.active()}
 pub fn focus(&self)->Option<[f32;3]>{let p=self.poses[self.selected()?].transform;Some([p[0],p[1]+p[3]*0.5,p[2]])}
 pub fn step(&mut self,dt:f32,yaw:f32)->Option<(usize,[f32;4])>{
  let idx=self.selected()?;
  if !self.input.active()||!dt.is_finite()||!yaw.is_finite() {return None;}
  let axis=|a:bool,b:bool| (a as u8 as f32)-(b as u8 as f32);
  let right=axis(self.input.right,self.input.left);let forward=axis(self.input.forward,self.input.back);let up=axis(self.input.up,self.input.down);
  let length=(right*right+forward*forward+up*up).sqrt().max(1.0);
  let d=self.poses[idx].speed*dt.clamp(0.,0.05)/length;let (sy,cy)=yaw.sin_cos();
  let pose=&mut self.poses[idx].transform;let old=*pose;
  pose[0]=(pose[0]+(right*cy+forward*sy)*d).clamp(-280.,280.);
  pose[1]=(pose[1]+up*d).clamp(-20.,150.);
  pose[2]=(pose[2]+(-right*sy+forward*cy)*d).clamp(-270.,270.);
  if old==*pose {None}else{Some((idx,*pose))}
 }
}
#[cfg(test)] mod tests {
 use super::*;use super::super::packet::Asset;
 fn scene()->Scene { let asset=|frames|Asset{w:1,h:1,cols:1,frames,cw:1,ch:1,duration:1.,pixels:vec![]};Scene{sky:true,clouds:false,assets:vec![asset(1),asset(16)],instances:vec![Instance{asset:0,transform:[0.,0.,0.,1.],speed:0.,rate:0.6},Instance{asset:1,transform:[0.,0.,0.,1.],speed:6.,rate:0.6},Instance{asset:1,transform:[10.,0.,0.,1.],speed:6.,rate:0.6}]} }
 #[test] fn selects_only_animated(){let mut m=Motion::new(&scene());assert_eq!(m.selected(),Some(1));m.cycle();assert_eq!(m.selected(),Some(2));m.cycle();assert_eq!(m.selected(),Some(1));}
 #[test] fn moves_one_instance(){let mut m=Motion::new(&scene());m.input.right=true;let (i,p)=m.step(0.05,0.).unwrap();assert_eq!(i,1);assert!((p[0]-0.3).abs()<1e-6);assert_eq!(m.poses[2].transform[0],10.);assert_eq!(m.poses[0].transform[0],0.);}
 #[test] fn diagonal_normalized(){let mut m=Motion::new(&scene());m.input.right=true;m.input.forward=true;let (_,p)=m.step(0.05,0.).unwrap();assert!((p[0].hypot(p[2])-0.3).abs()<1e-6);}
 #[test] fn clamped(){let mut m=Motion::new(&scene());m.poses[1].transform[0]=279.99;m.input.right=true;assert_eq!(m.step(2.,0.).unwrap().1[0],280.);assert!(m.step(2.,0.).is_none());}
 #[test] fn empty_safe(){let mut s=scene();s.instances.clear();let mut m=Motion::new(&s);m.cycle();assert!(m.step(0.05,0.).is_none());}
 #[test] fn explicit_control(){let mut s=scene();s.instances[0].speed=2.;s.instances[1].speed=0.;let mut m=Motion::new(&s);assert_eq!(m.selected(),Some(0));m.input.right=true;assert!((m.step(0.05,0.).unwrap().1[0]-0.1).abs()<1e-6);m.cycle();assert_eq!(m.selected(),Some(2));}
 #[test] fn no_input(){let mut m=Motion::new(&scene());assert!(m.step(0.05,0.).is_none());}
}

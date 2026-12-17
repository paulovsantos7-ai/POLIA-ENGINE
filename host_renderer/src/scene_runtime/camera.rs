//! Simple orbit camera in world meters. Independent of actors and GPU.
use super::packet::Scene;
pub struct Camera{pub target:[f32;3],pub yaw:f32,pub pitch:f32,pub distance:f32}
impl Camera{
 pub fn new(s:&Scene)->Self{
  let mut lo=[-3f32,0.,-3.];let mut hi=[3f32,4.,3.];
  for i in &s.instances{let [x,y,z,h]=i.transform;for (k,v) in [x-h,y,z-h].iter().enumerate(){lo[k]=lo[k].min(*v)}for (k,v) in [x+h,y+h,z+h].iter().enumerate(){hi[k]=hi[k].max(*v)}}
  let target=std::array::from_fn(|k|(lo[k]+hi[k])*0.5);let distance=((hi[0]-lo[0]).max(hi[1]-lo[1]).max(hi[2]-lo[2])*1.7).max(12.);
  Self{target,yaw:0.0,pitch:-0.30,distance}
 }
 pub fn uniforms(&self,aspect:f32,time:f32,manual:f32,clouds:bool)->([f32;20],[f32;8]){
  let (sy,cy)=self.yaw.sin_cos();let (sp,cp)=self.pitch.sin_cos();let f=[sy*cp,sp,cy*cp];let r=[cy,0.,-sy];let u=[-sy*sp,cp,-cy*sp];let e:[f32;3]=std::array::from_fn(|k|self.target[k]-f[k]*self.distance);
  ([e[0],e[1],e[2],0.,r[0],r[1],r[2],0.,u[0],u[1],u[2],0.,f[0],f[1],f[2],0.,aspect,0.520567,time,manual],[aspect,self.yaw,self.pitch,manual,time,if clouds{1.}else{0.},0.520567,1.])
 }
}

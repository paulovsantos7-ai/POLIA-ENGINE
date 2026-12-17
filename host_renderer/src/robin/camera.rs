use std::ops::{Add,Sub,Mul};
#[derive(Clone,Copy,Debug)]
pub(super) struct V3 {pub x:f32,pub y:f32,pub z:f32}
impl V3 {
 pub fn new(x:f32,y:f32,z:f32)->Self{Self{x,y,z}}
 pub fn dot(self,b:Self)->f32{self.x*b.x+self.y*b.y+self.z*b.z}
 pub fn cross(self,b:Self)->Self{Self::new(self.y*b.z-self.z*b.y,self.z*b.x-self.x*b.z,self.x*b.y-self.y*b.x)}
 pub fn norm(self)->Self{self*(1.0/self.dot(self).sqrt().max(0.0001))}
 pub fn lerp(self,b:Self,t:f32)->Self{self+(b-self)*t}
 pub fn arr(self)->[f32;3]{[self.x,self.y,self.z]}
 fn vec4(self)->[f32;4]{[self.x,self.y,self.z,0.]}
}
impl Add for V3{type Output=Self;fn add(self,b:Self)->Self{Self::new(self.x+b.x,self.y+b.y,self.z+b.z)}}
impl Sub for V3{type Output=Self;fn sub(self,b:Self)->Self{Self::new(self.x-b.x,self.y-b.y,self.z-b.z)}}
impl Mul<f32> for V3{type Output=Self;fn mul(self,b:f32)->Self{Self::new(self.x*b,self.y*b,self.z*b)}}
pub(super) struct Camera{eye:V3,look:V3,right:V3,up:V3,forward:V3,aspect:f32,pub tan_half:f32}
impl Camera{
 pub fn new(pos:V3)->Self{Self{eye:pos+V3::new(0.,5.,-17.),look:pos+V3::new(0.,4.,12.),right:V3::new(1.,0.,0.),up:V3::new(0.,1.,0.),forward:V3::new(0.,0.,1.),aspect:16./9.,tan_half:0.52}}
 pub fn update(&mut self,pos:V3,yaw:f32,speed:f32,dt:f32,aspect:f32){
  let f=V3::new(yaw.sin(),0.,yaw.cos());
  let desired_eye=pos-f*17.+V3::new(0.,5.4,0.);
  let desired_look=pos+f*13.+V3::new(0.,3.6,0.);
  self.eye=self.eye.lerp(desired_eye,1.-(-4.0*dt).exp());
  self.look=self.look.lerp(desired_look,1.-(-5.5*dt).exp());
  // Keep camera out of terrain even during low passes.
  self.eye.y=self.eye.y.max(super::valley::height(self.eye.x,self.eye.z)+2.5);
  self.forward=(self.look-self.eye).norm();
  self.right=V3::new(0.,1.,0.).cross(self.forward).norm();
  self.up=self.forward.cross(self.right).norm();
  self.aspect=aspect;
  let target= ( (55.+10.*((speed-16.)/22.).clamp(0.,1.)).to_radians()*0.5 ).tan();
  self.tan_half+=(target-self.tan_half)*(1.-(-3.2*dt).exp());
 }
 pub fn bearing_to_eye(&self,p:V3)->f32{let d=self.eye-p;d.x.atan2(d.z)}
 pub fn yaw(&self)->f32{self.forward.x.atan2(self.forward.z)}
 pub fn pitch(&self)->f32{self.forward.y.clamp(-1.,1.).asin()}
 pub fn project(&self,p:V3)->[f32;2]{let rel=p-self.eye;let z=rel.dot(self.forward).max(0.5);[(rel.dot(self.right)/(z*self.tan_half*self.aspect)).clamp(-0.85,0.85),(rel.dot(self.up)/(z*self.tan_half)).clamp(-0.8,0.65)]}
 pub fn uniform(&self,aspect:f32,t:f32,manual:f32)->[[f32;4];5]{[self.eye.vec4(),self.right.vec4(),self.up.vec4(),self.forward.vec4(),[aspect,self.tan_half,t,manual]]}
}

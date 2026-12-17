//! Bounded, path-free native packet. No JSON parser, external paths or FFI.
use std::{fs::File,io::Read,path::Path};
const MAX:usize=32*1024*1024+8192;
#[derive(Debug)] pub struct Asset {pub w:u32,pub h:u32,pub cols:u32,pub frames:u32,pub cw:u32,pub ch:u32,pub duration:f32,pub pixels:Vec<u8>}
#[derive(Debug,Clone,Copy)] pub struct Instance {pub asset:usize,pub transform:[f32;4],pub speed:f32,pub rate:f32}
#[derive(Debug)] pub struct Scene {pub sky:bool,pub clouds:bool,pub assets:Vec<Asset>,pub instances:Vec<Instance>}
struct Reader<'a>{b:&'a[u8],p:usize}
impl<'a> Reader<'a>{fn take(&mut self,n:usize)->Result<&'a[u8],String>{let end=self.p.checked_add(n).ok_or("overflow")?;let x=self.b.get(self.p..end).ok_or("truncated packet")?;self.p=end;Ok(x)} fn u32(&mut self)->Result<u32,String>{Ok(u32::from_le_bytes(self.take(4)?.try_into().unwrap()))} fn f32(&mut self)->Result<f32,String>{let f=f32::from_bits(self.u32()?);if !f.is_finite(){return Err("non-finite float".into())} Ok(f)}}
pub fn load(path:&Path)->Result<Scene,String>{let f=File::open(path).map_err(|e|e.to_string())?;let mut b=Vec::new();f.take(MAX as u64+1).read_to_end(&mut b).map_err(|e|e.to_string())?;parse(&b)}
pub fn parse(b:&[u8])->Result<Scene,String>{
 if b.len()>MAX{return Err("packet too large".into())}
 let mut r=Reader{b,p:0};if r.take(8)?!=b"POLIASC1"{return Err("bad magic".into())}let version=r.u32()?;if version!=1&&version!=2{return Err("bad version".into())}
 let flags=r.u32()?;let na=r.u32()? as usize;let ni=r.u32()? as usize;
 if flags>3||flags==2||na>32||ni>128{return Err("invalid scene limits".into())}
 let mut assets=Vec::with_capacity(na);let mut total=0usize;
 for _ in 0..na{let w=r.u32()?;let h=r.u32()?;let cols=r.u32()?;let frames=r.u32()?;let cw=r.u32()?;let ch=r.u32()?;let duration=r.f32()?;
 if !(1..=8).contains(&cols)||!(1..=32).contains(&frames)||cols>frames||!(1..=256).contains(&cw)||!(1..=256).contains(&ch)||w!=cw*cols||h!=ch*((frames+cols-1)/cols)||w>2048||h>2048||!(0.01..=3600.).contains(&duration){return Err("bad asset dimensions".into())}
 let n=w as usize*h as usize*4;total+=n;if total>32*1024*1024{return Err("texel budget exceeded".into())}
 assets.push(Asset{w,h,cols,frames,cw,ch,duration,pixels:r.take(n)?.to_vec()});}
 let mut instances=Vec::with_capacity(ni);let mut used=vec![false;na];
 for _ in 0..ni{let asset=r.u32()? as usize;let x=r.f32()?;let y=r.f32()?;let z=r.f32()?;let h=r.f32()?;if asset>=na||!(-280.0..=280.0).contains(&x)||!(-20.0..=150.0).contains(&y)||!(-270.0..=270.0).contains(&z)||!(0.25..=30.0).contains(&h){return Err("bad instance".into())}let (speed,rate)=if version==2{(r.f32()?,r.f32()?)}else{(if assets[asset].frames>1{6.}else{0.},0.6)};if !(speed==0.|| (0.25..=30.).contains(&speed))||!(0.0..=2.0).contains(&rate){return Err("bad behavior".into())}used[asset]=true;instances.push(Instance{asset,transform:[x,y,z,h],speed,rate});}
 if r.p!=b.len()||used.iter().any(|v|!*v){return Err("trailing bytes or unused asset".into())}
 Ok(Scene{sky:flags&1!=0,clouds:flags&2!=0,assets,instances})
}
#[cfg(test)]mod tests{use super::*;fn empty()->Vec<u8>{let mut b=b"POLIASC1".to_vec();for v in [1u32,1,0,0]{b.extend(v.to_le_bytes())}b}#[test]fn empty_ok(){let s=parse(&empty()).unwrap();assert!(s.sky);assert!(s.assets.is_empty())}#[test]fn truncated(){let mut b=empty();b.pop();assert!(parse(&b).is_err())}#[test]fn bad_flags(){let mut b=empty();b[12]=2;assert!(parse(&b).is_err())}#[test]fn trailing(){let mut b=empty();b.push(0);assert!(parse(&b).is_err())}}

#[cfg(test)] mod behavior_tests {use super::*;
fn fixture(version:u32,speed:f32,rate:f32)->Vec<u8>{let mut b=b"POLIASC1".to_vec();for v in [version,1,1,1,1,1,1,1,1,1,1f32.to_bits()]{b.extend(v.to_le_bytes());}b.extend([255u8;4]);b.extend(0u32.to_le_bytes());for v in [0f32,0.,0.,1.]{b.extend(v.to_le_bytes());}if version==2{for v in [speed,rate]{b.extend(v.to_le_bytes());}}b}
#[test]fn explicit_behavior(){let s=parse(&fixture(2,4.,0.)).unwrap();assert_eq!(s.instances[0].speed,4.);assert_eq!(s.instances[0].rate,0.);}
#[test]fn legacy_behavior(){let s=parse(&fixture(1,0.,0.)).unwrap();assert_eq!(s.instances[0].speed,0.);assert_eq!(s.instances[0].rate,0.6);}
#[test]fn rejects_invalid(){for (s,r) in [(0.1,0.6),(31.,0.6),(0.,2.1),(f32::NAN,1.)]{assert!(parse(&fixture(2,s,r)).is_err());}}
}

#[allow(dead_code)]
#[path = "../src/ffi.rs"]
mod ffi;
use ffi::EntitySnapshot;
use std::{mem::{align_of,size_of},ptr};
#[link(name="simcore")]
extern "C" {
    fn RobinInit();
    fn RobinStep(input:u32,buffer:*mut EntitySnapshot,capacity:i32)->i32;
}
#[test]
fn robin_packet_v1() {
    assert_eq!(size_of::<EntitySnapshot>(),32);
    assert_eq!(align_of::<EntitySnapshot>(),4);
    let mut out=[EntitySnapshot::default();16];
    out[15].flags=0xdeadbeef;
    unsafe {
        RobinInit();
        assert_eq!(RobinStep(0,ptr::null_mut(),15),0);
        assert_eq!(RobinStep(0,out.as_mut_ptr(),14),0);
        assert_eq!(RobinStep(0,out.as_mut_ptr(),15),15);
    }
    assert_eq!(out[0].state,1);
    assert_eq!(out[15].flags,0xdeadbeef);
    assert_eq!(out[2].state,1);
    assert_eq!(out[2].flags,1);
    assert!(out[..15].iter().all(|r| [r.x,r.y,r.z,r.vx,r.vy].iter().all(|v|v.is_finite())));
}

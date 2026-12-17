struct Status { a: vec4<f32>, b: vec4<f32> };
@group(0) @binding(0) var<uniform> status: Status;
struct Out { @builtin(position) pos: vec4<f32>, @location(0) uv: vec2<f32> };
@vertex fn vs_main(@builtin(vertex_index) i:u32)->Out {
    var o:Out;
    let x=select(-1.0,3.0,i==1u); let y=select(-1.0,3.0,i==2u);
    o.pos=vec4<f32>(x,y,0.0,1.0);o.uv=vec2<f32>((x+1.0)*0.5,(1.0-y)*0.5);return o;
}
fn box_sdf(p:vec2<f32>,center:vec2<f32>,half:vec2<f32>)->f32 {
    let d=abs(p-center)-half;return length(max(d,vec2<f32>(0.0)))+min(max(d.x,d.y),0.0);
}
@fragment fn fs_main(o:Out)->@location(0) vec4<f32>{
    let p=o.uv*vec2<f32>(status.a.w,1.0);
    var result=vec4<f32>(0.0);
    let base=vec2<f32>(0.16,0.055);
    let d=box_sdf(p,base,vec2<f32>(0.125,0.008));
    if d<=0.0 {result=vec4<f32>(0.03,0.07,0.08,0.78);}
    let fill=0.117*clamp(status.a.x,0.0,1.0);
    if fill>0.0 && box_sdf(p,vec2<f32>(base.x-0.117+fill,base.y),vec2<f32>(fill,0.004))<=0.0 {result=vec4<f32>(0.92,0.70,0.26,0.98);}
    for(var j:u32=0u;j<6u;j=j+1u){
        let q=p-vec2<f32>(0.047+f32(j)*0.038,0.086);
        let dist=abs(q.x)+abs(q.y);
        if dist<0.010 {result=select(vec4<f32>(0.12,0.15,0.15,0.78),vec4<f32>(1.0,0.73,0.2,1.0),f32(j)<status.a.y);}
    }
    for(var j:u32=0u;j<2u;j=j+1u){
        let q=p-vec2<f32>(status.a.w-0.055-f32(j)*0.045,0.06);
        let r=length(q);
        if r<0.014 {result=select(vec4<f32>(0.15,0.18,0.18,0.88),vec4<f32>(0.34,0.85,0.40,1.0),f32(j)<status.a.z);}
        if r>=0.011 && r<0.014 {result=vec4<f32>(0.86,0.77,0.49,0.9);}
    }
    // Small combo dots at bottom center, up to six visible.
    for(var j:u32=0u;j<6u;j=j+1u){
        let q=p-vec2<f32>(status.a.w*0.5+(f32(j)-2.5)*0.021,0.94);
        if length(q)<0.005 && f32(j)<status.b.x {result=vec4<f32>(0.34,0.87,0.94,0.95);}
    }
    if result.a<=0.0 {discard;}
    if status.b.y>0.5 {let v=result.rgb;result=vec4<f32>(select(1.055*pow(v,vec3<f32>(1.0/2.4))-vec3<f32>(0.055),v*12.92,v<=vec3<f32>(0.0031308)),result.a);}
    return result;
}

struct Camera {
    eye: vec4<f32>, right: vec4<f32>, up: vec4<f32>, forward: vec4<f32>, params: vec4<f32>,
};
@group(0) @binding(0) var<uniform> camera: Camera;
@group(0) @binding(1) var terrain_materials: texture_2d_array<f32>;
@group(0) @binding(2) var terrain_sampler: sampler;
// World-space tiling, in world units per repeat. No mesh/UV ABI change.
const FOREST_REPEAT: f32 = 8.0;
const PEBBLES_REPEAT: f32 = 4.0;
const BANK_INNER: f32 = 14.0;
const BANK_OUTER: f32 = 23.0;
struct Out {
    @builtin(position) position: vec4<f32>,
    @location(0) world: vec3<f32>,
    @location(1) color: vec3<f32>,
    @location(2) kind: f32,
};
@vertex fn vs_main(@location(0) pos: vec3<f32>, @location(1) color: vec3<f32>, @location(2) kind: f32) -> Out {
    let rel = pos-camera.eye.xyz;
    let z = dot(rel,camera.forward.xyz);
    var o: Out;
    let n = 0.5; let f = 850.0;
    o.position=vec4<f32>(dot(rel,camera.right.xyz)/(camera.params.x*camera.params.y),dot(rel,camera.up.xyz)/camera.params.y, f/(f-n)*z-f*n/(f-n),z);
    o.world=pos; o.color=color; o.kind=kind;
    return o;
}
fn hash(p:vec2<f32>)->f32 {return fract(sin(dot(p,vec2<f32>(127.1,311.7)))*43758.5453);}
@fragment fn fs_main(i:Out)->@location(0) vec4<f32>{
    let p=i.world;
    var color=i.color;
    let geometric_normal=normalize(cross(dpdx(p),dpdy(p)));
    // Compute derivatives before the material branch; explicit gradients retain
    // mip selection even in non-uniform fragment control flow.
    let dx=dpdx(p.xz);
    let dy=dpdy(p.xz);
    if i.kind>2.5 {
        let forest=textureSampleGrad(terrain_materials,terrain_sampler,p.xz/FOREST_REPEAT,0,dx/FOREST_REPEAT,dy/FOREST_REPEAT).rgb;
        let pebbles=textureSampleGrad(terrain_materials,terrain_sampler,p.xz/PEBBLES_REPEAT,1,dx/PEBBLES_REPEAT,dy/PEBBLES_REPEAT).rgb;
        let bank_dist=abs(p.x-20.0*sin(p.z*0.012));
        let bank=(1.0-smoothstep(BANK_INNER,BANK_OUTER,bank_dist))*(1.0-smoothstep(260.0,285.0,abs(p.z)));
        let ground=mix(forest*vec3<f32>(0.90,1.0,0.85),pebbles,bank);
        color=mix(color,ground,0.80);
    }
    if i.kind<0.5 || i.kind>2.5 {
        // Flat geometric normal; soften the lighting bands, no ink outlines.
        var n=geometric_normal;
        if n.y<0.0 {n=-n;}
        let l=max(dot(n,normalize(vec3<f32>(-0.55,0.43,0.72))),0.0);
        let bands=0.38+0.22*smoothstep(0.2,0.4,l)+0.28*smoothstep(0.58,0.8,l);
        let grain=hash(floor(p.xz*2.0));
        color*=vec3<f32>(bands*1.16,bands,bands*0.84)+0.1;
        color*=0.91+0.16*grain;
        color+=vec3<f32>(0.04,0.065,0.09)*(1.0-l);
    }
    if i.kind>1.5 && i.kind<2.5 { // river; stylized ripples, no screen-space reflections
        let wave=0.5+0.5*sin(p.z*1.2+p.x*.7+camera.params.z*2.0);
        color+=vec3<f32>(0.08,0.12,0.12)*smoothstep(0.83,1.0,wave);
    }
    let dist=length(p-camera.eye.xyz);
    let fog=smoothstep(100.0,620.0,dist);
    color=mix(color,vec3<f32>(0.52,0.61,0.64),fog*0.92);
    color=clamp(color,vec3<f32>(0.0),vec3<f32>(1.0));
    if camera.params.w>0.5 {
        color=select(1.055*pow(color,vec3<f32>(1.0/2.4))-vec3<f32>(0.055),color*12.92,color<=vec3<f32>(0.0031308));
    }
    return vec4<f32>(color,1.0);
}

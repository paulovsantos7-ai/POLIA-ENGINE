# PRIMA CAUSA I — ROBIN / Sinais de Aurora

Release candidate experimental; first native gameplay vertical slice, independent of the educational laboratory. Original source supplied by operator is retained as baseline; this separate source distribution leaves `Jogar.sh` and legacy Go entry points intact. No Blender, browser, npm or new Cargo dependencies.

## Linux Mint

`bash Validar_Robin.sh` (unit tests, race detector, vet, shared-library ABI and full mission, benchmark, Cargo tests/build). `bash Jogar_Robin.sh --offline` compiles with locally cached Cargo crates and runs the native game; use `bash Jogar_Robin.sh` if dependencies are not yet cached. Original `make run` remains the legacy convergence demo. Dependencies: Go >= 1.22, GCC, Python 3, Rust/Cargo compatible with original Cargo.lock, Vulkan-capable GPU and graphical desktop session. The archive contains source, original GLB and the original baked maps, not a prevalidated Rust binary.

## Gameplay

A/D or left/right arrows = steer; W/S = forward/reverse assist; up/down arrows = climb/dive; Space = flap (press again after cooldown); left Shift = glide; R = reset; Esc = quit; N = clouds toggle; B = bird visibility toggle. The bird cruises automatically when neither longitudinal key is held. The first three golden seeds and two cyan air rings are straight ahead. Collect three seeds, then dive low over the gray grove (first zone near x=0,z=93). Thermal currents (stacked teal rings) supply lift and recharge stamina. Turn right toward the second group and restore the second grove. Top left: energy + seed icons; top right: two restoration icons; bottom: combo dots. Window title gives numbers. Restoration is triggered at low altitude with nose-down pitch and three seeds; the second zone concludes the current objective. Ring collision uses a forgiving sphere (not exact toroidal collision); combination expires after 12 s or ground contact. This is an arcade flight model, not computational fluid dynamics.

## Architecture

- `simcore/flight`: game rules and authoritative fixed 60 Hz simulation (3D coordinates, yaw, pitch, roll, speed, stamina, one-time rewards, two restoration zones). No GPU, HTTP or C dependencies.
- `simcore/robin_cgo.go`: separate Robin session, mutex, C ABI packet codec. Original `SimInit/SimStep` and 32-byte legacy record untouched.
- `host_renderer/src/robin.rs`: bridge/session clock, input and scene composition. `robin/camera.rs`: camera math. `robin/valley.rs`: 3D mesh, 3D objects and GPU buffers. `robin/hud.rs`: native overlay.
- `robin.wgsl`: directional shading with softened bands, procedural ground grain, depth and distance haze. `caelum.wgsl`: original atmospheric sky with dynamic FOV in Robin mode. `avis.wgsl`: original atlas, bank in image plane, warm color grade and normal-map rim approximation in Robin mode.

The world is real 3D (perspective and depth buffer). The bird remains a lateral billboard from a baked GLB with 32 frames, NOT a skinned 3D character: true 360-degree orientation, anatomically correct roll and wing deformation require a later glTF/skinning renderer. No fake 3D conversion and no new bake. Shadows are stylized directional shading, not shadow maps, SSAO or true GI. Trees and mountains are procedural meshes, not final art. Wind ribbons are short cosmetic geometry. Camera lag and FOV variation are implemented; no soundtrack, save files, full collision mesh, multiplayer, production asset pipeline or complete cinematic world yet. The shader does not promise 60 FPS; that requires native GPU tests.

## New ABI: Robin v1

`void RobinInit(void); int32_t RobinStep(uint32_t mask, void* out, int32_t capacity);`
Exactly 15 `Snapshot` records, each 32 B, alignment 4. Caller owns a writable buffer of at least 480 bytes with valid lifetime; a C pointer cannot prove true allocation extent. Null, capacity <15 and misalignment are rejected before state change. No retention of caller pointer. One fixed tick per valid call. Input bits 0..6 = left, right, climb, dive, flap, glide, reset. Reset returns initial snapshot. Packet schema is separate from the legacy ABI even though binary record layout is reused.

| Record | x,y,z | vx,vy | state | flags | hp |
|---|---|---|---|---|---|
| 0 | position XYZ | speed, pitch radians | tick | unspent seeds | stamina ×1000 |
| 1 | yaw, roll, 0 | reserved | combo | restored zones | reserved |
| 2..14 | object position | radius, reserved | kind (1 seed,2 ring,3 thermal,4 zone) | 1 active,2 done | reserved |

## Quality gates / scope

Run `Validar_Robin.sh`, then test in native graphical session: spawn, bank left/right, dive/pull-up, flap cooldown, glide, camera reset, both groves, thermal, resize/minimize, repeated R, and a 60 s gameplay benchmark. Check p95/p99 frame intervals and dropped ticks. Compare native legacy mode separately. Rust compiler/shader validation and GPU visual tests cannot be asserted from the preparation environment, which lacks Rust/Cargo. The legacy `make check` also includes Rust formatting and clippy; new Rust source requires `cargo fmt --all` and review of lints before promotion. Source and binary validation are different gates. Do not promote to GOLD MASTER until all pass.

## Asset attribution

The original `CHRONOS_ROBIN/robin.glb` and baked atlas/normal map are retained byte for byte from the submitted source. The supplied technical report identifies the GLB as Eurasian Robin (Free download), Nestaeric, Sketchfab, CC-BY-4.0 (declared metadata). Verify provenance/license before public distribution; attribution https://sketchfab.com/3d-models/eurasian-robin-free-download-1fe1c2ba2c854eaca7703cce3c296b57 ; https://creativecommons.org/licenses/by/4.0/ .

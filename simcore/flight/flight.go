// Package flight is the deterministic (within one build), fixed-step Robin game domain.
// It has no dependencies on rendering, input devices or C pointers.
package flight

import "math"

const (
	DT = 1.0 / 60.0
)
const (
	TurnLeft uint32 = 1 << iota
	TurnRight
	Climb
	Dive
	Flap
	Glide
	Reset
	Forward
	Reverse
	StrafeLeft
	StrafeRight
)
const (
	Seed    uint32 = 1
	Ring    uint32 = 2
	Thermal uint32 = 3
	Zone    uint32 = 4
	Active  uint32 = 1
	Done    uint32 = 2
)
const Count = 15 // two header records + thirteen world entities

type Vec3 struct{ X, Y, Z float64 }
type Object struct {
	Pos    Vec3
	Radius float64
	Kind   uint32
	Used   bool
}
type Game struct {
	Pos                               Vec3
	Yaw, Pitch, Roll, Speed, Stamina  float64
	Tick, Seeds, Combo, Restored      uint32
	Objects                           [Count - 2]Object
	previous                          uint32
	flapCooldown, comboTime, flapLift float64
	airborne                          bool
	longitudinal, lateral             float64
}

func New() Game {
	g := Game{Pos: Vec3{0, 23, -30}, Speed: 16, Stamina: 1, airborne: true}
	g.Objects = [Count - 2]Object{
		{Vec3{0, 23, 0}, 4, Seed, false}, {Vec3{0, 24, 18}, 6, Ring, false}, {Vec3{0, 23, 35}, 4, Seed, false},
		{Vec3{0, 23, 53}, 6, Ring, false}, {Vec3{0, 22, 70}, 4, Seed, false}, {Vec3{0, 20, 93}, 11, Zone, false},
		{Vec3{36, 20, 105}, 15, Thermal, false}, {Vec3{65, 29, 120}, 4, Seed, false}, {Vec3{83, 30, 135}, 7, Ring, false},
		{Vec3{105, 25, 144}, 4, Seed, false}, {Vec3{125, 21, 158}, 4, Seed, false}, {Vec3{145, 20, 170}, 14, Zone, false},
		{Vec3{-34, 18, 65}, 14, Thermal, false},
	}
	return g
}
func clamp(x, lo, hi float64) float64  { return math.Max(lo, math.Min(hi, x)) }
func approach(a, b, k float64) float64 { return a + (b-a)*(1-math.Exp(-k*DT)) }
func axis(mask, a, b uint32) float64 {
	var v float64
	if mask&a != 0 {
		v++
	}
	if mask&b != 0 {
		v--
	}
	return v
}

// Height is the shared analytic terrain contract. Keep host_renderer/src/robin/valley.rs in sync.
func Height(x, z float64) float64 {
	river := 20 * math.Sin(z*.012)
	return 4 + 2.8*math.Sin(x*.045)*math.Cos(z*.033) + 1.5*math.Sin(z*.075) + 0.00035*(x-river)*(x-river) - 3.5*math.Exp(-math.Pow((x-river)/12, 2))
}
func distanceSegment(a, b, p Vec3) float64 {
	dx, dy, dz := b.X-a.X, b.Y-a.Y, b.Z-a.Z
	l := dx*dx + dy*dy + dz*dz
	t := 0.
	if l > 0 {
		t = clamp(((p.X-a.X)*dx+(p.Y-a.Y)*dy+(p.Z-a.Z)*dz)/l, 0, 1)
	}
	x, y, z := a.X+t*dx-p.X, a.Y+t*dy-p.Y, a.Z+t*dz-p.Z
	return math.Sqrt(x*x + y*y + z*z)
}

// Step is a single authoritative tick. Repeated ticks intentionally advance time.
func (g *Game) Step(mask uint32) {
	if mask&Reset != 0 && g.previous&Reset == 0 {
		*g = New()
		g.previous = mask
		return
	}
	pressed := mask &^ g.previous
	g.previous = mask
	g.Tick++
	turn := axis(mask, TurnRight, TurnLeft)
	vertical := axis(mask, Climb, Dive)
	strafe := axis(mask, StrafeRight, StrafeLeft)
	g.Roll = approach(g.Roll, -clamp(turn+strafe, -1, 1)*.96, 5)
	g.Pitch = approach(g.Pitch, vertical*.58, 4)
	g.Yaw = math.Remainder(g.Yaw+turn*(.75+g.Speed*.021)*DT, 2*math.Pi)
	// Arcade energy exchange: gravity component accelerates a dive and slows ascent.
	accel := -12*math.Sin(g.Pitch) - (g.Speed-16)*.32
	if mask&Glide != 0 {
		accel = -12*math.Sin(g.Pitch) - (g.Speed-19)*.19
	}
	g.flapCooldown = math.Max(0, g.flapCooldown-DT)
	if pressed&Flap != 0 && g.flapCooldown == 0 && g.Stamina >= .09 {
		g.Speed += 4
		g.Stamina -= .09
		g.flapCooldown = .28
		g.flapLift = 5.0
	}
	g.Speed = clamp(g.Speed+accel*DT, 7, 38)
	g.Stamina = clamp(g.Stamina+.045*DT, 0, 1)
	old := g.Pos
	g.flapLift *= math.Exp(-4 * DT)
	rise := g.flapLift
	for i := range g.Objects {
		o := &g.Objects[i]
		if o.Kind == Thermal && math.Hypot(g.Pos.X-o.Pos.X, g.Pos.Z-o.Pos.Z) < o.Radius {
			rise += 12
			g.Stamina = clamp(g.Stamina+.42*DT, 0, 1)
		}
	}
	// Local-space translation, independent of yaw. No forced forward cruise.
	forward := axis(mask, Forward, Reverse)
	if forward < 0 {
		forward *= .65
	}
	if mask&Glide != 0 && mask&(Forward|Reverse) == 0 && strafe == 0 {
		forward = 1
	}
	strafe *= .8
	// Normalize diagonals to prevent an artificial speed bonus.
	n := math.Max(1, math.Hypot(forward, strafe))
	g.longitudinal = approach(g.longitudinal, forward/n, 8)
	g.lateral = approach(g.lateral, strafe/n, 8)
	s, c := math.Sincos(g.Yaw)
	h := g.Speed * g.longitudinal
	l := g.Speed * g.lateral
	g.Pos.X = clamp(g.Pos.X+(s*h+c*l)*DT, -180, 180)
	g.Pos.Z = clamp(g.Pos.Z+(c*h-s*l)*DT, -180, 240)
	// Vertical control is independent of horizontal velocity; thermals/flap still lift.
	g.Pos.Y = clamp(g.Pos.Y+(12*g.Pitch/.58+rise)*DT, 0, 110)
	ground := Height(g.Pos.X, g.Pos.Z) + 1.8
	g.airborne = g.Pos.Y > ground
	if !g.airborne {
		g.Pos.Y = ground
		g.Combo = 0
		g.comboTime = 0
	}
	g.comboTime = math.Max(0, g.comboTime-DT)
	if g.comboTime == 0 {
		g.Combo = 0
	}
	g.interact(old)
}
func (g *Game) interact(old Vec3) {
	for i := range g.Objects {
		o := &g.Objects[i]
		if o.Used {
			continue
		}
		switch o.Kind {
		case Seed:
			if distanceSegment(old, g.Pos, o.Pos) <= o.Radius {
				o.Used = true
				g.Seeds++
			}
		case Ring:
			if g.airborne && distanceSegment(old, g.Pos, o.Pos) <= o.Radius {
				o.Used = true
				g.Combo++
				g.comboTime = 12
				g.Speed = clamp(g.Speed+4, 7, 38)
			}
		case Zone:
			if g.Seeds >= 3 && g.Pitch < -.17 && math.Hypot(g.Pos.X-o.Pos.X, g.Pos.Z-o.Pos.Z) < o.Radius && g.Pos.Y < Height(g.Pos.X, g.Pos.Z)+15 {
				g.Seeds -= 3
				g.Restored++
				o.Used = true
				g.Stamina = 1
			}
		}
	}
}

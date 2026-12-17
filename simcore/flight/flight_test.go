package flight

import (
	"math"
	"testing"
)

func TestReplay(t *testing.T) {
	a, b := New(), New()
	for i := 0; i < 10000; i++ {
		mask := uint32(i/33) % 64
		a.Step(mask)
		b.Step(mask)
		if a != b {
			t.Fatal("replay divergence")
		}
		if math.IsNaN(a.Pos.Y) || a.Speed < 7 || a.Speed > 38 || a.Stamina < 0 || a.Stamina > 1 || a.Pos.Y < Height(a.Pos.X, a.Pos.Z)+1.8-1e-8 {
			t.Fatalf("invariant: %+v", a)
		}
	}
}
func TestBankAndDive(t *testing.T) {
	g := New()
	for i := 0; i < 60; i++ {
		g.Step(TurnRight | Dive)
	}
	if g.Roll > -.5 || g.Pitch > -.2 || g.Speed <= 16 {
		t.Fatal(g.Roll, g.Pitch, g.Speed)
	}
	for i := 0; i < 90; i++ {
		g.Step(0)
	}
	if math.Abs(g.Roll) > .01 {
		t.Fatal("bank did not settle")
	}
}
func TestFlapEdge(t *testing.T) {
	g := New()
	g.Step(Flap)
	s := g.Stamina
	for i := 0; i < 30; i++ {
		g.Step(Flap)
	}
	if g.Stamina < s {
		t.Fatal("held flap repeated")
	}
}
func TestSeedIdempotent(t *testing.T) {
	g := New()
	o := g.Objects[0]
	g.Pos = o.Pos
	g.interact(g.Pos)
	g.interact(g.Pos)
	if g.Seeds != 1 {
		t.Fatal(g.Seeds)
	}
}
func TestRingOnce(t *testing.T) {
	g := New()
	g.Pos = g.Objects[1].Pos
	g.interact(g.Pos)
	speed := g.Speed
	g.interact(g.Pos)
	if g.Combo != 1 || g.Speed != speed {
		t.Fatal("duplicate ring")
	}
}
func TestRestoreOnce(t *testing.T) {
	g := New()
	g.Seeds = 6
	g.Pitch = -.5
	g.Pos = g.Objects[5].Pos
	g.Pos.Y = Height(g.Pos.X, g.Pos.Z) + 5
	g.interact(g.Pos)
	g.interact(g.Pos)
	if g.Seeds != 3 || g.Restored != 1 {
		t.Fatal(g.Seeds, g.Restored)
	}
}
func TestThermal(t *testing.T) {
	g := New()
	g.Pos = g.Objects[6].Pos
	g.Stamina = .3
	y := g.Pos.Y
	g.Step(0)
	if g.Pos.Y <= y || g.Stamina <= .3 {
		t.Fatal("thermal")
	}
}
func TestReset(t *testing.T) {
	g := New()
	g.Step(TurnLeft)
	g.Step(Reset)
	if g.Tick != 0 || g.Seeds != 0 {
		t.Fatal("reset")
	}
	g.Step(Reset)
	if g.Tick != 1 {
		t.Fatal("held reset")
	}
}
func BenchmarkFlight(b *testing.B) {
	g := New()
	b.ReportAllocs()
	for i := 0; i < b.N; i++ {
		g.Step(0)
	}
}

func TestLongitudinalAssist(t *testing.T) {
	g := New()
	for i := 0; i < 60; i++ {
		g.Step(Reverse)
	}
	z := g.Pos.Z
	for i := 0; i < 60; i++ {
		g.Step(Reverse)
	}
	if g.Pos.Z >= z {
		t.Fatal("reverse did not move backward")
	}
	for i := 0; i < 60; i++ {
		g.Step(Forward)
	}
	z = g.Pos.Z
	for i := 0; i < 60; i++ {
		g.Step(Forward)
	}
	if g.Pos.Z <= z {
		t.Fatal("forward did not move forward")
	}
	for i := 0; i < 120; i++ {
		g.Step(Forward | Reverse)
	}
	if math.Abs(g.longitudinal) > 0.001 {
		t.Fatal("opposed inputs did not brake")
	}
}

func TestSixDirections(t *testing.T) {
	for _, tc := range []struct {
		mask uint32
		axis int
		sign float64
	}{
		{Forward, 2, 1}, {Reverse, 2, -1}, {StrafeLeft, 0, -1}, {StrafeRight, 0, 1}, {Climb, 1, 1}, {Dive, 1, -1},
	} {
		g := New()
		start := g.Pos
		for i := 0; i < 60; i++ {
			g.Step(tc.mask)
		}
		d := []float64{g.Pos.X - start.X, g.Pos.Y - start.Y, g.Pos.Z - start.Z}
		if d[tc.axis]*tc.sign < 5 {
			t.Fatalf("mask %d: displacement %v", tc.mask, d)
		}
		for j, v := range d {
			if j != tc.axis && math.Abs(v) > 1e-8 {
				t.Fatalf("cross-axis drift mask %d: %v", tc.mask, d)
			}
		}
	}
}
func TestHoverAndLocalStrafe(t *testing.T) {
	g := New()
	start := g.Pos
	for i := 0; i < 120; i++ {
		g.Step(0)
	}
	if g.Pos != start {
		t.Fatal("idle drift", g.Pos)
	}
	g.Yaw = math.Pi / 2
	for i := 0; i < 60; i++ {
		g.Step(StrafeRight)
	}
	if g.Pos.Z >= start.Z-5 || math.Abs(g.Pos.X-start.X) > 1e-8 {
		t.Fatal("wrong local right", g.Pos)
	}
}
func TestDiagonalAndOpposing(t *testing.T) {
	g := New()
	for i := 0; i < 120; i++ {
		g.Step(Forward | StrafeRight | Climb)
	}
	if math.Hypot(g.longitudinal, g.lateral) > 1.000001 || g.Pos.X <= 0 || g.Pos.Z <= -30 || g.Pos.Y <= 23 {
		t.Fatal("diagonal", g)
	}
	for i := 0; i < 120; i++ {
		g.Step(Forward | Reverse | StrafeLeft | StrafeRight | Climb | Dive)
	}
	if math.Hypot(g.longitudinal, g.lateral) > 0.001 || math.Abs(g.Pitch) > 0.001 {
		t.Fatal("braking", g)
	}
}

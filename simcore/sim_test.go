package main

import (
	"testing"
	"unsafe"
)

func TestSnapshotABILayout(t *testing.T) {
	var s Snapshot
	if got := unsafe.Sizeof(s); got != 32 {
		t.Fatalf("sizeof(Snapshot) = %d, esperado 32", got)
	}
	checks := [][2]uintptr{
		{unsafe.Offsetof(s.X), 0},
		{unsafe.Offsetof(s.Y), 4},
		{unsafe.Offsetof(s.Z), 8},
		{unsafe.Offsetof(s.VX), 12},
		{unsafe.Offsetof(s.VY), 16},
		{unsafe.Offsetof(s.State), 20},
		{unsafe.Offsetof(s.Flags), 24},
		{unsafe.Offsetof(s.HP), 28},
	}
	for i, c := range checks {
		if c[0] != c[1] {
			t.Fatalf("campo[%d] offset = %d, esperado %d", i, c[0], c[1])
		}
	}
}

func TestZeroAllocHotPath(t *testing.T) {
	InitCore()
	var buf [MaxEntities]Snapshot
	const dt float32 = 1.0 / 60.0

	allocs := testing.AllocsPerRun(1000, func() {
		StepInternal(InputRight|InputParry, dt, buf[:])
	})
	if allocs != 0 {
		t.Fatalf("hot path alocou %.2f allocs/run; contrato exige 0", allocs)
	}
}

func TestParryTriggersStunAndHitstop(t *testing.T) {
	InitCore()
	var buf [MaxEntities]Snapshot
	const dt float32 = 1.0 / 60.0

	world.X[PlayerIdx] = world.X[14] - 40
	world.State[14] = StateEnemyStrike
	world.Timer[14] = 0.20

	StepInternal(InputParry, dt, buf[:])

	if world.State[14] != StateStunned {
		t.Fatalf("estado inimigo = %d, esperado StateStunned (%d)", world.State[14], StateStunned)
	}
	if world.HitstopRem <= 0 {
		t.Fatalf("HitstopRem = %f, esperado > 0", world.HitstopRem)
	}
}

func TestAscendVerticalTraversal(t *testing.T) {
	InitCore()
	var buf [MaxEntities]Snapshot
	const dt float32 = 1.0 / 60.0

	world.X[PlayerIdx] = 350
	world.Y[PlayerIdx] = 532
	world.OnGround = true

	StepInternal(InputAscend, dt, buf[:])
	if world.State[PlayerIdx] != StateAscend {
		t.Fatalf("estado jogador = %d, esperado StateAscend (%d)", world.State[PlayerIdx], StateAscend)
	}
	for i := 0; i < 25; i++ {
		StepInternal(0, dt, buf[:])
	}
	expectedY := float32(410 - 48)
	if world.Y[PlayerIdx] != expectedY {
		t.Fatalf("Y pós-Ascend = %f, esperado %f", world.Y[PlayerIdx], expectedY)
	}
}

func TestMovementStatesAndAnimationFrames(t *testing.T) {
	InitCore()
	var buf [MaxEntities]Snapshot
	const dt float32 = 1.0 / 60.0

	// Aterriza no chão
	StepInternal(0, dt, buf[:])
	if buf[PlayerIdx].State != StateIdle {
		t.Fatalf("esperado StateIdle no chão parado, obtido %d", buf[PlayerIdx].State)
	}

	// Corrida aciona StateRun e cicla os 4 frames
	seenRun := uint32(0)
	for i := 0; i < 25; i++ {
		StepInternal(InputRight, dt, buf[:])
		if buf[PlayerIdx].State != StateRun {
			t.Fatalf("esperado StateRun correndo no chão, obtido %d", buf[PlayerIdx].State)
		}
		f := (buf[PlayerIdx].Flags >> AnimFrameShift) & 0x3
		seenRun |= 1 << f
	}
	if seenRun != 0x0F {
		t.Fatalf("ciclo de corrida incompleto: 0x%X", seenRun)
	}

	// Pulo aciona StateJump e depois StateFall
	StepInternal(InputJump, dt, buf[:])
	if buf[PlayerIdx].State != StateJump {
		t.Fatalf("esperado StateJump ao pular, obtido %d", buf[PlayerIdx].State)
	}
	sawFall := false
	for i := 0; i < 35; i++ {
		StepInternal(0, dt, buf[:])
		if buf[PlayerIdx].State == StateFall {
			sawFall = true
			break
		}
	}
	if !sawFall {
		t.Fatalf("esperado transição para StateFall durante a descida do pulo")
	}
}

func BenchmarkSimStep60Hz(b *testing.B) {
	InitCore()
	var buf [MaxEntities]Snapshot
	const dt float32 = 1.0 / 60.0

	b.ReportAllocs()
	b.ResetTimer()
	for i := 0; i < b.N; i++ {
		StepInternal(InputRight, dt, buf[:])
	}
}

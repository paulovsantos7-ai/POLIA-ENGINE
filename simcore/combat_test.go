package main

import "testing"

func tickCombat(mask uint32) Snapshot {
	var b [MaxEntities]Snapshot
	StepInternal(mask, 1./60, b[:])
	return b[16]
}
func TestComboAirAndCoyote(t *testing.T) {
	InitCore()
	tickCombat(0)
	seen := uint32(0)
	for i := 0; i < 60; i++ {
		s := tickCombat(InputAttack)
		seen |= 1 << ((s.Flags >> 10) & 7)
	}
	if seen&14 != 14 {
		t.Fatal(seen)
	}
	InitCore()
	tickCombat(0)
	world.OnGround = false
	world.Y[16] -= 4
	s := tickCombat(InputJump | InputAttack)
	if s.VY >= 0 || s.Flags>>10&7 != aerial {
		t.Fatal(s)
	}
}
func TestEvadeCancel(t *testing.T) {
	InitCore()
	tickCombat(0)
	tickCombat(InputRight | InputAttack)
	for i := 0; i < 8; i++ {
		tickCombat(0)
	}
	world.X[14] = world.X[16] + 38
	world.State[14] = StateEnemyStrike
	world.Timer[14] = .2
	s := tickCombat(InputRight)
	if s.HP != 100 || s.Flags>>10&7 != dash || s.Flags&(1<<13) == 0 {
		t.Fatal(s)
	}
}
func TestGuardBufferAndCounter(t *testing.T) {
	InitCore()
	tickCombat(0)
	tickCombat(InputAttack)
	for i := 0; i < 8; i++ {
		tickCombat(0)
	}
	world.HitstopRem = .01
	tickCombat(InputParry)
	world.X[14] = world.X[16] + 38
	world.State[14] = StateEnemyStrike
	world.Timer[14] = .2
	s := tickCombat(0)
	if s.Flags>>10&7 != counter || world.fight.pressure[14] != 100 {
		t.Fatal(s)
	}
	for i := 0; i < 15; i++ {
		tickCombat(0)
	}
	if world.HP[14] >= 70 || world.VX[14] <= 0 {
		t.Fatal("counter")
	}
}
func TestPressureAndLaunch(t *testing.T) {
	InitCore()
	tickCombat(0)
	world.X[14] = world.X[16] + 40
	world.HP[14] = 600
	for i := 0; i < 100; i++ {
		tickCombat(InputAttack | InputRight)
		if world.State[14] == StateStunned && world.VX[14] > 400 {
			return
		}
	}
	t.Fatal("stagger")
}

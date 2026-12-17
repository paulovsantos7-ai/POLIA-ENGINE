package main

import "testing"

func TestCompleteJourney(t *testing.T) {
	InitCore()
	var buf [MaxEntities]Snapshot
	for i := 0; i < 4000 && !world.Won; i++ {
		cmd := InputRight | InputAttack
		if world.HP[16] < 62 && i%2 == 0 {
			cmd |= 256
		}
		StepInternal(cmd, 1./60, buf[:])
	}
	if !world.Won || world.XP != 320 || life() != 160 {
		t.Fatalf("incomplete %d XP, %d HP, x %.1f", world.XP, world.HP[16], world.X[16])
	}
	StepInternal(1024, 1./60, buf[:])
	if world.Won || world.XP != 0 {
		t.Fatal("restart")
	}
}
func TestPauseAndGifts(t *testing.T) {
	InitCore()
	var buf [MaxEntities]Snapshot
	tick := func(cmd uint32) { StepInternal(cmd, 1./60, buf[:]) }
	world.X[16] = 280
	tick(0)
	tick(64)
	tick(0)
	if world.Talk != 1 || world.Potions != 4 {
		t.Fatal("caelum")
	}
	tick(64)
	tick(0)
	tick(64)
	if world.Potions != 4 {
		t.Fatal("duplicate gift")
	}
	tick(0)
	tick(64)
	tick(128)
	world.HP[16] = 50
	tick(256)
	if world.HP[16] != 95 || world.Potions != 3 {
		t.Fatal("heal")
	}
	x := world.X[16]
	tick(InputRight)
	if x != world.X[16] {
		t.Fatal("menu pause")
	}
	tick(128)
	tick(512)
	tick(InputRight)
	if x != world.X[16] || buf[25].State != 6 {
		t.Fatal("cutscene")
	}
}
func TestEnemyKillsAndRestart(t *testing.T) {
	InitCore()
	var buf [MaxEntities]Snapshot
	world.X[16] = 700
	for i := 0; i < 1500; i++ {
		StepInternal(0, 1./60, buf[:])
	}
	if buf[25].State != 4 {
		t.Fatal("death")
	}
	StepInternal(1024, 1./60, buf[:])
	if world.HP[16] != 100 {
		t.Fatal("respawn")
	}
}
func TestElixirOnce(t *testing.T) {
	InitCore()
	var buf [MaxEntities]Snapshot
	world.X[16] = world.X[12] + world.VX[12]*.5 - 14
	world.Y[16] = world.Y[12] - 48
	for i := 0; i < 90; i++ {
		StepInternal(0, 1./60, buf[:])
	}
	if world.Potions != 4 || world.HP[12] != 0 {
		t.Fatal("elixir")
	}
}

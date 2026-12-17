package main

/*
#include <stdint.h>
*/
import "C"
import (
	"poliglota-25d/simcore/flight"
	"sync"
	"unsafe"
)

// Separate game instance; legacy SimInit/SimStep and Snapshot layout are unchanged.
var robinMu sync.Mutex
var robin = flight.New()

//export RobinInit
func RobinInit() { robinMu.Lock(); defer robinMu.Unlock(); robin = flight.New() }

//export RobinStep
func RobinStep(input C.uint32_t, buffer unsafe.Pointer, capacity C.int32_t) C.int32_t {
	if buffer == nil || capacity < flight.Count || uintptr(buffer)%unsafe.Alignof(Snapshot{}) != 0 {
		return 0
	}
	robinMu.Lock()
	defer robinMu.Unlock()
	robin.Step(uint32(input))
	fillRobin(unsafe.Slice((*Snapshot)(buffer), flight.Count), &robin)
	return flight.Count
}
func fillRobin(out []Snapshot, g *flight.Game) {
	out[0] = Snapshot{X: float32(g.Pos.X), Y: float32(g.Pos.Y), Z: float32(g.Pos.Z), VX: float32(g.Speed), VY: float32(g.Pitch), State: g.Tick, Flags: g.Seeds, HP: int32(g.Stamina * 1000)}
	out[1] = Snapshot{X: float32(g.Yaw), Y: float32(g.Roll), State: g.Combo, Flags: g.Restored}
	for i, o := range g.Objects {
		flags := uint32(flight.Active)
		if o.Used {
			flags = flight.Done
		}
		out[i+2] = Snapshot{X: float32(o.Pos.X), Y: float32(o.Pos.Y), Z: float32(o.Pos.Z), VX: float32(o.Radius), State: o.Kind, Flags: flags}
	}
}

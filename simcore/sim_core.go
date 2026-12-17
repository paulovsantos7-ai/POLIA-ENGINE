package main

import (
	"math"
	"runtime/debug"
)

const (
	MaxEntities = 256
	Gravity     = 1850.0 // px/s²
	ParryWindow = 0.183  // 11 frames @ 60 Hz
	HitstopDur  = 0.050  // 3 frames @ 60 Hz
	AttackDur   = 0.300  // 18 frames @ 60 Hz

	// Bitmask de entrada
	InputLeft   uint32 = 1 << 0
	InputRight  uint32 = 1 << 1
	InputJump   uint32 = 1 << 2
	InputParry  uint32 = 1 << 3
	InputAscend uint32 = 1 << 4
	InputAttack uint32 = 1 << 5

	// Estados (<10 dinâmicos, >=10 geometria estática 2.5D)
	StateIdle           uint32 = 0
	StateAttack         uint32 = 1
	StateParry          uint32 = 2
	StateAscend         uint32 = 3
	StateStunned        uint32 = 4
	StateEnemyTelegraph uint32 = 5
	StateEnemyStrike    uint32 = 6
	StateRun            uint32 = 7
	StateJump           uint32 = 8
	StateFall           uint32 = 9
	StatePlatform       uint32 = 10
	StatePillar         uint32 = 11
	StateTower          uint32 = 12

	// Flags (bits 8..9 armazenam o índice de animação 0..3)
	FlagFacingRight uint32 = 1 << 0
	FlagHitFlash    uint32 = 1 << 1
	FlagActive      uint32 = 1 << 2
	FlagIsEnemy     uint32 = 1 << 3
	AnimFrameShift  uint32 = 8
	AnimFrameMask   uint32 = 0x3 << AnimFrameShift

	// Particionamento estático back-to-front (1 draw call instanciado sem sort)
	PlatStart  int32 = 10
	PlatEnd    int32 = 14
	EnemyStart int32 = 14
	EnemyEnd   int32 = 23
	PlayerIdx  int32 = 16
	TotalEnts  int32 = 39
)

// Snapshot possui layout binário idêntico a C.EntitySnapshot e Rust EntitySnapshot (32 bytes).
type Snapshot struct {
	X     float32 // offset 0
	Y     float32 // offset 4
	Z     float32 // offset 8
	VX    float32 // offset 12 (para state >= 10: Width)
	VY    float32 // offset 16 (para state >= 10: Height)
	State uint32  // offset 20
	Flags uint32  // offset 24
	HP    int32   // offset 28
}

type WorldState struct {
	fight                          combat
	Count                          int32
	HitstopRem                     float32
	AnimClock                      float32
	PrevInput                      uint32
	AscendTarget                   float32
	OnGround                       bool
	XP, Potions, Talk, Near, Combo int32
	Chain, Hurt, Buffer            float32
	Cine                           float32
	Menu, Won                      bool
	Gifts                          uint32
	LastHit                        [MaxEntities]int32
	Swing                          int32

	X, Y, Z  [MaxEntities]float32
	VX, VY   [MaxEntities]float32
	State    [MaxEntities]uint32
	Flags    [MaxEntities]uint32
	HP       [MaxEntities]int32
	Timer    [MaxEntities]float32
	Cooldown [MaxEntities]float32
}

var world WorldState

func InitCore() {
	debug.SetGCPercent(-1)
	debug.SetMemoryLimit(256 << 20) // 256 MiB

	world = WorldState{Count: TotalEnts, OnGround: true}

	world.Potions = 3
	for i := int32(0); i < 10; i++ {
		world.X[i], world.Y[i], world.Z[i] = float32(i)*445+50, 175+float32(i%3)*54, 145
		world.VX[i], world.VY[i] = 240, 300
		world.State[i], world.Flags[i] = 12, FlagActive
	}
	plats := [][4]float32{{0, 580, 6400, 170}, {240, 410, 305, 35}, {565, 290, 240, 30}, {1050, 440, 280, 34},
		{1390, 335, 245, 36}, {1680, 225, 310, 35}, {1990, 430, 220, 36}, {2440, 425, 360, 42}, {2820, 300, 260, 35}, {3220, 425, 335, 37}, {3660, 330, 255, 35}, {4020, 430, 300, 35}, {4480, 420, 320, 38}, {4840, 300, 250, 35}, {5160, 200, 220, 36}, {5430, 430, 235, 38}, {5860, 355, 330, 35}}
	for j, r := range plats {
		i := int32(j) + PlatStart
		if i >= PlatEnd {
			i += 12
		}
		world.X[i], world.Y[i], world.VX[i], world.VY[i] = r[0], r[1], r[2], r[3]
		world.State[i], world.Flags[i] = StatePlatform, FlagActive
		if i == 12 || i == 27 || i == 30 || i == 32 || i == 36 || i == 38 {
			world.HP[i] = 1
		}
	}
	for j, px := range []float32{740, 1280, 2040, 2660, 3450, 4090, 5090, 5930} {
		i := int32(j) + 14
		if i >= 16 {
			i++
		}
		world.X[i], world.Y[i] = px, 526
		world.HP[i], world.Flags[i] = maxHP(i), FlagActive|FlagIsEnemy
	}
	for i := int32(23); i <= 24; i++ {
		world.Y[i] = 532
		world.Flags[i] = FlagActive | 16
		world.X[i] = home(i)
	}
	// 16: Jogador (Z = 0)
	world.X[PlayerIdx], world.Y[PlayerIdx], world.Z[PlayerIdx] = 140, 532, 0
	world.HP[PlayerIdx] = 100
	world.Flags[PlayerIdx] = FlagActive | FlagFacingRight
}

func StepInternal(inputMask uint32, dt float32, out []Snapshot) int32 {
	justPressed := inputMask &^ world.PrevInput
	world.PrevInput = inputMask

	if justPressed&1024 != 0 && (world.HP[PlayerIdx] <= 0 || world.Won) {
		InitCore()
		world.PrevInput = inputMask
	}
	if justPressed&512 != 0 && !world.Menu && world.Talk == 0 && world.HP[16] > 0 && !world.Won {
		if world.Cine == 0 {
			world.Cine = .001
		} else {
			world.Cine = 0
		}
	}
	if world.Cine > 0 {
		world.Cine += dt
		if world.Cine >= 18 {
			world.Cine = 0
		}
		justPressed = 0
	}
	if justPressed&128 != 0 && world.Talk == 0 {
		world.Menu = !world.Menu
	}
	if justPressed&64 != 0 && !world.Menu {
		if world.Talk != 0 {
			world.Talk = 0
		} else if world.Near != 0 {
			world.Talk = world.Near
			bit := uint32(1) << world.Near
			if world.Gifts&bit == 0 {
				world.Gifts |= bit
				world.Potions++
			}
		}
	}
	if justPressed&256 != 0 && world.Potions > 0 && world.HP[16] > 0 && world.HP[16] < life() {
		world.HP[16] = min(life(), world.HP[16]+45)
		world.Potions--
	}
	if world.Cine > 0 || world.Menu || world.Talk != 0 || world.HP[16] <= 0 || world.Won {
	} else if world.HitstopRem > 0 {
		world.fight.queued |= justPressed
		world.HitstopRem -= dt
		if world.HitstopRem < 0 {
			world.HitstopRem = 0
		}
	} else {
		world.AnimClock += dt
		stepPlayer(inputMask, justPressed|world.fight.queued, dt)
		world.fight.queued = 0
		stepEnemies(dt)
		story(dt)
	}

	n := world.Count
	if int(n) > len(out) {
		n = int32(len(out))
	}
	for i := int32(0); i < n; i++ {
		frame := computeAnimFrame(i)
		packedFlags := (world.Flags[i] &^ AnimFrameMask) | ((frame & 0x3) << AnimFrameShift)
		out[i] = Snapshot{
			X:     world.X[i],
			Y:     world.Y[i],
			Z:     world.Z[i],
			VX:    world.VX[i],
			VY:    world.VY[i],
			State: world.State[i],
			Flags: packedFlags | world.fight.bits(i),
			HP:    world.HP[i],
		}
	}
	if n > 25 {
		mode := uint32(0)
		if world.Menu {
			mode = 1
		}
		if world.Talk != 0 {
			mode = uint32(world.Talk) + 1
		}
		if world.HP[16] <= 0 {
			mode = 4
		}
		if world.Won {
			mode = 5
		}
		out[25] = Snapshot{float32(world.XP), float32(world.Potions), float32(world.Near), world.AnimClock, float32(world.Combo), mode, 0, life()}
		if world.Cine > 0 {
			out[25].State = 6
			out[25].VX = world.Cine
		}
	}
	return n
}

func computeAnimFrame(i int32) uint32 {
	st := world.State[i]
	if st >= 10 {
		return 0
	}
	if (world.Flags[i] & FlagIsEnemy) != 0 {
		switch st {
		case StateEnemyTelegraph:
			return 1
		case StateEnemyStrike:
			return 2
		case StateStunned:
			return 3
		default:
			return 0
		}
	}
	switch st {
	case StateAttack:
		p := 1.0 - (world.Timer[i] / moves[world.fight.move].duration)
		f := int32(p * 4.0)
		if f < 0 {
			f = 0
		} else if f > 3 {
			f = 3
		}
		return uint32(f)
	case StateParry:
		p := 1.0 - (world.Timer[i] / ParryWindow)
		f := int32(p * 4.0)
		if f < 0 {
			f = 0
		} else if f > 3 {
			f = 3
		}
		return uint32(f)
	case StateAscend:
		return uint32(world.AnimClock*16.0) & 3
	case StateRun:
		return uint32(world.AnimClock*12.0) & 3
	case StateJump:
		if world.VY[i] < -340 {
			return 0
		}
		return 1
	case StateFall:
		if world.VY[i] < 260 {
			return 2
		}
		return 3
	default:
		return uint32(world.AnimClock*4.0) & 3
	}
}

func stepPlayer(mask, justPressed uint32, dt float32) {
	const pw, ph float32 = 28, 48
	p := PlayerIdx

	world.Hurt -= dt
	world.Chain -= dt
	world.Buffer -= dt
	if world.Chain <= 0 {
		world.Combo = 0
	}
	if justPressed&InputAttack != 0 {
		world.Buffer = .15
	}
	if world.Cooldown[p] > 0 {
		world.Cooldown[p] -= dt
	}
	if world.Timer[p] > 0 {
		world.Timer[p] -= dt
		if world.Timer[p] <= 0 {
			if world.State[p] == StateAscend {
				world.Y[p] = world.AscendTarget
				world.VY[p] = 0
			}
			world.State[p] = StateIdle
		}
	}

	if world.State[p] == StateAscend {
		world.Y[p] += (world.AscendTarget - world.Y[p]) * 0.28
		return
	}

	if world.Timer[p] <= 0 && world.OnGround && (justPressed&InputAscend != 0) {
		if targetY, ok := findAscendTarget(world.X[p], world.Y[p], pw, ph); ok {
			world.fight.move = 0
			world.AscendTarget = targetY
			world.State[p] = StateAscend
			world.Timer[p] = 0.30
			world.VX[p], world.VY[p] = 0, 0
			return
		}
	}

	isAction := world.fight.input(mask, justPressed, dt)
	world.VY[p] += Gravity * dt
	if world.VY[p] > 900 {
		world.VY[p] = 900
	}

	oldX := world.X[p]
	world.X[p] += world.VX[p] * dt
	for i := EnemyStart; i < EnemyEnd; i++ {
		if world.fight.move == dash || i == p || world.HP[i] <= 0 || abs(world.Y[p]-world.Y[i]) > 46 {
			continue
		}
		if oldX <= world.X[i]-32 && world.X[p] > world.X[i]-32 {
			world.X[p] = world.X[i] - 32
		}
		if oldX >= world.X[i]+32 && world.X[p] < world.X[i]+32 {
			world.X[p] = world.X[i] + 32
		}
	}
	if world.X[p] < 0 {
		world.X[p] = 0
	} else if world.X[p] > 6372 {
		world.X[p] = 6372
	}

	world.Y[p] += world.VY[p] * dt
	world.OnGround = false
	for i := PlatStart; i < TotalEnts; i++ {
		if world.State[i] != StatePlatform {
			continue
		}
		px, py, platW, platH := world.X[i], world.Y[i], world.VX[i], world.VY[i]
		if aabb(world.X[p], world.Y[p], pw, ph, px, py, platW, platH) {
			if world.VY[p] > 0 && world.Y[p]+ph-world.VY[p]*dt <= py+.1 {
				world.Y[p] = py - ph
				world.VY[p] = 0
				world.OnGround = true

			}
		}
	}

	if !isAction {
		if !world.OnGround {
			if world.VY[p] < 0 {
				world.State[p] = StateJump
			} else {
				world.State[p] = StateFall
			}
		} else if world.VX[p] != 0 {
			world.State[p] = StateRun
		} else {
			world.State[p] = StateIdle
		}
	}
}

func stepEnemies(dt float32) {

	p := PlayerIdx

	for i := EnemyStart; i < EnemyEnd; i++ {
		if i == PlayerIdx {
			continue
		}
		if world.HP[i] <= 0 {
			world.Flags[i] &^= FlagActive
			continue
		}
		if world.Cooldown[i] > 0 {
			world.Cooldown[i] -= dt
			if world.Cooldown[i] > .24 {
				world.Flags[i] |= FlagHitFlash
			} else {
				world.Flags[i] &^= FlagHitFlash
			}
		} else {
			world.Flags[i] &^= FlagHitFlash
		}

		world.X[i] = max(0, min(6366, world.X[i]+world.VX[i]*dt))
		world.VX[i] *= max(0, 1-8*dt)
		world.VY[i] += Gravity * dt
		world.Y[i] += world.VY[i] * dt
		if world.Y[i] >= 526 {
			world.Y[i] = 526
			world.VY[i] = 0
		}
		c := &world.fight
		if world.State[i] != StateStunned && world.Cooldown[i] <= 0 {
			c.pressure[i] = max(0, c.pressure[i]-dt*8)
		}
		dx := world.X[p] - world.X[i]
		dy := abs(world.Y[p] - world.Y[i])
		if c.hit(i, dx, dy) {
			if world.HP[i] <= 0 {
				world.HP[i] = 0
				world.Flags[i] &^= FlagActive
				world.XP += 40
				if world.XP%80 == 0 {
					world.Potions++
					world.HP[p] = min(life(), world.HP[p]+25)
				}
				world.HitstopRem = .10
				continue
			}
		}
		switch world.State[i] {
		case StateStunned:
			world.Timer[i] -= dt
			if world.Timer[i] <= 0 {
				world.State[i] = StateIdle
				c.pressure[i] = 0
			}
		case StateIdle:
			if dx > 0 {
				world.Flags[i] |= 1
			} else {
				world.Flags[i] &^= 1
			}
			if abs(dx) < 345 && abs(dx) > 50 && dy < 65 {
				world.X[i] += float32(math.Copysign(float64(72+i*2), float64(dx))) * dt
			}
			if abs(dx) < 60 && dy < 48 {
				world.State[i] = StateEnemyTelegraph
				world.Timer[i] = .52 - float32(i-14)*.022
			}
		case StateEnemyTelegraph:
			world.Timer[i] -= dt
			if world.Timer[i] <= 0 {
				world.State[i] = StateEnemyStrike
				world.Timer[i] = 0.20
				if i == 22 {
					world.Timer[i] = .33
				}
			}
		case StateEnemyStrike:
			world.Timer[i] -= dt
			if (abs(dx) < 70 || (i == 22 && abs(dx) < 108)) && dy < 48 {
				if world.State[p] == StateParry {
					world.State[i] = StateStunned
					world.Timer[i] = 1.80
					c.pressure[i] = 100
					c.inv = .23
					if dx < 0 {
						world.Flags[p] |= 1
					} else {
						world.Flags[p] &^= 1
					}
					c.begin(counter)
					world.HitstopRem = .133
					continue
				}
				if world.Hurt <= 0 && c.inv <= 0 {
					c.recoil = -240
					if dx > 0 {
						c.recoil = 240
					}
					world.HP[p] = max(0, world.HP[p]-12-(i-14)*2)
					world.Hurt = .85
					world.HitstopRem = HitstopDur
				}
			}
			if world.Timer[i] <= 0 {
				world.State[i] = StateIdle
			}
		}

	}
}

func findAscendTarget(px, py, pw, ph float32) (float32, bool) {
	cx := px + pw*0.5
	const maxReach float32 = 240
	var bestY float32 = -1
	found := false

	for i := PlatStart; i < TotalEnts; i++ {
		if world.State[i] != StatePlatform {
			continue
		}
		platX, platY, platW, platH := world.X[i], world.Y[i], world.VX[i], world.VY[i]
		if cx >= platX+8 && cx <= platX+platW-8 {
			dist := py - (platY + platH)
			if dist >= 0 && dist <= maxReach {
				targetY := platY - ph
				if !found || targetY > bestY {
					bestY = targetY
					found = true
				}
			}
		}
	}
	return bestY, found
}

func aabb(ax, ay, aw, ah, bx, by, bw, bh float32) bool {
	return ax < bx+bw && ax+aw > bx && ay < by+bh && ay+ah > by
}

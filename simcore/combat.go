package main

const (
	slash uint32 = iota + 1
	rising
	finisher
	aerial
	counter
	dash
)

type strike struct {
	duration, start, end, reach, height, push, lift, stop, pressure float32
	damage                                                          int32
}

var moves = [...]strike{
	slash:    {.22, .04, .12, 74, 48, 60, 0, .033, 28, 22},
	rising:   {.30, .075, .18, 79, 82, 90, 260, .05, 34, 26},
	finisher: {.46, .15, .29, 103, 88, 510, 185, .10, 45, 44},
	aerial:   {.32, .05, .21, 81, 102, 220, 0, .06, 38, 31},
	counter:  {.31, .025, .17, 125, 88, 320, 160, .075, 100, 50},
}

type combat struct {
	move, tap, queued                                             uint32
	tapTime, dashCD, evade, guard, jump, coyote, inv, dir, recoil float32
	airUsed                                                       bool
	pressure                                                      [MaxEntities]float32
}

func (c *combat) begin(id uint32) {
	world.Swing++
	c.move = id
	world.Buffer = 0
	world.State[16] = StateAttack
	world.Timer[16] = moves[id].duration
}
func (c *combat) input(mask, press uint32, dt float32) bool {
	const p = PlayerIdx
	c.tapTime -= dt
	c.dashCD -= dt
	c.evade -= dt
	c.guard -= dt
	c.jump -= dt
	c.inv -= dt
	c.coyote -= dt
	if world.OnGround {
		c.coyote = .1
		c.airUsed = false
	}
	if press&InputJump != 0 {
		c.jump = .13
	}
	if press&InputParry != 0 {
		c.guard = .15
	}
	if key := press & (InputLeft | InputRight); key == InputLeft || key == InputRight {
		if key == c.tap && c.tapTime > 0 {
			c.evade = .16
			c.dir = 1
			if key == InputLeft {
				c.dir = -1
			}
			c.tapTime = 0
		} else {
			c.tap = key
			c.tapTime = .22
		}
	}
	if world.Timer[p] <= 0 {
		c.move = 0
	}
	attacking := world.State[p] == StateAttack
	free := !attacking && world.State[p] != StateParry && c.move != dash
	cancel := free || attacking && world.Timer[p] <= moves[c.move].duration-moves[c.move].end
	world.VX[p] = 0
	if free && c.jump > 0 && c.coyote > 0 {
		world.VY[p] = -690
		world.OnGround = false
		c.jump = 0
		c.coyote = 0
	}
	if cancel && c.evade > 0 && c.dashCD <= 0 {
		c.evade = 0
		c.move = dash
		c.inv = .15
		c.dashCD = .46
		world.State[p] = StateRun
		world.Timer[p] = .19
		if c.dir > 0 {
			world.Flags[p] |= 1
		} else {
			world.Flags[p] &^= 1
		}
	} else if cancel && c.guard > 0 && world.Cooldown[p] <= 0 {
		c.guard = 0
		c.move = 0
		world.State[p] = StateParry
		world.Timer[p] = ParryWindow
		world.Cooldown[p] = .45
	} else if free {
		if mask&InputLeft != 0 {
			world.VX[p] = -260
			world.Flags[p] &^= 1
		}
		if mask&InputRight != 0 {
			world.VX[p] = 260
			world.Flags[p] |= 1
		}
		if world.Buffer > 0 || mask&InputAttack != 0 {
			if world.OnGround {
				world.Combo = world.Combo%3 + 1
				world.Chain = .75
				c.begin(uint32(world.Combo))
			} else if !c.airUsed {
				c.airUsed = true
				c.begin(aerial)
			}
		}
	}
	if c.move == dash {
		world.VX[p] = c.dir * 710
	} else if world.State[p] == StateAttack {
		world.VX[p] = 0
		if mask&(InputLeft|InputRight) != 0 {
			world.VX[p] = 175
			if world.Flags[p]&1 == 0 {
				world.VX[p] *= -1
			}
		}
	}
	world.VX[p] += c.recoil
	c.recoil *= max(0, 1-10*dt)
	return world.State[p] == StateAttack || world.State[p] == StateParry || c.move == dash
}

// flags 10..12 movement, 13 invulnerable, 14..15 phase, 16..22 pressure.
func (c *combat) bits(i int32) uint32 {
	if i == PlayerIdx {
		v := c.move << 10
		if c.inv > 0 || world.Hurt > 0 {
			v |= 1 << 13
		}
		if world.State[i] == StateAttack {
			a := moves[c.move]
			t := a.duration - world.Timer[i]
			phase := uint32(1)
			if t >= a.start {
				phase = 2
			}
			if t >= a.end {
				phase = 3
			}
			v |= phase << 14
		}
		return v
	}
	if world.Flags[i]&FlagIsEnemy != 0 {
		return uint32(c.pressure[i]) << 16
	}
	return 0
}
func (c *combat) hit(i int32, dx, dy float32) bool {
	if world.State[16] != StateAttack || world.LastHit[i] == world.Swing {
		return false
	}
	a := moves[c.move]
	t := a.duration - world.Timer[16]
	if t < a.start || t >= a.end || abs(dx) > a.reach || dy > a.height {
		return false
	}
	if c.move != finisher && ((world.Flags[16]&1 != 0 && dx > 10) || (world.Flags[16]&1 == 0 && dx < -10)) {
		return false
	}
	world.LastHit[i] = world.Swing
	dmg := a.damage + world.XP/80*5
	if world.State[i] == StateStunned {
		dmg += dmg / 2
	} else {
		c.pressure[i] = min(100, c.pressure[i]+a.pressure)
		if c.pressure[i] >= 100 {
			world.State[i] = StateStunned
			world.Timer[i] = 1.8
		}
	}
	world.HP[i] -= dmg
	world.Cooldown[i] = .32
	world.Flags[i] |= FlagHitFlash
	world.VX[i] = a.push
	if dx > 0 {
		world.VX[i] *= -1
	}
	world.VY[i] = -a.lift
	world.HitstopRem = max(world.HitstopRem, a.stop)
	return true
}

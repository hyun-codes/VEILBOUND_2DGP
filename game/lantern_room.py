"""Light determines the visible surfaces and the collision geometry."""

from dataclasses import replace
from math import ceil, floor, isfinite, pi, sin, sqrt

from game.collision import CollisionWorld, Solid
from game.map_loader import MapFormatError, MapObject
from game.rail_light import RailLight
from game.rotating_chamber import RotatingChamber


def light_span(light, row, fraction=1):
    x, y, radius = light
    remaining = (radius * fraction) ** 2 - (row + 0.5 - y) ** 2
    if remaining >= 0:
        span = sqrt(remaining)
        return ceil(x - span - 0.5), floor(x + span - 0.5) + 1


class LanternRoom:
    RADIUS = 110
    CARRY_RADIUS = 46
    START_RADIUS = 39
    PROJECTOR_TURN = 0.60
    CHUTE_TRAVEL = 0.70
    FLOOD_TRAVEL = 0.65
    DEATH_DURATION = 0.70
    DEATH_LIGHT_DURATION = 0.25
    RESPAWN_DURATION = 0.18
    WIDTH, HEIGHT = 6, 13
    CHEST_HEIGHT = 7
    LANTERN_WIDTH, LANTERN_HEIGHT = 5, 9
    COYOTE_TIME, JUMP_BUFFER = 0.10, 0.12
    JUMP_SPEED, RISE_GRAVITY, FALL_GRAVITY = 238.0, 960.0, 1056.0
    MIN_RISE_TIME = 0.06
    RELEASE_GRAVITY = 2400.0
    APEX_FALL_SPEED = 40.0
    CRUMBLE_DELAY = 0.18
    DROP_WARNING = 0.26
    DROP_FALL = 0.25
    DROP_HOLD = 0.38
    SIBLING_HOP_TIME = 0.42
    SPEAR_WARNING = 0.10
    RAM_WARNING, RAM_TRAVEL, RAM_RETURN = 0.32, 0.25, 0.35
    SPEAR_PERIOD = 1.8
    SPEAR_EXTENDED_PHASE = 0.52
    ESCAPE_SIGNAL_TIME = 0.9
    ESCAPE_RIDE_TIME = 4.6
    CHAIN_REPLY_RAISE_TIME = 0.65
    WALK_SPEED = 72.0

    def __init__(self, data):
        self.data = data
        self.start = data.object_named("PlayerStart")
        self.exit = data.object_named("Exit")
        self.walk_through = data.properties.get("walkThrough") is True
        self.escape_winch = next((o for o in data.objects if o.kind == "EscapeWinch"), None)
        self.chain_winch = next((o for o in data.objects if o.kind == "ChainWinch"), None)
        siblings = tuple(obj for obj in data.objects if obj.kind == "Sibling")
        self.sibling = siblings[0] if siblings else None
        if len(siblings) > 1 or (self.exit.properties.get("waitSibling") and not self.sibling):
            raise MapFormatError("A story room needs one sibling for a reunion exit")
        pivots = tuple(o for o in data.objects if o.kind == 'RoomPivot')
        self.cranks = tuple(o for o in data.objects if o.kind == 'RoomCrank')
        if len(pivots) > 1 or bool(pivots) != bool(self.cranks):
            raise MapFormatError('A rotating room needs one pivot and at least one crank')
        self.chamber = RotatingChamber(pivots[0]) if pivots else None
        if self.chamber:
            # A square orb footprint preserves contact when the room turns by 90 degrees.
            self.LANTERN_WIDTH = self.LANTERN_HEIGHT = 8
        self.rotating_platforms = tuple(o for o in data.objects if o.kind == 'RotatingPlatform')
        if self.rotating_platforms and self.chamber is None:
            raise MapFormatError('Rotating platforms need a room pivot')
        self.ground = tuple(Solid(o.x, o.y, o.width, o.height) for o in data.objects if o.kind == "Ground")
        self.platforms = tuple(Solid(o.x, o.y, o.width, o.height)
                               for o in data.objects if o.kind == "LightPlatform")
        self.props = tuple(o for o in data.objects if o.kind in ("Wall", "Box"))
        self.brittle_ledges = tuple(Solid(o.x, o.y, o.width, o.height)
                                    for o in data.objects if o.kind == "BrittleLedge")
        self.drop_traps = tuple(o for o in data.objects if o.kind == "DropTrap")
        self.ram_traps = tuple(o for o in data.objects if o.kind == "RamTrap")
        self.timed_spears = tuple(o for o in data.objects if o.kind == "TimedSpears")
        self.spear_cycle_starts = {}
        spears = tuple(o for o in data.objects if o.kind == "SpearTrap")
        if len(spears) > 1:
            raise MapFormatError("A room supports one sibling spear prank")
        self.spear_trap = spears[0] if spears else None
        self.sibling_tricked = False
        crates = tuple(o for o in data.objects if o.kind == "PushCrate")
        if len(crates) > 1:
            raise MapFormatError("A room supports one movable crate")
        self.crate_start = crates[0] if crates else None
        self.keys = tuple(o for o in data.objects if o.kind == "Key")
        self.key_starts = self.keys
        self.plates = tuple(o for o in data.objects if o.kind == "PressurePlate")
        self.floods = tuple(o for o in data.objects if o.kind == "Flood")
        self.stationary_terrain = self.ground + self.platforms + self.brittle_ledges + tuple(
            Solid(o.x, o.y, o.width, o.height) for o in self.props) + data.solids
        self.terrain = self.stationary_terrain + tuple(
            Solid(o.x, o.y, o.width, o.height) for o in self.rotating_platforms)
        self.sockets = tuple(o for o in data.objects if o.kind == "Socket")
        initial = [o for o in self.sockets if o.properties.get("initial") is True]
        if len(initial) != 1 or not self.ground or not (self.platforms or data.solids):
            raise MapFormatError("A lantern room needs ground, light platforms and exactly one starting socket")
        for obj in (*self.terrain, *self.keys, *crates, *self.floods, *self.plates,
                    *self.drop_traps, *self.ram_traps, *self.timed_spears, *spears,
                    *self.rotating_platforms, self.exit):
            if not (0 <= obj.x < obj.x + obj.width <= data.width
                    and 0 <= obj.y < obj.y + obj.height <= data.height
                    and all(float(value).is_integer() for value in (obj.x, obj.y, obj.width, obj.height))):
                raise MapFormatError("Room rectangles need whole-pixel coordinates and positive size inside the map")
        ground = CollisionWorld(self.ground)
        terrain = CollisionWorld(self.terrain)
        if self.chamber:
            c = self.chamber
            if not (c.size / 2 <= c.x <= data.width - c.size / 2
                    and c.size / 2 <= c.y <= data.height - c.size / 2):
                raise MapFormatError('The rotating chamber must fit inside the map')
            for crank in self.cranks:
                if c.contains(crank.x, crank.y) or not ground.supported(crank.x, crank.y, self.WIDTH):
                    raise MapFormatError('A crank needs a safe stationary floor outside the rotating room')
            for part in self.rotating_platforms + tuple(k for k in self.keys if k.properties.get('rotates')):
                if (part.width <= 0 or part.height <= 0
                        or not all(c.contains(x, y) for x in (part.x, part.x + part.width)
                                   for y in (part.y, part.y + part.height))):
                    raise MapFormatError('Rotating rectangles must fit inside the chamber')
        for obj in (*self.sockets, self.start):
            surface = ground if obj is self.start else terrain
            if not (isfinite(obj.x) and self.WIDTH / 2 <= obj.x <= data.width - self.WIDTH / 2
                    and surface.supported(obj.x, obj.y, self.WIDTH)):
                raise MapFormatError("The start needs ground and sockets need a supporting surface")
        for socket in self.sockets:
            radius = socket.properties.get("radius", self.RADIUS)
            if type(radius) not in (int, float) or not isfinite(radius) or radius <= 0:
                raise MapFormatError("Socket radius must be positive")
        self.valves = tuple(o for o in data.objects if o.kind == "DrainValve")
        self.valve_links = {}
        for valve in self.valves:
            socket = data.object_named(valve.properties.get("socket"))
            flood = data.object_named(valve.properties.get("flood"))
            if socket not in self.sockets or flood not in self.floods or not terrain.supported(
                    valve.x, valve.y, self.WIDTH):
                raise MapFormatError("A drain valve needs a floor, socket and flood")
            self.valve_links[valve.name] = socket, flood
        if len(self.valve_links) != len(self.valves):
            raise MapFormatError("Drain valves need unique names")
        self.initial_socket = initial[0]
        points = [obj for obj in data.objects if obj.kind == "RailPoint"]
        self.rail = RailLight(data, points) if points else None
        self.projectors = tuple(o for o in data.objects if o.kind == "Projector")
        self.aims = {}
        for projector in self.projectors:
            targets = tuple(o for o in data.objects
                            if o.kind == "Focus" and o.properties.get("projector") == projector.name)
            if len(targets) < 2 or any(not (0 <= o.x < data.width and 0 <= o.y < data.height)
                                       for o in targets):
                raise MapFormatError("Projector needs at least two in-bounds focus points")
            for target in targets:
                radius = target.properties.get("radius")
                if type(radius) not in (int, float) or not isfinite(radius) or radius <= 0:
                    raise MapFormatError("Focus radius must be positive")
            self.aims[projector.name] = targets
        self.receivers = tuple(o for o in data.objects if o.kind == "Receiver")
        if len({plate.name for plate in self.plates}) != len(self.plates):
            raise MapFormatError("Pressure plates need unique names")
        linked = set()
        for plate in self.plates:
            name = plate.properties.get("projector")
            if (name not in self.aims or len(self.aims[name]) != 2 or name in linked
                    or plate.width <= 0 or not terrain.supported(plate.x + plate.width / 2, plate.y, plate.width)):
                raise MapFormatError("A pressure plate needs a supporting floor and its own two-focus projector")
            linked.add(name)
        required_socket = self.exit.properties.get("socket")
        self.exit_socket = data.object_named(required_socket) if required_socket else None
        if self.exit_socket is not None and self.exit_socket not in self.sockets:
            raise MapFormatError("Exit socket must refer to a socket")
        self.switches = tuple(o for o in data.objects if o.kind == "ProjectorSwitch")
        if any(o.properties.get("projector") not in self.aims for o in self.switches):
            raise MapFormatError("A projector switch must name an existing projector")
        self.switch_relays = {}
        for switch in self.switches:
            if "relay" in switch.properties:
                relay = data.object_named(switch.properties["relay"])
                if relay.kind != "Relay" or not (0 <= relay.x < data.width and 0 <= relay.y < data.height):
                    raise MapFormatError("A projector switch relay must be an in-bounds Relay")
                self.switch_relays[switch.name] = relay
        self.selected_focus = {}
        for control in self.projectors + self.switches:
            if focus := control.properties.get("selectFocus"):
                targets = self.aims[control.properties.get("projector", control.name)]
                indices = [i for i, o in enumerate(targets) if o.name == focus]
                if len(indices) != 1:
                    raise MapFormatError("A control must name one of its projector's focus points")
                self.selected_focus[control.name] = indices[0]
        self.fixtures = tuple(o for o in data.objects if o.kind == "FixedLight")
        self.fixed_lights = tuple((o.x, o.y, o.properties.get("radius", 0)) for o in self.fixtures)
        if any(type(r) not in (int, float) or not isfinite(r) or r <= 0
               or not (0 <= x < data.width and 0 <= y < data.height)
               for x, y, r in self.fixed_lights):
            raise MapFormatError("A fixed light needs an in-bounds position and positive radius")
        self.chutes = tuple(o for o in data.objects if o.kind == "Chute")
        self.chute_targets = {}
        for chute in self.chutes:
            target = data.object_named(chute.properties.get("socket"))
            if target not in self.sockets or target.y <= chute.y:
                raise MapFormatError("A chute must lead to a socket below it")
            self.chute_targets[chute.name] = target
        lamps = tuple(o for o in data.objects if o.kind in ("Beacon", "FixedLamp"))
        self.lamps = {o.name: (o, o.properties.get("radius")) for o in lamps}
        self.beacons = {name: lamp for name, lamp in self.lamps.items() if lamp[0].kind == "Beacon"}
        if len(self.lamps) != len(lamps) or "" in self.lamps:
            raise MapFormatError("Lamps need unique names")
        for beacon, radius in self.lamps.values():
            if not (type(radius) in (int, float) and isfinite(radius) and radius > 0
                    and self.WIDTH / 2 <= beacon.x <= data.width - self.WIDTH / 2
                    and 8 <= beacon.y <= data.height
                    and terrain.supported(beacon.x, beacon.y, self.WIDTH)):
                raise MapFormatError("A beacon needs a supporting surface and positive radius")
            socket = beacon.properties.get("socket")
            if socket and data.object_named(socket) not in self.sockets:
                raise MapFormatError("A beacon's socket must refer to a socket")
            if beacon.properties.get("beam") and beacon.properties["beam"] not in self.aims:
                raise MapFormatError("A beacon's beam must name a projector")
        self.fixed_lights += tuple((lamp.x, lamp.y - 8, radius)
                                   for lamp, radius in self.lamps.values() if lamp.kind == "FixedLamp")
        moving_traps = self.drop_traps + self.ram_traps
        trap_names = {trap.name for trap in moving_traps}
        if "" in trap_names or len(trap_names) != len(moving_traps):
            raise MapFormatError("Moving traps need unique names")
        for trap in self.drop_traps:
            floor_y = trap.properties.get("floor")
            trigger_x = trap.properties.get("triggerX")
            if (type(floor_y) is not int or not trap.y + trap.height < floor_y <= data.height
                    or type(trigger_x) is not int or not 4 <= trigger_x <= data.width - 4
                    or not terrain.supported(trigger_x, floor_y, self.WIDTH)):
                raise MapFormatError("A drop trap needs a supported floor trigger")
        for trap in self.ram_traps:
            distance = trap.properties.get("distance")
            release = trap.properties.get("releaseSocket")
            trigger = trap.properties.get("triggerX")
            key_name = trap.properties.get("afterKey")
            if (type(distance) is not int or not distance
                    or not 0 <= trap.x + distance <= data.width - trap.width
                    or (release is None) == (trigger is None)
                    or (release is not None and (not isinstance(release, str) or
                                                  not any(s.name == release for s in self.sockets)))
                    or (release is None and (type(trigger) is not int or not 4 <= trigger <= data.width - 4
                                             or not terrain.supported(trigger, trap.y + trap.height, self.WIDTH)))
                    or (key_name is not None and (trigger is None or
                                                 sum(key.name == key_name for key in self.keys) != 1))):
                raise MapFormatError("A ram needs travel and a supported trigger or release socket")
        self.ram_grilles = {}
        for prop in self.props:
            if "opensAfterRam" in prop.properties:
                name = prop.properties["opensAfterRam"]
                if prop.kind != "Wall" or not any(trap.name == name for trap in self.ram_traps):
                    raise MapFormatError("A grille must point to a ram in the room")
                self.ram_grilles[Solid(prop.x, prop.y, prop.width, prop.height)] = name
        spear_names = {trap.name for trap in self.timed_spears}
        if "" in spear_names or len(spear_names) != len(self.timed_spears):
            raise MapFormatError("Timed spears need unique names")
        for trap in self.timed_spears:
            offset = trap.properties.get("offset", 0)
            if (type(offset) not in (int, float) or not 0 <= offset < self.SPEAR_PERIOD
                    or trap.width <= 2
                    or not terrain.supported(trap.x + trap.width / 2, trap.y + trap.height, trap.width)):
                raise MapFormatError("Timed spears need a supported floor and a valid phase offset")
        if self.sibling:
            point = self.sibling
            destination = point.properties.get("destination")
            destination_y = self.start.y if self.chain_winch else point.y
            socket = point.properties.get("socket")
            landing = point.properties.get("fallY", point.y)
            trigger = point.properties.get("trigger", 0)
            if (type(trigger) not in (int, float) or not 0 <= trigger < data.width
                    or type(destination) not in (int, float) or not 0 <= destination < data.width
                    or not terrain.supported(point.x, point.y, 5)
                    or not terrain.supported(destination, destination_y, 5)
                    or type(landing) not in (int, float) or not point.y <= landing < data.height
                    or not terrain.supported(point.x, landing, 5)
                    or (socket and data.object_named(socket) not in self.sockets)):
                raise MapFormatError("A sibling needs supported start and destination points")
        if trap := self.spear_trap:
            plate = trap.properties.get("plateX")
            floor_y = trap.y + trap.height
            if (trap.width <= 2 or not self.sibling or type(plate) is not int
                    or not 5 <= plate < trap.x - 5 or self.sibling.y != floor_y
                    or not self.sibling.x <= plate <= self.sibling.properties["destination"]
                    or not terrain.supported(plate, floor_y, 10)
                    or not terrain.supported(trap.x + trap.width / 2, floor_y, trap.width)):
                raise MapFormatError("A spear trap needs a supported plate on the sibling's path")
        if winch := self.escape_winch:
            lift_x = winch.properties.get("liftX")
            if (not self.exit_socket or not self.sibling or not self.exit.properties.get("waitSibling")
                    or winch.x != self.sibling.properties["destination"] or winch.y != self.sibling.y
                    or type(lift_x) is not int or not winch.x < lift_x < self.exit.x
                    or not self.exit.y + self.exit.height < winch.y
                    or not terrain.supported(lift_x, winch.y, self.WIDTH)):
                raise MapFormatError("The escape winch needs a sibling, socket, and supported lift below the exit")
        if winch := self.chain_winch:
            self.chain_gate_start = data.object_named(winch.properties.get("gate"))
            self.chain_landing = data.object_named(winch.properties.get("landing"))
            self.chain_lever = data.object_named(winch.properties.get("lever"))
            self.chain_reply = data.object_named(winch.properties.get("reply"))
            beam = data.object_named(self.chain_reply.properties.get("beam"))
            beam_radius = beam.properties.get("radius")
            waiting = winch.properties.get("waitingX")
            drop = winch.properties.get("dropX")
            trigger = winch.properties.get("triggerX")
            gate = self.chain_gate_start
            rise = gate.properties.get("rise")
            if (not self.rail or len(points) != 2 or points[0].x != points[1].x or points[0].y <= points[1].y
                    or not self.sibling or not self.exit.properties.get("waitSibling")
                    or gate.kind != "ChainGate" or type(rise) is not int or not 0 < rise <= gate.y
                    or not (0 <= gate.x < gate.x + gate.width <= data.width
                            and 0 <= gate.y < gate.y + gate.height <= data.height)
                    or self.chain_landing.kind != "LightPlatform" or self.chain_reply.kind != "ChainReply"
                    or self.chain_lever.kind != "ChainLever" or self.chain_lever.y != self.chain_landing.y
                    or not self.chain_landing.x < self.chain_lever.x < self.chain_landing.x + self.chain_landing.width
                    or not terrain.supported(self.chain_reply.x, self.chain_reply.y, self.WIDTH)
                    or beam.kind != "ChainBeam" or not (0 <= beam.x < data.width and 0 <= beam.y < data.height)
                    or type(beam_radius) is not int or beam_radius <= 0
                    or type(waiting) is not int or not self.sibling.x < waiting < self.sibling.properties["destination"]
                    or not terrain.supported(waiting, self.sibling.y, 5)
                    or type(drop) is not int or not waiting < drop < self.sibling.properties["destination"]
                    or not self.sibling.y < self.start.y or not terrain.supported(drop, self.start.y, 5)
                    or type(trigger) is not int or not self.start.x < trigger < self.chain_landing.x):
                raise MapFormatError("A chain winch needs two vertical rail points, a gate, a landing and a sibling route")
            self.chain_high = self.rail.pause + self.rail.legs[0][-1]
            self.chain_beam = (beam.x, beam.y, beam_radius)
        self.reset()

    def reset(self):
        self.x, self.y = self.start.x, self.start.y
        self.vy = 0.0
        self.walk_time = 0.0
        self.facing = 1
        self.grounded = True
        self.jump_grace = self.jump_buffer = 0.0
        self.jump_support = None
        self.jump_time = 0.0
        self.jump_released = False
        self.complete = False
        self.death_elapsed = None
        self.death_impact = None
        self.respawn_elapsed = None
        self.socket = self.initial_socket
        self.collected = set()
        self.lit_beacons = set()
        self.cracked_at = {}
        self.drop_started = {}
        self.spear_cycle_starts = {trap.name: -trap.properties.get("offset", 0)
                                   for trap in self.timed_spears if trap.name in self.spear_cycle_starts}
        self.spear_height = self.spear_trap.height if self.spear_trap else 0
        self.sibling_hop = None
        self.escape_signal_at = self.escape_elapsed = None
        self.chain_started = None
        self.chain_reply_raised_at = None
        self.chain_latched = self.chain_returned = False
        self.elapsed = 0.0
        self.aim_indices = dict.fromkeys(self.aims, 0)
        self.turning = {}
        self.in_transit = None
        self.loose_lantern = None
        self.lantern_vy = 0.0
        self.crate = self.crate_start
        self.crate_vy = 0.0
        self.drained = None
        self.flood_from = {}
        self.drain_started = 0.0
        self.pressed_plates = set()
        self.rotation_control = False
        self.rotation_input = 0
        self.sibling_x = self.sibling.x if self.sibling else None
        self.sibling_y = self.sibling.y if self.sibling else None
        self.sibling_vy = 0.0
        self.sibling_travel = 0.0
        if self.chamber:
            self.chamber.reset()
            self.sync_rotation()
        self.update_pressure_plates()

    def sync_rotation(self):
        self.terrain = self.stationary_terrain + tuple(
            Solid(*self.chamber.rectangle(part)) for part in self.rotating_platforms)
        self.keys = tuple(replace(key, **dict(zip(('x', 'y', 'width', 'height'),
                                               self.chamber.rectangle(key))))
                          if key.properties.get('rotates') else key for key in self.key_starts)

    def step_rotation(self, dt, direction, interact):
        chamber = self.chamber
        if chamber is None:
            return False
        if chamber.turning:
            self.elapsed += dt
            turn = chamber.direction
            if chamber.advance(dt):
                if lamp := self.loose_lantern:
                    if chamber.contains(lamp.x, lamp.y - 4):
                        x, y = chamber.point(lamp.x, lamp.y - 4, turns=turn)
                        self.loose_lantern = replace(lamp, x=x, y=y + 4)
                        self.lantern_vy = 0.0
                if self.crate and chamber.contains(self.crate.x + self.crate.width / 2,
                                                   self.crate.y + self.crate.height / 2):
                    x, y = chamber.point(self.crate.x + self.crate.width / 2,
                                         self.crate.y + self.crate.height / 2, turns=turn)
                    self.crate = replace(self.crate, x=x - self.crate.width / 2, y=y - self.crate.height / 2)
                    self.crate_vy = 0.0
                self.sync_rotation()
            self.rotation_input = direction
            return True
        if not self.rotation_control:
            return False
        self.elapsed += dt
        if interact:
            self.rotation_control = False
            self.rotation_input = 0
            return True
        if direction and direction != self.rotation_input:
            chamber.begin(direction)
        self.rotation_input = direction
        return True

    def update_pressure_plates(self):
        for plate in self.plates:
            player = (self.grounded and self.death_elapsed is None
                      and abs(self.y - plate.y) < 0.5
                      and self.x + self.WIDTH / 2 > plate.x
                      and self.x - self.WIDTH / 2 < plate.x + plate.width)
            crate = (self.crate is not None and abs(self.crate.y + self.crate.height - plate.y) < 0.5
                     and self.crate.x + self.crate.width > plate.x
                     and self.crate.x < plate.x + plate.width)
            pressed = bool(player or crate)
            name = plate.properties["projector"]
            if self.aim_indices[name] != int(pressed):
                self.turning[name] = self.projected_light(name), self.elapsed
                self.aim_indices[name] = int(pressed)
            if pressed:
                self.pressed_plates.add(plate.name)
            else:
                self.pressed_plates.discard(plate.name)

    @property
    def carrying_lantern(self):
        return self.socket is None and self.loose_lantern is None and self.in_transit is None

    @property
    def light(self):
        if self.loose_lantern:
            x, y = self.loose_lantern.x, self.loose_lantern.y - 4
            if self.chamber and self.chamber.turning and self.chamber.contains(x, y):
                x, y = self.chamber.animated_point(x, y)
            return x, y, self.CARRY_RADIUS
        if self.in_transit:
            chute, target, started = self.in_transit
            progress = min(1.0, (self.elapsed - started) / self.CHUTE_TRAVEL)
            return (chute.x + (target.x - chute.x) * progress,
                    chute.y - 10 + (target.y - chute.y) * progress ** 2, self.CARRY_RADIUS)
        if self.socket is None:
            radius = self.CARRY_RADIUS
            if self.death_elapsed is not None:
                radius = max(3, radius * (1 - self.death_elapsed / self.DEATH_LIGHT_DURATION))
            return self.x, self.y - self.CHEST_HEIGHT, radius
        radius = self.socket.properties.get(
            "radius", self.START_RADIUS if self.socket is self.initial_socket else self.RADIUS)
        return self.socket.x, self.socket.y - 10, radius

    @property
    def lights(self):
        bases = (self.light, self.rail.at(self.rail_elapsed)) if self.rail else (self.light,)
        if self.escape_elapsed is not None:
            progress = self.escape_elapsed / self.ESCAPE_RIDE_TIME
            radius = 27 + 87 * sin(pi * progress) ** 2
            bases += ((self.escape_winch.properties["liftX"], self.escape_lift_y - 11, radius),)
        if self.chain_returned:
            bases += (self.chain_beam,)
        return bases + self.fixed_lights + self.projected_lights + tuple(
            (lamp.x, lamp.y - 8, radius)
            for name, (lamp, radius) in self.beacons.items() if name in self.lit_beacons)

    @property
    def rail_elapsed(self):
        if not self.chain_winch:
            return self.elapsed
        if self.chain_latched:
            return self.chain_high
        return 0.0 if self.chain_started is None else self.elapsed - self.chain_started

    @property
    def chain_gate(self):
        gate = self.chain_gate_start
        _, bottom = self.rail.points[0]
        _, top = self.rail.points[1]
        _, y, _ = self.rail.at(self.rail_elapsed)
        rise = round(gate.properties["rise"] * (bottom - y) / (bottom - top))
        return Solid(gate.x, gate.y - rise, gate.width, gate.height)

    @property
    def chain_reply_progress(self):
        if self.chain_reply_raised_at is None:
            return 0.0
        return min(1.0, (self.elapsed - self.chain_reply_raised_at) / self.CHAIN_REPLY_RAISE_TIME)

    @property
    def projected_lights(self):
        return tuple(self.projected_light(name) for name in self.aims)

    def projected_light(self, name):
        focus = self.aims[name][self.aim_indices[name]]
        destination = focus.x, focus.y, focus.properties["radius"]
        turn = self.turning.get(name)
        if turn is None:
            return destination
        origin, started = turn
        t = min(1.0, (self.elapsed - started) / self.PROJECTOR_TURN)
        ease = t * t * (3 - 2 * t)
        return tuple(a + (b - a) * ease for a, b in zip(origin, destination))

    def receiver_lit(self, receiver, *, projector=None):
        lights = self.projected_lights if projector is None else (self.projected_light(projector),)
        return any((receiver.x - x) ** 2 + (receiver.y - y) ** 2 <= radius ** 2
                   for x, y, radius in lights)

    def relay_lit(self, switch):
        return self.receiver_lit(self.switch_relays[switch.name],
                                 projector=switch.properties["projector"])

    def illuminated(self, x, y):
        return any((x - lx) ** 2 + (y - ly) ** 2 <= radius ** 2 for lx, ly, radius in self.lights)

    def water_depth(self, flood):
        start = self.flood_from.get(flood.name, flood.height)
        target = 0 if flood == self.drained else flood.height
        progress = min(1.0, (self.elapsed - self.drain_started) / self.FLOOD_TRAVEL)
        return start + (target - start) * progress

    def exposed(self, obj):
        right = obj.x + obj.width
        lights = self.lights
        for y in range(int(obj.y), int(obj.y + obj.height)):
            for light in lights:
                if span := light_span(light, y):
                    left, end = max(obj.x, span[0]), min(right, span[1])
                    if left < end:
                        yield Solid(left, y, end - left, 1)

    def collision(self, *, include_crate=True):
        bodies = self.terrain
        if self.chain_winch:
            bodies += (self.chain_gate,)
        if self.cracked_at:
            bodies = tuple(body for body in bodies if
                           self.elapsed - self.cracked_at.get(body, self.elapsed) < self.CRUMBLE_DELAY)
        if self.ram_grilles and self.drop_started:
            bodies = tuple(body for body in bodies if not self.grille_open(self.ram_grilles.get(body)))
        if include_crate and self.crate:
            bodies += (self.crate,)
        if self.story_door_closed:
            bodies += (self.exit,)
        if self.escape_elapsed is not None:
            bodies += (Solid(self.escape_winch.properties["liftX"] - 12, self.escape_lift_y, 24, 3),)
        return CollisionWorld(strip for body in bodies for strip in self.exposed(body))

    def grille_open(self, ram_name):
        started = self.drop_started.get(ram_name)
        return started is not None and self.elapsed - started >= self.RAM_WARNING + self.RAM_TRAVEL + self.RAM_RETURN

    def trap_block(self, trap):
        age = self.elapsed - self.drop_started.get(trap.name, self.elapsed)
        if age < self.DROP_WARNING:
            return None
        progress = (age - self.DROP_WARNING) / self.DROP_FALL
        if progress >= 1 + self.DROP_HOLD / self.DROP_FALL:
            return None
        ceiling = -trap.height - 6
        distance = trap.properties["floor"] - trap.height - ceiling
        return replace(trap, y=ceiling + distance * min(1, progress) ** 2)

    @property
    def spear_plate_pressed(self):
        trap = self.spear_trap
        plate, floor_y = trap.properties["plateX"], trap.y + trap.height
        return ((self.grounded and self.y == floor_y and abs(self.x - plate) <= 5)
                or (self.sibling_hop is None and self.sibling_y == floor_y
                    and abs(self.sibling_x - plate) <= 2))

    def update_spear_trap(self, dt):
        trap = self.spear_trap
        floor_y = trap.y + trap.height
        if (not self.sibling_tricked and self.sibling_x == trap.properties["plateX"]
                and trap.x - 4 <= self.x < trap.x + trap.width):
            self.sibling_hop = self.elapsed
            self.sibling_tricked = True
        if self.sibling_hop is not None:
            fraction = min(1.0, (self.elapsed - self.sibling_hop) / self.SIBLING_HOP_TIME)
            self.sibling_y = floor_y - 64 * fraction * (1 - fraction)
            if fraction >= 1:
                self.sibling_hop = None
        warning = self.sibling_hop is not None and self.elapsed - self.sibling_hop < self.SPEAR_WARNING
        travel = -150 if self.spear_plate_pressed or warning else 480
        self.spear_height = max(0, min(trap.height, self.spear_height + travel * dt))
        height = round(self.spear_height)
        if height:
            return self.hits_lit_trap(Solid(trap.x + 1, floor_y - height, trap.width - 2, height))
        return False

    def hits_lit_trap(self, area):
        return self._touches(area) and any(self._touches(row) for row in self.exposed(area))

    def ram_block(self, trap):
        age = self.elapsed - self.drop_started.get(trap.name, self.elapsed) - self.RAM_WARNING
        if age <= 0:
            return trap
        if age < self.RAM_TRAVEL:
            reach = (age / self.RAM_TRAVEL) ** 2
        else:
            reach = max(0, 1 - (age - self.RAM_TRAVEL) / self.RAM_RETURN)
        return replace(trap, x=trap.x + trap.properties["distance"] * reach)

    def spear_phase(self, trap):
        start = self.spear_cycle_starts.get(trap.name)
        return None if start is None else (self.elapsed - start) % self.SPEAR_PERIOD

    def timed_spear_height(self, trap):
        phase = self.spear_phase(trap)
        if phase is None:
            return 0
        rise = 1 + (phase - self.SPEAR_EXTENDED_PHASE) / 0.10
        return round(trap.height * max(0, min(1, rise, (1.14 - phase) / 0.18)))

    def update_traps(self, dt):
        if self.grounded:
            for ledge in self.brittle_ledges:
                if self.y == ledge.y and ledge.x <= self.x < ledge.x + ledge.width:
                    self.cracked_at.setdefault(ledge, self.elapsed)
        for trap in self.drop_traps:
            if trap.name not in self.drop_started:
                if (trap.properties.get("onChainReply")
                        or not (abs(self.y - trap.properties["floor"]) <= 19
                                and abs(self.x - trap.properties["triggerX"]) <= 4)):
                    continue
                self.drop_started[trap.name] = self.elapsed
            if (self.elapsed - self.drop_started[trap.name] >= self.DROP_WARNING
                    and (block := self.trap_block(trap))
                    and self.hits_lit_trap(block)):
                return "boulder"
        for trap in self.ram_traps:
            if trap.name not in self.drop_started:
                trigger = trap.properties.get("triggerX")
                key_name = trap.properties.get("afterKey")
                if (trigger is not None and self.grounded and self.y == trap.y + trap.height
                        and abs(self.x - trigger) <= 4
                        and (key_name is None or any(self.keys[i].name == key_name for i in self.collected))):
                    self.drop_started[trap.name] = self.elapsed
            age = self.elapsed - self.drop_started.get(trap.name, self.elapsed)
            if self.RAM_WARNING <= age < self.RAM_WARNING + self.RAM_TRAVEL + self.RAM_RETURN:
                if self.hits_lit_trap(self.ram_block(trap)):
                    return "ram"
        for trap in self.timed_spears:
            if (trap.name not in self.spear_cycle_starts
                    and trap.x - 4 <= self.x <= trap.x + trap.width + 4
                    and abs(self.y - (trap.y + trap.height)) <= 32):
                self.spear_cycle_starts[trap.name] = self.elapsed - self.SPEAR_EXTENDED_PHASE
            if height := self.timed_spear_height(trap):
                if self.hits_lit_trap(Solid(trap.x + 1, trap.y + trap.height - height, trap.width - 2, height)):
                    return "spears"
        if self.spear_trap and self.update_spear_trap(dt):
            return "spears"
        return None

    def move_crate(self, dt, direction, jumping):
        crate = self.crate
        center, feet = crate.x + crate.width / 2, crate.y + crate.height
        world = self.collision(include_crate=False)
        edge = crate.x if direction > 0 else crate.x + crate.width
        touching = abs(self.x + direction * self.WIDTH / 2 - edge) < 1e-6
        dx = 0
        if (direction and self.grounded and not jumping and not self.carrying_lantern and touching
                and abs(self.y - feet) < 6 and self.illuminated(edge, self.y - 5)):
            dx = direction * 38 * dt
        self.crate_vy = min(350, self.crate_vy + 960 * dt)
        x, y, _, landed, _ = world.move(center, feet, crate.width, crate.height, dx, self.crate_vy * dt)
        if landed:
            self.crate_vy = 0.0
        self.crate = replace(crate, x=x - crate.width / 2, y=y - crate.height)
        lamp = self.loose_lantern
        if lamp and crate.x <= lamp.x <= crate.x + crate.width and abs(lamp.y - crate.y) < 1e-6:
            self.loose_lantern = replace(lamp, x=lamp.x + x - center, y=lamp.y + y - feet)

    def _touches(self, obj):
        return (self.x + self.WIDTH / 2 > obj.x and self.x - self.WIDTH / 2 < obj.x + obj.width
                and self.y > obj.y and self.y - self.HEIGHT < obj.y + obj.height)

    def socket_locked(self, socket):
        if socket.properties.get("fixed"):
            return True
        if socket is self.socket and socket.properties.get("releaseInLight"):
            return not self.receiver_lit(socket)
        return False

    @property
    def exit_ready(self):
        return (len(self.collected) == len(self.keys)
                and (not self.exit.properties.get("carry") or self.carrying_lantern)
                and (self.chamber is None or self.chamber.orientation == self.chamber.exit_orientation)
                and len(self.lit_beacons) == len(self.beacons)
                and (self.exit_socket is None or self.socket is self.exit_socket)
                and (not self.exit.properties.get("waitSibling") or
                     self.sibling_x == self.sibling.properties["destination"])
                and (self.escape_winch is None or self.escape_signal >= 1)
                and (self.chain_winch is None or self.chain_returned)
                and all(self.receiver_lit(receiver) for receiver in self.receivers))

    @property
    def escape_signal(self):
        if self.escape_signal_at is None or self.socket is not self.exit_socket:
            return 0
        return min(1, (self.elapsed - self.escape_signal_at) / self.ESCAPE_SIGNAL_TIME)

    @property
    def escape_lift_y(self):
        progress = (self.escape_elapsed or 0) / self.ESCAPE_RIDE_TIME
        distance = self.escape_winch.y - self.exit.y - self.exit.height
        return self.escape_winch.y - round(distance * progress * progress * (3 - 2 * progress))

    @property
    def story_door_closed(self):
        return self.walk_through and not self.exit_ready

    def near_interaction(self, target):
        return abs(self.x - target.x) <= 9 and abs(self.y - target.y) <= 2

    def interaction(self):
        if self.complete or self.death_elapsed is not None or self.respawn_elapsed is not None:
            return None
        if self.loose_lantern and (abs(self.x - self.loose_lantern.x) <= 9
                                   and abs(self.y - self.loose_lantern.y) <= 9):
            return self.loose_lantern
        if not self.grounded:
            return None
        sockets = self.sockets if self.carrying_lantern else (self.socket,) if self.socket else ()
        if self.walk_through and self.carrying_lantern:
            sockets = tuple(socket for socket in sockets if socket is not self.initial_socket)
        chutes = tuple(o for o in self.chutes
                       if self.carrying_lantern or self.socket is self.chute_targets[o.name])
        switches = tuple(s for s in self.switches
                         if s.name not in self.switch_relays or self.relay_lit(s))
        valves = tuple(v for v in self.valves if self.valve_links[v.name][0] is self.socket)
        candidates = self.cranks + self.projectors + switches + chutes + valves + tuple(
            o for o in sockets if not self.socket_locked(o))
        if self.chain_winch and self.chain_latched:
            if self.chain_reply_raised_at is None:
                candidates += (self.chain_lever,)
            elif self.chain_reply_progress == 1 and not self.chain_returned and self.carrying_lantern:
                candidates += (self.chain_reply,)
        candidates = tuple(o for o in candidates if o.name not in
                           {plate.properties["projector"] for plate in self.plates})
        candidates += tuple(beacon for name, (beacon, _) in self.beacons.items()
                            if name not in self.lit_beacons
                            and self.illuminated(beacon.x, beacon.y - 8)
                            and (not beacon.properties.get("socket") or
                                 (self.socket and self.socket.name == beacon.properties["socket"]))
                            and (not (beam := beacon.properties.get("beam")) or
                                 self.receiver_lit(replace(beacon, y=beacon.y - 8), projector=beam)))
        return min((o for o in candidates if self.near_interaction(o)),
                   key=lambda o: abs(self.x - o.x), default=None)

    def interact(self):
        target = self.interaction()
        if target is None:
            if (self.chain_winch and self.grounded and self.chain_reply_progress < 1
                    and self.near_interaction(self.chain_reply)):
                return
            if self.carrying_lantern:
                self.loose_lantern = MapObject("Lantern", "LooseLantern", self.x, self.y, 0, 0, {})
                self.lantern_vy = 0.0
        elif target.kind == "LooseLantern":
            self.loose_lantern = None
            self.lantern_vy = 0.0
        elif target.kind == 'RoomCrank':
            self.rotation_control = True
            self.rotation_input = 0
        elif target.kind == "Beacon":
            self.lit_beacons.add(target.name)
        elif target.kind == "ChainLever":
            self.chain_reply_raised_at = self.elapsed
        elif target.kind == "ChainReply":
            self.chain_returned = True
            for trap in self.drop_traps:
                if trap.properties.get("onChainReply"):
                    self.drop_started.setdefault(trap.name, self.elapsed)
        elif target.kind == "DrainValve":
            _, flood = self.valve_links[target.name]
            if flood != self.drained:
                self.flood_from = {o.name: self.water_depth(o) for o in self.floods}
                self.drain_started = self.elapsed
                self.drained = flood
        elif target.kind in ("Projector", "ProjectorSwitch"):
            name = target.name if target.kind == "Projector" else target.properties["projector"]
            next_index = (self.aim_indices[name] + 1) % len(self.aims[name])
            index = self.selected_focus.get(target.name, next_index)
            if index != self.aim_indices[name]:
                self.turning[name] = self.projected_light(name), self.elapsed
                self.aim_indices[name] = index
        elif target.kind == "Chute":
            if self.carrying_lantern:
                self.in_transit = target, self.chute_targets[target.name], self.elapsed
            else:
                self.socket = None
        else:
            if target is self.socket:
                for trap in self.ram_traps:
                    if trap.properties.get("releaseSocket") == target.name:
                        self.drop_started.setdefault(trap.name, self.elapsed)
            self.socket = None if self.socket else target
            if self.escape_winch and self.socket is self.exit_socket:
                self.escape_signal_at = self.elapsed

    def start_jump(self, held):
        self.vy = -self.JUMP_SPEED
        self.jump_buffer = self.jump_grace = self.jump_time = 0.0
        self.jump_support = None
        self.jump_released = not held
        self.grounded = False

    def move_sibling(self, dt, collision):
        if not self.sibling:
            return
        point = self.sibling
        self.sibling_travel = 0.0
        if self.sibling_hop is not None:
            return
        socket = point.properties.get("socket")
        if self.x < point.properties.get("trigger", 0) or (socket and (
                self.socket is None or self.socket.name != socket)):
            return
        if self.escape_winch and self.escape_signal < 1:
            return
        if (landing := point.properties.get("fallY")) and self.sibling_y < landing:
            if self.sibling_vy or not collision.supported(self.sibling_x, self.sibling_y, 5):
                self.sibling_vy += self.FALL_GRAVITY * dt
                self.sibling_y = min(landing, self.sibling_y + self.sibling_vy * dt)
            return
        destination = point.properties["destination"]
        if self.chain_winch:
            if self.chain_started is None:
                return
            if not self.chain_returned:
                destination = self.chain_winch.properties["waitingX"]
        if (trap := self.spear_trap) and self.x <= trap.x + trap.width + self.WIDTH / 2:
            destination = trap.properties["plateX"]
        distance = destination - self.sibling_x
        speed = 48 if socket or self.chain_winch else 30
        dx = max(-speed * dt, min(distance, speed * dt))
        if not dx:
            return
        dropping = (self.chain_winch and self.chain_returned
                    and self.sibling_x >= self.chain_winch.properties["dropX"])
        if dropping and self.sibling_y < self.start.y:
            self.sibling_vy += self.FALL_GRAVITY * dt
            x, y, side, landed, _ = collision.move(self.sibling_x, self.sibling_y, 5, 11, dx, self.sibling_vy * dt)
            self.sibling_x, self.sibling_y = x, y
            self.sibling_travel = 0.0 if side else dx
            if landed:
                self.sibling_vy = 0.0
            return
        floor_y = self.sibling_y if dropping else point.y
        x, _, side, _, _ = collision.move(self.sibling_x, floor_y, 5, 11, dx, 0)
        if not side and collision.supported(x, floor_y, 5):
            self.sibling_x = x
            self.sibling_travel = dx

    def update_chain_crossing(self):
        lx, ly, radius = self.light
        if self.chain_started is None:
            winch = self.chain_winch
            if (self.carrying_lantern and self.x >= winch.properties["triggerX"]
                    and (lx - winch.x) ** 2 + (ly - winch.y) ** 2 <= radius ** 2):
                self.chain_started = self.elapsed
            return
        landing = self.chain_landing
        if self.grounded and self.y == landing.y and landing.x <= self.x < landing.x + landing.width:
            self.chain_latched = True

    def step(self, dt, direction, jump=False, interact=False, *, jump_held=True):
        if self.complete:
            return
        if self.escape_elapsed is not None and self.escape_elapsed < self.ESCAPE_RIDE_TIME:
            self.elapsed += dt
            self.escape_elapsed = min(self.ESCAPE_RIDE_TIME, self.escape_elapsed + dt)
            self.y = self.escape_lift_y
            return
        if self.death_elapsed is not None:
            self.death_elapsed += dt
            if self.death_elapsed >= self.DEATH_DURATION:
                self.reset()
                self.respawn_elapsed = 0.0
            return
        if self.respawn_elapsed is not None:
            self.respawn_elapsed += dt
            if self.respawn_elapsed >= self.RESPAWN_DURATION:
                self.respawn_elapsed = None
            return
        if self.step_rotation(dt, direction, interact):
            self.jump_grace = self.jump_buffer = 0.0
            self.jump_support = None
            return
        self.elapsed += dt
        if self.in_transit and self.elapsed - self.in_transit[2] >= self.CHUTE_TRAVEL:
            self.socket = self.in_transit[1]
            self.in_transit = None
        if direction:
            self.facing = direction
        if interact:
            self.interact()
            if self.rotation_control:
                return
        if self.crate:
            self.move_crate(dt, direction, jump)
            if self.crate.y > self.data.height:
                self.reset()
                return
        self.update_pressure_plates()
        collision = self.collision()
        if lamp := self.loose_lantern:
            self.lantern_vy = min(350.0, self.lantern_vy + 960.0 * dt)
            _, feet, _, landed, _ = collision.move(lamp.x, lamp.y, self.LANTERN_WIDTH,
                                                    self.LANTERN_HEIGHT, 0, self.lantern_vy * dt)
            if landed:
                self.lantern_vy = 0.0
            if feet - self.LANTERN_HEIGHT > self.data.height:
                self.reset()
                return
            if feet != lamp.y:
                self.loose_lantern = replace(lamp, y=feet)
                collision = self.collision()
        self.jump_buffer = self.JUMP_BUFFER if jump else max(0.0, self.jump_buffer - dt)
        supported = collision.supported(self.x, self.y, self.WIDTH)
        if self.grounded and supported:
            self.jump_grace = self.COYOTE_TIME
            self.jump_support = (self.x, self.y)
        else:
            self.jump_grace = max(0.0, self.jump_grace - dt)
        # Losing a surface to darkness must not create an invisible launch platform.
        if (self.jump_grace > 0 and not supported and self.jump_support
                and not collision.supported(*self.jump_support, self.WIDTH)):
            self.jump_grace = 0.0
        if self.jump_buffer > 0 and self.jump_grace > 0:
            self.start_jump(jump_held)
        gravity = self.RISE_GRAVITY if self.vy < 0 else self.FALL_GRAVITY
        self.jump_released |= not jump_held
        if self.vy < 0:
            if self.jump_released and self.jump_time >= self.MIN_RISE_TIME:
                gravity = self.RELEASE_GRAVITY
            self.jump_time += dt
        elif self.jump_time > 0 and not self.jump_released and self.vy < self.APEX_FALL_SPEED:
            # Ease into descent after the apex without raising the jump ceiling.
            gravity *= 0.5
        self.vy = min(350.0, self.vy + gravity * dt)
        previous_x = self.x
        previous_y = self.y
        self.x, self.y, _, landed, ceiling = collision.move(
            self.x, self.y, self.WIDTH, self.HEIGHT, direction * self.WALK_SPEED * dt, self.vy * dt)
        if ceiling:
            for offset in (-1, 1):
                x, _, side, _, _ = collision.move(
                    self.x, previous_y, self.WIDTH, self.HEIGHT, offset, 0)
                if side or collision.overlaps(x, previous_y, self.WIDTH, self.HEIGHT):
                    continue
                _, y, _, _, blocked = collision.move(
                    x, previous_y, self.WIDTH, self.HEIGHT, 0, self.vy * dt)
                if not blocked and not collision.overlaps(x, y, self.WIDTH, self.HEIGHT):
                    self.x, self.y, ceiling = x, y, False
                    break
        self.x = max(self.WIDTH / 2, min(self.x, self.data.width - self.WIDTH / 2))
        self.grounded = landed
        self.update_pressure_plates()
        if landed or ceiling:
            self.vy = 0.0
            self.jump_time = 0.0
        if landed and self.jump_buffer > 0:
            self.start_jump(jump_held)
            landed = False
        self.walk_time = self.walk_time + dt if landed and self.x != previous_x else 0.0
        impact = self.update_traps(dt)
        if impact or (not landed and self.y >= self.data.height) or any(
                flood.x <= self.x < flood.x + flood.width
                and flood.y + flood.height - self.water_depth(flood) < self.y < flood.y + flood.height
                for flood in self.floods):
            self.y = min(self.y, self.data.height - 1)
            self.death_elapsed = 0.0
            self.death_impact = impact
            self.update_pressure_plates()
            return
        for index, key in enumerate(self.keys):
            if index not in self.collected and any(self._touches(part) for part in self.exposed(key)):
                self.collected.add(index)
        if self.chain_winch and not self.chain_returned:
            self.update_chain_crossing()
        self.move_sibling(dt, collision)
        if self.escape_winch:
            lift_x = self.escape_winch.properties["liftX"]
            if landed and self.y == self.escape_winch.y and self.escape_elapsed == self.ESCAPE_RIDE_TIME:
                self.escape_elapsed = None
            if self.escape_elapsed is None and self.exit_ready:
                if landed and self.y == self.escape_winch.y and abs(self.x - lift_x) <= 3:
                    self.x, self.vy, self.walk_time, self.escape_elapsed = lift_x, 0, 0, 0
            if self.escape_elapsed is None:
                return
        if self.walk_through and self.exit.properties.get("carry"):
            crossed = self.x >= self.exit.x and self.y <= self.exit.y + self.exit.height
        elif self.walk_through:
            crossed = landed and self.x >= self.exit.x and self.y <= self.exit.y + self.exit.height
        else:
            crossed = (landed and self.exit.x <= self.x <= self.exit.x + self.exit.width
                       and self.exit.y <= self.y <= self.exit.y + self.exit.height)
        self.complete = crossed and self.exit_ready and self.illuminated(self.x, self.y)

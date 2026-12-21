from math import atan2, cos, sin, asin, pi, radians, tau, hypot, expm1
from .ground import Surface, Route
from mathutils import Vector, Quaternion

LENSES = (10, 15, 20, 25, 35, 50, 85, 100, 135)

UP = Vector((0, 0, 1))


def sample(context, p):
    s = context.scene
    if not p.car or p.car.name not in context.view_layer.objects:
        raise ValueError("Animiertes Auto in diesem View Layer wählen.")
    if p.target and p.target.name not in context.view_layer.objects:
        raise ValueError("Tracking-Punkt fehlt im View Layer.")
    if p.end <= p.start:
        raise ValueError("Das Ende muss nach dem Start liegen.")
    frame, sub = s.frame_current, s.frame_subframe
    rows = []
    try:
        for f in range(p.start, p.end + 1):
            s.frame_set(f)
            graph = context.evaluated_depsgraph_get()
            mat = p.car.evaluated_get(graph).matrix_world
            target = (p.target or p.car).evaluated_get(graph).matrix_world
            rows.append((mat.translation.copy(), target @ Vector(p.offset)))
    finally:
        s.frame_set(frame, subframe=sub)
    directions = []
    for i in range(len(rows)):
        v = rows[min(i + 1, len(rows)-1)][0] - rows[max(i-1, 0)][0]
        v.z = 0
        directions.append(v.normalized() if v.length > 1e-6 else None)
    last = next((v for v in directions if v is not None), None)
    if last is None:
        raise ValueError("Keine Fahrt im Abschnitt erkannt. Bewegtes Auto oder Rig wählen.")
    route = Route()
    route.grades = []
    if p.road:
        route.surface = Surface(p.road, context.evaluated_depsgraph_get())
    for (pos, target), direction in zip(rows, directions):
        if direction is not None:
            last = direction
        i = len(route)
        delta = rows[min(i+1,len(rows)-1)][0] - rows[max(i-1,0)][0]
        route.grades.append(delta.z/max(1e-6,delta.xy.length) if delta.xy.length > 1e-6 else 0.)
        route.append((pos, target, last, last.cross(UP)))
    route.build_stations(s.unit_settings.scale_length)
    return route


def angle(mode, phase):
    if mode == 'COUNTER':
        return pi * (0.18 + 0.64 * phase * phase * (3 - 2 * phase))
    return {'CHASE': pi, 'PUSH': 0, 'SIDE': pi/2, 'BIRD': 0, 'HARDMOUNT': 0}[mode]


class Controls:
    def __init__(self, p):
        self.last_aim = None
        self.mode = p.profile
        self.theta = angle(self.mode, 0)
        self.distance, self.side, self.height = p.distance, p.side, p.height
        self.arm_length = p.arm_length
        self.swing = self.lift = 0.
        self.contact_angle = None
        self.pan = self.tilt = self.roll = 0.
        self.shake = p.shake
        self.filtered = {}
        self.lens = int(p.focal)
        self.clearance = p.clearance
        self.vehicle_speed = 0.
        self.manual_speed = False
        self.travel_offset = 0.
        self.longitudinal = self.distance*cos(self.theta)
        self.acceleration = p.acceleration
        self.braking = p.braking
        self.trigger_dead = p.trigger_dead
        self.pedal_curve = p.pedal_curve
        self.command = 0.

    @property
    def shot(self):
        if self.mode in ('CHASE','PUSH'):
            return 'PUSH' if self.longitudinal > 0 else 'CHASE'
        return self.mode

    def pedal(self, raw):
        travel = min(1.,max(0.,(raw-self.trigger_dead)/(1.-self.trigger_dead)))
        # Retain a linear response right above neutral, with extra range at the top.
        return travel*((1.-self.pedal_curve)+self.pedal_curve*travel*travel)

    def drive(self, state, dt, subject_step, fps):
        # Distances and speeds measured along the tracking line, in metres and m/s.
        reference_speed = subject_step*fps
        throttle = self.pedal(state.get('r2',0))
        brake = self.pedal(state.get('l2',0))
        self.command = throttle*self.acceleration-brake*self.braking
        if not self.manual_speed:
            self.vehicle_speed = reference_speed
            if abs(self.command) < 1e-10:
                return
            self.manual_speed = True
        acceleration = self.command
        old = self.vehicle_speed
        self.vehicle_speed = max(0.,old+acceleration*dt)
        moving_time = min(dt,old/-acceleration) if acceleration < 0 else dt
        self.travel_offset += .5*(old+self.vehicle_speed)*moving_time - reference_speed*dt

    def edges(self, keys):
        if 'up' in keys or 'down' in keys:
            self.mode = 'CHASE' if 'up' in keys else 'PUSH'
        self.side += 0.5 * (int('right' in keys) - int('left' in keys))
        if 'triangle' in keys:
            self.pan = self.tilt = self.roll = 0.
            for axis in ('rx', 'ry'):
                self.filtered.pop(axis, None)
        if 'circle' in keys:
            self.lens = LENSES[(LENSES.index(self.lens)+1) % len(LENSES)]
        if 'square' in keys:
            self.shake = not self.shake

    def stick(self, p, state, prefix):
        x, y = (state.get(prefix + axis, 0.) for axis in 'xy')
        radius = hypot(x, y)
        if radius <= p.dead:
            return 0., 0.
        strength = ((min(radius, 1.) - p.dead) / (1. - p.dead)) ** p.curve
        if getattr(p, 'invert_' + prefix + 'x'):
            x = -x
        if getattr(p, 'invert_' + prefix + 'y'):
            y = -y
        return x * strength / radius, y * strength / radius

    def integrate(self, key, command, dt, damping):
        # Integrate the whole exponential velocity response, including partial frames.
        previous = self.filtered.get(key, 0.)
        gain = -expm1(-dt / damping) if damping else 1.
        change = (command - previous) * gain
        self.filtered[key] = previous + change
        return command * dt - change * damping

    def look(self, p, state, dt):
        x, y = self.stick(p, state, 'r')
        pan = -radians(p.pan_speed) * self.integrate('rx', x, dt, p.damping)
        tilt = radians(p.tilt_speed) * self.integrate('ry', y, dt, p.damping)
        roll = state.get('l1', 0) - state.get('r1', 0)
        self.roll += radians(p.roll_speed) * roll * dt
        return pan, tilt

    def advance(self, p, state, dt, phase):
        goal = angle(self.mode, phase)
        delta = (goal - self.theta + pi) % tau - pi
        self.theta += max(-dt*pi/1.2, min(dt*pi/1.2, delta))
        x, y = self.stick(p, state, 'l')
        speed = radians(p.arm_speed)
        if y > 0 and self.contact_angle is not None:
            self.lift = max(self.lift, self.contact_angle)
            self.contact_angle = None
        self.swing += speed * self.integrate('lx', x, dt, p.arm_damping)
        self.lift += speed * self.integrate('ly', y, dt, p.arm_damping)
        limit = radians(80)
        if abs(self.lift) >= limit:
            self.lift = max(-limit, min(limit, self.lift))
            self.filtered['ly'] = 0.
        pan, tilt = self.look(p, state, dt)
        self.pan += pan
        self.tilt = max(-1.5, min(1.5, self.tilt + tilt))

    def pose_at(self, route, i, scale):
        radial = self.distance+self.arm_length
        self.longitudinal = self.distance*cos(self.theta)+self.travel_offset
        station = route.follow_stations[i]+radial*cos(self.theta)+self.travel_offset
        pos, forward, right = route.at(station,scale)
        lateral = self.side + radial*sin(self.theta)
        pivot = pos+right*(lateral/scale)
        surface = route.surface
        # Symmetric spatial suspension. Fit the local road plane over several
        # wheel contacts, independent of playback rate and direction of travel.
        base, pitch, bank = route.mount(station, lateral, scale)
        up = (UP-forward*pitch-right*bank).normalized()
        forward = (forward+UP*pitch).normalized()
        right = forward.cross(up).normalized()
        pivot.z = base
        pivot.z += max(self.height,self.clearance)/(scale*up.z)
        return self.arm_pose(pivot,route[i][1],forward,right,scale,surface,up)

    def aim(self, direction):
        if direction.length < 1e-7:
            return self.last_aim or Quaternion()
        view = direction.normalized()
        nominal = view.to_track_quat('-Z','Y')
        if self.last_aim is None:
            aim = nominal
        else:
            previous_view = self.last_aim @ Vector((0,0,-1))
            carried = previous_view.rotation_difference(view) @ self.last_aim
            # At the zenith/nadir world-up has no unique projection. Transport
            # the previous camera axes across the pole and retain the nearer roll.
            inverted = nominal @ Quaternion((0,0,1),pi)
            if abs(inverted.dot(carried)) > abs(nominal.dot(carried)):
                nominal = inverted
            blend = max(0.,min(1.,(.985-abs(view.z))/.08))
            aim = carried.slerp(nominal,blend)
        self.last_aim = aim
        return aim

    def arm_pose(self, pivot, target, forward, right, scale, surface, up=UP):
        outward = forward*cos(self.theta)+right*sin(self.theta)
        tangent = right*(-cos(self.theta))+forward*sin(self.theta)
        horizontal = -outward*cos(self.swing)+tangent*sin(self.swing)
        length = self.arm_length/scale

        def tip(elevation):
            return pivot+length*(horizontal*cos(elevation)+up*sin(elevation))

        def clears(point):
            floor = surface.support(point, 10/scale)
            if floor is None:
                return True
            if isinstance(surface, Surface):
                floor = surface.camera_floor(point, forward, scale, floor)
            return point.z >= floor + self.clearance/scale

        loc = tip(self.lift)
        self.contact_angle = None
        if surface and not clears(loc):
            low, high = self.lift, pi/2
            for _ in range(21):
                mid = (low + high) * .5
                if clears(tip(mid)):
                    high = mid
                else:
                    low = mid
            loc = tip(high)
            self.contact_angle = high
            # Passive clearance must not ratchet up the commanded elevation.
            # When actively lowering, stop the motor at contact for immediate reversal.
            if self.filtered.get('ly', 0.) < -1e-5:
                self.lift = high
                self.filtered['ly'] = 0.
        aim = self.aim(target-loc)
        rot = aim @ Quaternion((0,1,0),self.pan) @ Quaternion((1,0,0),self.tilt) @ Quaternion((0,0,1),self.roll)
        return loc, rot, self.shake, self.lens, pivot

BIRD_SPEEDS = (5, 10, 20, 30, 50, 80, 100, 120, 160, 200, 250, 300, 360, 500, 720, 1000, 1440, 1800)


class Bird(Controls):
    """Horizontal flight follows yaw only. Triggers control world height."""
    def __init__(self,p,matrix,scale):
        super().__init__(p)
        self.speed_limit = p.bird_speed
        self.position=matrix.translation.copy()
        rotation=matrix.to_quaternion()
        direction=rotation @ Vector((0,0,-1))
        if direction.xy.length < 1e-5:
            right = rotation @ Vector((1, 0, 0))
            self.yaw = atan2(right.y, right.x)
        else:
            self.yaw = atan2(-direction.x, direction.y)
        self.pitch=asin(max(-1.,min(1.,direction.z)))
        neutral=Quaternion(UP,self.yaw) @ Quaternion((1,0,0),pi/2+self.pitch)
        self.roll=(neutral.inverted() @ rotation).to_swing_twist('Z')[1]
        self.scale=scale

    def edges(self,keys):
        super().edges(keys-{'up','down','right','left'})
        kmh = self.speed_limit * 3.6
        if 'up' in keys:
            self.speed_limit = next((v for v in BIRD_SPEEDS if v > kmh + .001), BIRD_SPEEDS[-1]) / 3.6
        elif 'down' in keys:
            self.speed_limit = next((v for v in reversed(BIRD_SPEEDS) if v < kmh - .001), kmh) / 3.6
        if 'triangle' in keys:
            self.pitch=0.

    def drive(self,state,dt,subject_step,fps):
        pass

    def advance(self,p,state,dt,phase):
        x, y = self.stick(p, state, 'l')
        climb = self.pedal(state.get('r2', 0.)) - self.pedal(state.get('l2', 0.))
        dx = self.integrate('lx', x * self.speed_limit, dt, p.bird_damping)
        dy = self.integrate('ly', y * self.speed_limit, dt, p.bird_damping)
        dz = self.integrate('height', climb, dt, p.bird_damping) * p.bird_climb
        pan, tilt = self.look(p, state, dt)
        heading = Quaternion(UP, self.yaw + pan * .5)
        self.position += (heading @ Vector((dx, dy, dz))) / self.scale
        self.yaw += pan
        self.pitch = max(-pi/2, min(pi/2, self.pitch + tilt))
        self.vehicle_speed = hypot(self.filtered['lx'], self.filtered['ly'],
                                   self.filtered['height'] * p.bird_climb)

    def pose_at(self,route,i,scale):
        q=Quaternion(UP,self.yaw) @ Quaternion((1,0,0),pi/2+self.pitch) @ Quaternion((0,0,1),self.roll)
        loc=self.position.copy()
        return loc,q,self.shake,self.lens,loc.copy()


def route_step(route,i):
    return route.follow_stations[i]-route.follow_stations[i-1] if hasattr(route,'follow_stations') else 0.

"""Body-fixed camera coordinates with independent local gimbal rotation."""
from math import radians
from mathutils import Quaternion, Vector
from .motion import Controls, UP

# Anchor relative to half-extents (front, right, up), extension axis, view.
PRESETS = {
    'BUMPER': ('Frontstoßfänger · Straße', (1, 0, -.53), (1, 0, 0), (1, 0, .025)),
    'NOSE': ('Front · zurück aufs Auto', (1, 0, .12), (1, 0, 0), (-1, 0, -.18)),
    'REAR': ('Heckstoßfänger · Straße', (-1, 0, -.35), (-1, 0, 0), (-1, 0, 0)),
    'TAIL': ('Heck · aufs Auto', (-1, 0, .27), (-1, 0, 0), (1, 0, -.19)),
    'ROOF': ('Dach · nach vorn', (0, 0, 1), (0, 0, 1), (1, 0, -.22)),
    'ROOF_BACK': ('Dach · nach hinten', (0, 0, 1), (0, 0, 1), (-1, 0, -.08)),
    'LEFT': ('Flanke links · nach vorn', (-.85, -1, .12), (0, -1, 0), (1, .22, -.12)),
    'RIGHT': ('Flanke rechts · nach vorn', (-.85, 1, .12), (0, 1, 0), (1, -.22, -.12)),
    'WHEEL_L': ('Vorderrad links', (.22, -1, -.51), (0, -1, 0), (.55, .28, 0)),
    'WHEEL_R': ('Vorderrad rechts', (.22, 1, -.51), (0, 1, 0), (.55, -.28, 0)),
}
AXES = {'X': (1,0,0), '-X': (-1,0,0), 'Y': (0,1,0), '-Y': (0,-1,0)}


def preset_distance(settings, context):
    settings.mount_distance = {
        'NOSE': 2.65, 'TAIL': 2.65,
        'WHEEL_L': .7, 'WHEEL_R': .7,
        'ROOF': .22, 'ROOF_BACK': .22,
    }.get(settings.mount_preset, .45)


def bounds(ctx, car, axes):
    graph = ctx.evaluated_depsgraph_get()
    body = car.evaluated_get(graph).matrix_world
    inverse = body.to_quaternion().inverted()
    points = []
    for obj in [car, *car.children_recursive]:
        if obj.type != 'MESH' or obj.hide_render or obj.name not in ctx.view_layer.objects:
            continue
        mesh = obj.evaluated_get(graph)
        for corner in mesh.bound_box:
            local = inverse @ (mesh.matrix_world @ Vector(corner) - body.translation)
            points.append(Vector(tuple(local.dot(axis) for axis in axes)))
    if not points:
        raise ValueError('Fahrzeug mit sichtbarer Mesh-Karosserie auswählen.')
    lo = Vector(tuple(min(col) for col in zip(*points)))
    hi = Vector(tuple(max(col) for col in zip(*points)))
    return (hi + lo) * .5, (hi - lo) * .5


class Hardmount(Controls):
    def __init__(self, ctx, p):
        super().__init__(p)
        if not p.car or p.car.name not in ctx.view_layer.objects:
            raise ValueError('Fahrzeug oder Fahrzeug-Rig auswählen.')
        if p.end <= p.start:
            raise ValueError('Das Ende muss nach dem Start liegen.')
        scene = ctx.scene
        self.scale = scene.unit_settings.scale_length
        forward = Vector(AXES[p.mount_axis])
        axes = (forward, forward.cross(UP), UP)
        frame, sub = scene.frame_current, scene.frame_subframe
        try:
            scene.frame_set(p.start)
            center, extent = bounds(ctx, p.car, axes)
        finally:
            scene.frame_set(frame, subframe=sub)

        def local(values):
            return sum((axis * value for axis, value in zip(axes, values)), Vector())

        self.label, anchor, normal, view = PRESETS[p.mount_preset]
        self.origin = local(center + extent * Vector(anchor))
        self.axes = axes
        self.set_offset(p)
        self.normal = local(normal)
        self.distance = p.mount_distance
        self.base = local(view).to_track_quat('-Z', 'Y')

    def set_offset(self, p):
        self.anchor = self.origin.copy()
        for axis, value in zip(self.axes, p.mount_offset):
            self.anchor += axis * (value / self.scale)

    def adjust(self, p, state, dt):
        value = state.get('ly', 0.)
        if abs(value) > p.dead:
            _, amount = self.stick(p, state, 'l')
            p.mount_distance = self.distance + amount * dt
            self.distance = p.mount_distance

    def edges(self, keys):
        super().edges(keys & {'triangle', 'circle', 'square'})

    def drive(self, state, dt, subject_step, fps):
        pass

    def advance(self, p, state, dt, phase):
        pan, tilt = self.look(p, state, dt)
        self.pan += pan
        self.tilt = max(-radians(89), min(radians(89), self.tilt + tilt))

    def pose_at(self, route, i, scale):
        loc = self.anchor + self.normal * (self.distance / self.scale)
        orientation = (Quaternion(UP, self.pan) @ self.base
                       @ Quaternion((1,0,0), self.tilt) @ Quaternion((0,0,1), self.roll))
        return loc, orientation, self.shake, self.lens, Vector()

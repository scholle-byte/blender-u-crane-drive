"""Run on the SUV scene in a disposable process."""
from types import SimpleNamespace
from unittest.mock import patch
import bpy
import bl_ext.user_default.u_crane as uc

ctx = bpy.context
s = ctx.scene
p = s.ucrane
originals = [take.cam for take in p.takes]
car = p.car
p.profile = 'HARDMOUNT'
p.start, p.end = 225, 250
p.focal = '25'
p.shake = False


def check_mount(cam, expected):
    for frame in (0, 225, 233, 250, 540, 1172):
        s.frame_set(frame, subframe=.5)
        body = car.matrix_world
        local = body.to_quaternion().inverted() @ (cam.matrix_world.translation - body.translation)
        assert (local - expected).length < .0002, (frame, local, expected)


assert len(uc.hardmount.PRESETS) == 10
for key in uc.hardmount.PRESETS:
    p.mount_preset = key
    control = uc.hardmount.Hardmount(ctx, p)
    loc = control.pose_at(None, 0, 1)[0]
    assert bpy.ops.ucrane.action(action='generate') == {'FINISHED'}
    check_mount(s.camera, loc)
    assert bpy.ops.ucrane.remove_take() == {'FINISHED'}

p.mount_offset = (.15, -.08, .03)
control = uc.hardmount.Hardmount(ctx, p)
initial, base, *_ = control.pose_at(None, 0, 1)
control.adjust(p, {'ly': 1}, .25)
expected = control.pose_at(None, 0, 1)[0]
assert abs((initial - expected).length - .25) < .00001
distance = p.mount_distance
class Session:
    modal = uc.UCDrive.modal
    pose = uc.UCDrive.pose
    finish = uc.UCDrive.finish

    def report(self, level, msg):
        raise AssertionError(msg)

d = Session()
d.control = control
d.crane = uc.rig.Rig(s, None, p.freq, p.strength)
d.crane.attach(car)
d.scene, d.diagnostic, d.recording, d.timer = s, False, False, None
d.held, d.samples, d.route = set(), [], range(26)
d.last = 0
d.pad = SimpleNamespace(poll=lambda: (state, 'Simuliert'))
uc.ACTIVE = d
for now, state in [(0, {'x':1}), (.04, {'ly':1,'rx':1,'ry':.5,'r1':1,'circle':1}),
                   (.3, {'triangle':1}), (.45, {'x':1})]:
    with patch.object(uc.time, 'monotonic', return_value=now):
        d.modal(ctx, SimpleNamespace(type='TIMER'))
assert uc.ACTIVE is None and p.mount_distance == distance
assert abs(d.samples[6][1].dot(base)) < .999 and d.samples[6][3] == 35
assert abs(d.samples[-1][1].dot(base)) > .99999
check_mount(s.camera, expected)
p.profile = 'CHASE'
assert bpy.ops.ucrane.action(action='smooth') == {'FINISHED'}
check_mount(s.camera, expected)
p.mount_distance = 5
assert bpy.ops.ucrane.action(action='settings') == {'FINISHED'}
assert p.profile == 'HARDMOUNT' and p.mount_distance == distance
assert [take.cam for take in p.takes][:-2] == originals
print('PASS: 10 mounts, subframes, distance, X, gimbal, lens, reset, smoothing, restore')

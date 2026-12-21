"""Framing and speed changes in a disposable SUV project."""
import bpy
from mathutils import Matrix
from bl_ext.user_default.u_crane import live, motion

ctx = bpy.context
s = ctx.scene
p = s.ucrane
before = (s.camera, len(p.takes), len(bpy.data.objects), len(bpy.data.cameras), s.frame_current)
area = next(a for a in ctx.screen.areas if a.type == 'VIEW_3D')
with ctx.temp_override(area=area):
    space = ctx.space_data
    view = (space.camera, space.use_local_camera, space.region_3d.view_perspective)
    p.profile = 'HARDMOUNT'
    p.mount_preset = 'LEFT'
    p.mount_distance = .5
    live.refresh()
    assert live.current and space.camera == live.current.rig.cam
    camera = space.camera
    ctx.view_layer.update()
    loc = camera.matrix_world.translation.copy()
    p.mount_distance = 1.75
    live.refresh()
    ctx.view_layer.update()
    assert abs((camera.matrix_world.translation-loc).length-1.25) < .0002
    p.mount_offset[2] += .35
    p.focal = '85'
    live.refresh()
    ctx.view_layer.update()
    assert camera.data.lens == 85
    assert space.camera == camera and s.camera == before[0]
    assert bpy.ops.ucrane.action(action='generate') == {'FINISHED'}
    assert live.current is None and len(p.takes) == before[1]+1
    assert bpy.ops.ucrane.remove_take() == {'FINISHED'}
    s.camera = before[0]
    s.frame_set(before[-1])
    view = (space.camera, space.use_local_camera, space.region_3d.view_perspective)
    bpy.ops.ucrane.action(action='live')
    assert live.current
    p.profile = 'BIRD'
    live.refresh()
    assert not live.current
    assert view == (space.camera, space.use_local_camera, space.region_3d.view_perspective)
assert before == (s.camera, len(p.takes), len(bpy.data.objects), len(bpy.data.cameras), s.frame_current)
p.bird_speed = 6
assert abs(p.bird_kmh-21.6) < .001
p.bird_damping = 0
for speed in motion.BIRD_SPEEDS:
    bpy.ops.ucrane.action(action='bird_speed', speed=speed)
    b = motion.Bird(p, Matrix.Identity(4), 1)
    b.advance(p, {'ly':1}, 1, 0)
    assert abs(b.position.length-speed/3.6) < .0001
p.bird_damping = .14
p.bird_kmh = 360
b = motion.Bird(p, Matrix.Identity(4), 1)
b.advance(p, {'ly':1}, 3, 0)
b.edges({'up'})
b.advance(p, {'ly':1}, .01, 0)
assert 100 < b.vehicle_speed < b.speed_limit and abs(b.speed_limit*3.6-500)<.001
b.edges({'down'})
assert abs(b.speed_limit-100)<.001
print('PASS Live framing, distance, lens, cleanup, take creation and Bird speeds')

"""Integration check. Run on a disposable racetrack.blend copy with the ZIP installed."""
import bpy
import addon_utils
from bpy_extras.object_utils import world_to_camera_view
from types import SimpleNamespace
from unittest.mock import patch
from math import pi
import os

name = 'bl_ext.user_default.u_crane'
addon_utils.disable(name)
assert not hasattr(bpy.types.Scene,'ucrane')
uc = addon_utils.enable(name)
assert uc
ctx = bpy.context
s = ctx.scene
p = s.ucrane
p.car = s.objects['Cube']
p.target = s.objects['RIG_cam_target']
p.source = s.camera
p.start,p.end = 25,60
originals = list(s.objects)
def fingerprint():
    return [(o.name, o.parent and o.parent.name, tuple(o.constraints.keys()),
             [(fc.data_path,fc.array_index,tuple(tuple(k.co) for k in fc.keyframe_points))
              for ad in [o.animation_data] if ad and ad.action
              for fc in ad.action.layers[0].strips[0].channelbag(ad.action_slot).fcurves])
            for o in originals]

before = fingerprint()
original_takes = [t.cam for t in p.takes]
rows = uc.motion.sample(ctx,p)
for mode,_label,_ in uc.PROFILES:
    if mode in ("BIRD", "HARDMOUNT"):
        continue
    p.profile = mode
    assert bpy.ops.ucrane.action(action='generate') == {'FINISHED'}
    cam = s.camera
    for i,(_,target,forward,right) in enumerate(rows):
        s.frame_set(p.start+i)
        proj = world_to_camera_view(s,cam,target)
        assert abs(proj.x-.5)<.001 and abs(proj.y-.5)<.001 and proj.z>0, (mode,i,proj)
        delta = cam.matrix_world.translation-rows[i][0]
        tip = cam.parent.parent
        assert abs((tip.matrix_world.translation-tip.parent.matrix_world.translation).length-p.arm_length)<.001
    c = uc.motion.Controls(p)
    for i in range(len(rows)):
        a=c.pose_at(rows,i,1)[4]
        c.edges({'right'})
        b=c.pose_at(rows,i,1)[4]
        assert abs((a-b).length-.5)<.0001
        c.edges({'left'})
p.profile = 'CHASE'
c = uc.motion.Controls(p)
c.edges({'down'})
for i in range(90):
    angle = c.theta
    c.advance(p,{},1/60,0)
    assert abs(c.theta-angle)<=pi/1.2/60+.00001
assert abs(c.theta)<.00001
c.edges({'up'})
assert c.mode=='CHASE'
for key,attr,sign in [('lx','swing',1),('ly','lift',1),('rx','pan',-1),('ry','tilt',1),
                       ('l1','roll',1),('r1','roll',-1)]:
    c=uc.motion.Controls(p)
    start=getattr(c,attr)
    c.advance(p,{key:1},.1,0)
    assert (getattr(c,attr)-start)*sign>0
# Swing and lift rotate the tip at fixed radius around the vehicle-mounted pivot.
for mode in ('CHASE','PUSH','SIDE','COUNTER'):
    p.profile=mode
    boom=uc.motion.Controls(p)
    row=rows[0]
    from math import cos,sin
    from mathutils import Vector
    scale=s.unit_settings.scale_length
    outward=row[2]*cos(boom.theta)+row[3]*sin(boom.theta)
    pivot=boom.pose_at(rows,0,scale)[4]
    for _ in range(25):
        boom.advance(p,{'lx':.85,'ly':.7},.025,0)
        assert abs((boom.pose_at(rows,0,scale)[0]-pivot).length*scale-p.arm_length)<.0001
    assert boom.pose_at(rows,0,scale)[0].z>pivot.z
p.profile='CHASE'
c.edges({'right','square'})
loc=c.pose_at(rows,0,1)[0]
c.pan,c.tilt,c.roll = 1,1,1
c.edges({'triangle'})
assert c.shake and c.pose_at(rows,0,1)[0]==loc and not any((c.pan,c.tilt,c.roll))

# Drive's actual modal callback, driven by scripted snapshots and a variable clock.
class Session:
    modal = uc.UCDrive.modal
    pose = uc.UCDrive.pose
    finish = uc.UCDrive.finish
    def report(self,level,msg):
        raise AssertionError(msg)

d=Session()
d.crane=uc.rig.Rig(s,p.source,p.freq,p.strength)
d.scene,d.diagnostic,d.recording,d.timer=s,False,False,None
d.held,d.samples,d.route=set(),[],rows
d.control=uc.motion.Controls(p)
d.last=0
d.pad=SimpleNamespace(poll=lambda:(state,'Simuliert'))
uc.ACTIVE=d
event=SimpleNamespace(type='TIMER')
for now,state in [(0,{'x':1}),(.045,{}),(.11,{'right':1,'square':1}),(.21,{'right':1}),
                  (.32,{}),(.41,{'x':1})]:
    with patch.object(uc.time,'monotonic',return_value=now):
        d.modal(ctx,event)
assert uc.ACTIVE is None and d.control.side == .5
take = p.takes[p.index]
assert take.start==25 and take.end==25+int(.41*s.render.fps/s.render.fps_base)
for i,(loc,rotation,shake,lens,pivot) in enumerate(d.samples,take.start):
    s.frame_set(i)
    assert (s.camera.parent.parent.matrix_world.translation-loc).length<.0001
    assert abs(s.camera.parent.rotation_quaternion.dot(rotation))>.9999
    assert bool(s.camera['Shake'])==shake
    if shake:
        assert max(abs(v) for v in s.camera.rotation_euler)>.00001
assert bpy.ops.ucrane.action(action='smooth')=={'FINISHED'}
assert len(p.takes)==len(original_takes)+6
assert [t.cam for t in p.takes][:len(original_takes)] == original_takes
assert fingerprint()==before
assert bpy.ops.ucrane.action(action='settings')=={'FINISHED'}
p.index=len(original_takes)
bpy.ops.ucrane.action(action='view')
# A complete pedal tap inside one output frame must survive a later viewport stall.
d=Session()
d.crane=uc.rig.Rig(s,p.source,p.freq,p.strength)
d.scene,d.diagnostic,d.recording,d.timer=s,False,False,None
d.held,d.samples,d.route=set(),[],rows
d.control=uc.motion.Controls(p)
d.last=0
d.pad=SimpleNamespace(poll=lambda:(state,'Simuliert'))
uc.ACTIVE=d
fps=s.render.fps/s.render.fps_base
initial=(rows.follow_stations[1]-rows.follow_stations[0])*fps
for now,state in [(0,{'x':1}),(.005,{'r2':.5,'lx':1}),(.015,{}),(.3,{'x':1})]:
    with patch.object(uc.time,'monotonic',return_value=now):
        d.modal(ctx,event)
expected=initial+.01*d.control.pedal(.5)*p.acceleration
assert abs(d.control.vehicle_speed-expected)<1e-7
assert d.control.swing > 0
assert len(d.samples)==1+int(.3*fps) and d.skipped==len(d.samples)-2
if os.getenv('UC_RENDER'):
    s.render.engine='CYCLES'
    s.cycles.samples=2
    s.render.resolution_x,s.render.resolution_y,s.render.resolution_percentage=384,216,100
    for f in (25,42,60):
        s.frame_set(f)
        s.render.filepath=f'/tmp/ucrane-frame-{f}.png'
        bpy.ops.render.render(write_still=True)
print("PASS: registration, profiles, projection, control axes, curved half-metre steps, modal capture, review, shake and original keys")

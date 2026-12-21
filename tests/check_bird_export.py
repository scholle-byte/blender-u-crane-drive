"""Overhead continuity, independent Bird controls and a real two-take export."""
import bpy, math, tempfile, time
from pathlib import Path
from mathutils import Vector, Matrix
from bl_ext.user_default.u_crane import motion,rig,preview
s=bpy.context.scene
p=s.ucrane
p.profile='CHASE'
c=motion.Controls(p)
last=None
for i in range(-100,101):
    direction=Vector((i*.025,0,-2)).normalized()
    q=c.aim(direction)
    assert (q @ Vector((0,0,-1))-direction).length<1e-5
    if last:
        assert abs(last.dot(q))>.9998
    last=q
p.car=p.target=None
p.profile='BIRD'
start = Matrix.Rotation(math.pi/2, 4, 'X')
for key, axis, sign in [('lx',0,1), ('ly',1,1), ('l2',2,-1), ('r2',2,1)]:
    flight = motion.Bird(p,start,1)
    flight.advance(p,{key:1},.2,0)
    assert sign * flight.position[axis] > .01
    assert all(abs(flight.position[i]) < 1e-6 for i in range(3) if i != axis)
    assert abs(flight.pitch) < 1e-6 and abs(flight.yaw) < 1e-6
flight = motion.Bird(p,start,1)
flight.advance(p,{'rx':.5,'ry':.7},.3,0)
assert flight.position.length == 0 and flight.pitch > 0 and flight.yaw < 0
flight.edges({'triangle'})
assert flight.pitch == flight.roll == 0
angles = []
for hz in (25,60,144):
    arm = motion.Controls(p)
    for i in range(hz):
        arm.advance(p,{'lx':1,'ly':1},1/hz,0)
    angles.append(math.hypot(arm.swing,arm.lift))
assert max(angles)-min(angles) < 1e-8
assert max(angles) <= math.radians(p.arm_speed)
p.focal='25'
tmp=tempfile.TemporaryDirectory()
p.export_folder=tmp.name
takes=[]
for n in range(2):
    b=motion.Bird(p,Matrix.Translation((0,-4,2)),1)
    poses=[]
    for i in range(4+n):
        if i==2: b.edges({'circle','square'})
        b.advance(p,{'ly':.7,'ry':.8,'lx':.2,'r1':1,'r2':.3},1/25,0)
        poses.append(b.pose_at(None,i,1))
    assert poses[-1][0].z>2 and b.roll<0 and b.lens==35 and b.shake
    take=rig.Rig(s,None,2,.2)
    rig.commit(s,take,poses,n*10,'Bird Test')
    takes.append(take.cam)
    p.takes[p.index].queued=True
s.render.resolution_x,s.render.resolution_y=160,90
current=s.camera; old=(s.frame_start,s.frame_end,s.frame_current,s.render.engine)
assert bpy.ops.ucrane.export_mp4(mode='QUEUE')=={'FINISHED'}
while preview.JOB and preview.JOB['proc'].poll() is None: time.sleep(.1)
preview.poll()
print('EXPORT',p.export_status)
assert old==(s.frame_start,s.frame_end,s.frame_current,s.render.engine) and s.camera==current
files=sorted(Path(tmp.name).glob('*.mp4'))
assert len(files)==2
for i,path in enumerate(files):
    clip=bpy.data.movieclips.load(str(path))
    print(path.name,clip.frame_duration,clip.size[:])
    assert clip.frame_duration==4+i and clip.size[:]==(160,90)

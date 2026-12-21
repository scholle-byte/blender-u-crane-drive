"""Run in an unsaved process on the SUV scene. Also covers 0.1–0.5 take cleanup."""
import bpy
from mathutils import Vector
from math import radians
from bl_ext.user_default.u_crane import motion
s=bpy.context.scene
p=s.ucrane
p.arm_length,p.clearance,p.height=3.5,.35,1.3
answers=[]
for grade in (-.18,0,.18):
    class Plane:
        def support(self,point,reach):
            return point.x*grade+point.y*.04
    route=motion.Route()
    route.surface=Plane()
    route.grades=[grade]*3
    for x in (-20,0,20):
        route.append((Vector((x,0,x*grade)),Vector((x,2,x*grade+1)),Vector((1,0,0)),Vector((0,-1,0))))
    route.build_stations(1)
    c=motion.Controls(p)
    c.lift=radians(-75)
    for i in range(60):
        c.advance(p,{'ly':-1},1/60,0)
        low=c.pose_at(route,1,1)
    height=lambda q:q[0].z-route.surface.support(q[0],10)
    assert abs(height(low)-p.clearance)<.0001
    c.advance(p,{'ly':1},1/60,0)
    raised=c.pose_at(route,1,1)
    assert height(raised)>height(low) and (low[4]-raised[4]).length<1e-6
    c=motion.Controls(p)
    for i in range(20):
        c.advance(p,{'ly':.7,'lx':.4},1/60,0)
    loc,_,_,_,pivot=c.pose_at(route,1,1)
    up=Vector((-grade,-.04,1)).normalized()
    answers.append((loc-pivot).dot(up))
assert max(answers)-min(answers)<.0001, answers
print('Slope response',answers)
p.start,p.end=180,190
old_count=len(p.takes)
assert bpy.ops.ucrane.action(action='generate')=={'FINISHED'}
cam=s.camera; old_name=cam.name; col=cam.users_collection[0].name
assert bpy.ops.ucrane.remove_take()=={'FINISHED'}
assert len(p.takes)==old_count and old_name not in bpy.data.objects and col not in bpy.data.collections and s.camera
p.index=0
old=p.takes[0].cam
names={o.name for o in old.users_collection[0].objects}
assert bpy.ops.ucrane.remove_take()=={'FINISHED'}
assert not names.intersection(s.objects.keys()) and len(p.takes)==old_count-1
assert p.car and p.road and p.target
print('PASS selected new and legacy rig removal, replacement camera and preserved scene objects')

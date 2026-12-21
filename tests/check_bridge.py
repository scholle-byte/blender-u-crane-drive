"""Run against the Atlanterhavsveien SUV scene in a disposable Blender process."""
import bpy
from bl_ext.user_default.u_crane import motion, rig
s = bpy.context.scene
p = s.ucrane
for key,name in [('car','SUV | Animated on road'),('target','U-CRANE | Tracking Target (SUV)'),('road','Fv64 carriageway | OSM way geometry')]:
    obj=s.objects[name]
    bpy.context.view_layer.objects.active=obj
    obj.select_set(True)
    assert bpy.ops.ucrane.action(action=key)=={'FINISHED'} and getattr(p,key)==obj
p.start,p.end=180,380
p.height=.18
p.clearance=.35
rows=motion.sample(bpy.context,p)
for mode in ('CHASE','PUSH'):
    p.profile=mode
    c=motion.Controls(p)
    poses=[]
    valid=0
    lowest=100
    p.side=2.5
    c=motion.Controls(p)
    fps=s.render.fps/s.render.fps_base
    held_speed=None
    for i,row in enumerate(rows):
        pedal='r2' if mode=='CHASE' else 'l2'
        state={pedal:float(i<105),'lx':.3,'ly':-.8}
        step=rows.follow_stations[max(1,i)]-rows.follow_stations[max(0,i-1)]
        last_offset=c.travel_offset
        c.drive(state,1/fps,step,fps)
        if i==104:
            held_speed=c.vehicle_speed
        if i>=105:
            assert c.vehicle_speed==held_speed
            assert abs(step+c.travel_offset-last_offset-held_speed/fps)<1e-6
        c.advance(p,state,1/fps,i/200)
        if i%10==0:
            previous=c.lens
            c.edges({'circle'})
            assert c.lens==motion.LENSES[(motion.LENSES.index(previous)+1)%9]
        pose=c.pose_at(rows,i,1)
        station=rows.follow_stations[i]+(c.distance+c.arm_length)*__import__('math').cos(c.theta)+c.travel_offset
        base,fw,right=rows.at(station,1)
        assert abs((pose[4]-base).dot(right)-p.side)<.001
        assert abs((pose[0]-pose[4]).length-c.arm_length)<.0001
        floor=rows.surface.support(pose[0],10)
        if floor is not None:
            valid+=1
            lowest=min(lowest,pose[0].z-floor)
        poses.append(pose)
    assert valid and lowest>=.3499 and c.shot!=mode,(valid,lowest,c.shot,mode,c.longitudinal)
    take=rig.Rig(s,None,3,.2)
    rig.commit(s,take,poses,p.start,'Test')
    for f,pose in enumerate(poses,p.start):
        s.frame_set(f)
        assert s.camera.data.sensor_width==36 and s.camera.data.lens==pose[3]
    print('BRIDGE',mode,'ground hits',valid,'of',len(rows),'minimum',lowest,'lens switch/reverse OK')

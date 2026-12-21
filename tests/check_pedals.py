"""Continuous pedal travel, integration invariance and a short tap inside one frame."""
import bpy
from bl_ext.user_default.u_crane import motion
p=bpy.context.scene.ucrane
p.acceleration,p.braking,p.trigger_dead,p.pedal_curve=2.4,2.6,.01,.45
for key,sign in [('r2',1),('l2',-1)]:
    changes=[]
    for raw in (0,p.trigger_dead,.02,.1,.25,.5,.75,1):
        outcomes=[]
        for hz in (25,60,144):
            c=motion.Controls(p)
            for _ in range(hz):
                c.drive({key:raw},1/hz,.4,25)
            speed=c.vehicle_speed
            c.drive({},.25,.4,25)
            assert c.vehicle_speed==speed
            outcomes.append((speed,c.travel_offset))
        for a,b in zip(outcomes,outcomes[1:]):
            assert max(abs(x-y) for x,y in zip(a,b))<1e-8
        changes.append(sign*(outcomes[0][0]-10)*3.6)
    assert changes[:2]==[0,0] and all(a<b for a,b in zip(changes[1:],changes[2:]))
    print(key,'km/h after one second', [round(v,3) for v in changes])

import bpy
from uuid import uuid4
from math import tau, radians
from .motion import Controls, angle


RECIPE = ("profile","start","end","distance","side","height","shake","freq","strength",
          "focal","arm_length","acceleration","braking","pedal_curve","trigger_dead","clearance","offset",
          "mount_axis","mount_preset","mount_distance","mount_offset")


class Rig:
    def __init__(self, scene, source, freq, strength):
        self.source = source
        self.collection = bpy.data.collections.new("U-Crane Take")
        self.collection["ucrane_id"] = uuid4().hex
        scene.collection.children.link(self.collection)
        self.pivot = self.object("Kranfuß")
        self.root = self.object("Armspitze")
        self.root.parent = self.pivot
        self.head = self.object("Gimbal")
        self.head.parent = self.root
        self.head.rotation_mode = 'QUATERNION'
        data = source.data.copy() if source else bpy.data.cameras.new("U-Crane Lens")
        if source:
            data.animation_data_clear()
        else:
            data.lens = 35
        data.type = "PERSP"
        data.sensor_fit = "HORIZONTAL"
        data.sensor_width, data.sensor_height = 36., 24.
        self.cam = self.object("Shake Camera", data)
        self.cam.parent = self.head
        self.cam["Shake"] = False
        self.cam["Hz"] = freq
        self.cam["Degrees"] = strength
        fps = scene.render.fps / scene.render.fps_base
        for axis, ratio in enumerate((1.0, .73, .47)):
            drv = self.cam.driver_add("rotation_euler", axis).driver
            for name, prop in (("gate","Shake"), ("hz","Hz"), ("amp","Degrees")):
                var = drv.variables.new()
                var.name = name
                var.targets[0].id = self.cam
                var.targets[0].data_path = f'["{prop}"]'
            drv.expression = f'gate*amp*{radians(1):.12g}*sin(frame*hz*{tau*ratio/fps:.12g}+{axis})'
        self.previous = None
        self.mounted = False

    def attach(self, car):
        # Follow subframes and later edits to the car without scaling the standoff.
        self.mounted = True
        self.cam.data.clip_start = min(.01 / bpy.context.scene.unit_settings.scale_length,
                                       self.cam.data.clip_start)
        for kind in ('COPY_LOCATION', 'COPY_ROTATION'):
            constraint = self.pivot.constraints.new(kind)
            constraint.target = car
            constraint.owner_space = constraint.target_space = 'WORLD'


    def object(self, role, data=None):
        obj = bpy.data.objects.new(self.collection.name + " " + role, data)
        obj["ucrane_id"] = self.collection["ucrane_id"]
        self.collection.objects.link(obj)
        if data is None:
            obj.empty_display_size = .25
        return obj

    def apply(self, pose, frame=None):
        loc, q, shake, lens, pivot = pose
        self.cam.data.lens = lens
        q = q.copy()
        if self.previous is not None:
            q.make_compatible(self.previous)
        self.pivot.location = pivot
        self.root.location = loc-pivot
        self.head.rotation_quaternion = q
        self.cam["Shake"] = shake
        self.cam.update_tag()
        if frame is not None:
            if not self.mounted:
                self.pivot.keyframe_insert(data_path="location",frame=frame)
                self.root.keyframe_insert(data_path="location", frame=frame)
            self.head.keyframe_insert(data_path="rotation_quaternion", frame=frame)
            if self.previous is None or shake != self.last_shake:
                self.cam.keyframe_insert(data_path='["Shake"]', frame=frame)
            if self.previous is None or lens != self.last_lens:
                self.cam.data.keyframe_insert(data_path="lens",frame=frame)
            self.last_lens = lens
            self.last_shake = shake
            self.previous = q

    def discard(self):
        data = self.cam.data
        for obj in (self.cam, self.head, self.root, self.pivot):
            bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.collections.remove(self.collection)
        if data.users == 0:
            bpy.data.cameras.remove(data)


def commit(scene, rig, poses, start, label):
    for f, pose in enumerate(poses, start):
        rig.apply(pose, f)
    if not rig.mounted and (poses[0][0]-poses[0][4]).length > 1e-5:
        lock = rig.root.constraints.new("LIMIT_DISTANCE")
        lock.name = "Starre Armlänge"
        lock.target = rig.pivot
        lock.limit_mode = "LIMITDIST_ONSURFACE"
        lock.distance = (poses[0][0]-poses[0][4]).length
    for obj in (rig.pivot, rig.root, rig.head, rig.cam, rig.cam.data):
        ad = obj.animation_data
        if not ad or not ad.action:
            continue
        bag = ad.action.layers[0].strips[0].channelbag(ad.action_slot)
        for curve in bag.fcurves:
            for k in curve.keyframe_points:
                k.interpolation = 'CONSTANT' if obj in (rig.cam,rig.cam.data) else 'LINEAR'
    p = scene.ucrane
    numbers = [int(n) for t in p.takes if (n:=t.name.split(" · ",1)[0]).isdigit()]
    number = max(numbers,default=0)+1
    item = p.takes.add()
    item.name = f"{number:02d} · {label}"
    item.cam = rig.cam
    item.car, item.target, item.source = p.car, p.target, rig.source
    item.road = p.road
    for key in RECIPE:
        rig.collection[key] = tuple(getattr(p,key)) if key in ("offset","mount_offset") else getattr(p,key)
    item.start = start
    item.end = start + len(poses)-1
    p.index = len(p.takes)-1
    scene.camera = rig.cam
    scene.frame_set(start)
    p.status = "Take gespeichert · " + item.name


def generated(route, p, scale):
    state = Controls(p)
    poses = []
    for i, row in enumerate(route):
        state.theta = angle(state.mode, i/(len(route)-1))
        poses.append(state.pose_at(route,i,scale))
    return poses


def remove_take(ctx):
    """Remove only this take's owned hierarchy, including pre-0.6 rigs."""
    scene = ctx.scene
    p = scene.ucrane
    index = p.index
    if not 0 <= index < len(p.takes):
        raise ValueError("Bitte einen Take auswählen.")
    item = p.takes[index]
    cam = item.cam
    label = item.name
    if cam:
        cols = [c for c in cam.users_collection if 'profile' in c and c in list(scene.collection.children)]
        if len(cols) != 1:
            raise ValueError("Die zugehörige Take-Collection ist nicht eindeutig.")
        col = cols[0]
        head = cam.parent
        tip = head.parent if head else None
        if not tip or not head or cam.type != 'CAMERA':
            raise ValueError("Das Take-Rig wurde umgebaut. Bitte im Outliner prüfen.")
        nodes = [cam,head,tip]
        if tip.parent:
            nodes.append(tip.parent)
        roles = ['Shake Camera','Gimbal','Crane'] if len(nodes)==3 else ['Shake Camera','Gimbal','Armspitze','Kranfuß']
        for obj, role in zip(nodes,roles):
            tagged = col.get('ucrane_id') and obj.get('ucrane_id') == col['ucrane_id']
            legacy = not col.get('ucrane_id') and obj.name == col.name+' '+role
            if (not (tagged or legacy) or list(obj.users_collection)!=[col]
                    or list(obj.users_scene)!=[scene] or any(child not in nodes for child in obj.children)):
                raise ValueError("Dieses Rig wird geteilt oder enthält fremde Objekte.")
        if any(m.camera==cam for sc in bpy.data.scenes for m in sc.timeline_markers):
            raise ValueError("Ein Kameramarker verwendet diesen Take. Bitte zuerst umstellen.")
        if any(t.cam==cam for j,t in enumerate(p.takes) if j!=index):
            raise ValueError("Ein zweiter Take verwendet dieselbe Kamera.")
        other = [t.cam for j,t in enumerate(p.takes) if j!=index and t.cam and t.cam.name in scene.objects]
        fallback = other[min(index,len(other)-1)] if other else None
        source = item.source if item.source and item.source!=cam and item.source.name in scene.objects else None
        fallback = fallback or source or next((o for o in scene.objects if o.type=='CAMERA' and o!=cam),None)
        if scene.camera == cam:
            scene.camera = fallback
        for screen in bpy.data.screens:
            for area in screen.areas:
                for space in area.spaces:
                    if space.type=='VIEW_3D' and space.camera==cam:
                        space.camera=fallback
        for t in p.takes:
            if t.source==cam:
                t.source=source
        if p.source==cam:
            p.source=source
        data=cam.data
        actions={o.animation_data.action for o in [*nodes,data] if o.animation_data and o.animation_data.action}
        for obj in nodes:
            bpy.data.objects.remove(obj,do_unlink=True)
        if data.users==0:
            bpy.data.cameras.remove(data)
        for act in actions:
            if act.users==0:
                bpy.data.actions.remove(act)
        if not col.objects and not col.children:
            bpy.data.collections.remove(col)
    p.takes.remove(index)
    p.index=max(0,min(index,len(p.takes)-1))
    p.status="Take gelöscht · "+label

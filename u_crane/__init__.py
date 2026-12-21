import time
import bpy
from bpy.props import (BoolProperty, CollectionProperty, EnumProperty, FloatProperty,
                       FloatVectorProperty, IntProperty, PointerProperty, StringProperty)
from bpy.types import Operator, Panel, PropertyGroup, Object
from . import gamepad, motion, rig, preview, hardmount, live

ACTIVE = None
PROFILES = [(x, y, '') for x,y in [('CHASE','Chase'),('PUSH','Push'),('COUNTER','Counter Move'),('SIDE','Side'),('BIRD','Bird'),('HARDMOUNT','Hardmount')]]
MAP = ('Rechter Stick · Pan / Tilt', 'Linker Stick · Arm schwenken / heben',
       'Kreis · nächste Vollformat-Brennweite',
       '↑ / ↓ · Chase / Push', '← / → · Seite um 50 cm',
       'X · Aufnahme starten / speichern', 'Quadrat · Shake an / aus',
       'Dreieck · Gimbal zentrieren', 'Esc · beenden, Teilaufnahme sichern')


class UCTake(PropertyGroup):
    queued: BoolProperty(name="Für Renderwarteschlange markieren")
    road: PointerProperty(type=Object)
    car: PointerProperty(type=Object)
    target: PointerProperty(type=Object)
    source: PointerProperty(type=Object)
    cam: PointerProperty(type=Object)
    start: IntProperty()
    end: IntProperty()


def framing_changed(p, ctx):
    if not ACTIVE and p.profile == 'HARDMOUNT' and p.car:
        live.schedule(ctx)


def refresh_view(p, ctx):
    if not ACTIVE and (live.current or live.pending):
        live.schedule(ctx)


def preset_changed(p, ctx):
    hardmount.preset_distance(p, ctx)
    framing_changed(p, ctx)


class UCSettings(PropertyGroup):
    mount_preset: EnumProperty(name="Montage", update=preset_changed,
                               items=[(key, row[0], "") for key, row in hardmount.PRESETS.items()])
    mount_axis: EnumProperty(update=framing_changed, name="Fahrzeugfront", items=[(key, key if key.startswith('-') else '+' + key, '') for key in hardmount.AXES])
    mount_distance: FloatProperty(update=framing_changed, name="Abstand (m)", default=.45, min=0, max=50, precision=3,
                                  description="Von der Fahrzeughülle nach außen. Links hoch oder runter vor X")
    mount_offset: FloatVectorProperty(update=framing_changed, name="Feinversatz (m)", size=3, precision=3,
                                      description="Positiv nach vorn, rechts und oben")
    bird_speed: FloatProperty(name="Flugtempo (m/s)",default=6,min=.1,max=500)
    bird_kmh: FloatProperty(name="Flugtempo (km/h)", min=.36, max=1800, precision=1,
                            get=lambda p: p.bird_speed * 3.6,
                            set=lambda p, value: setattr(p, 'bird_speed', value / 3.6))
    bird_climb: FloatProperty(name="Steigen / Sinken (m/s)", default=3, min=.1, max=50)
    bird_damping: FloatProperty(name="Flug-Dämpfung (s)", default=.14, min=0, max=2)
    export_status: StringProperty(options={'SKIP_SAVE'})
    export_folder: StringProperty(name="MP4-Zielordner",subtype="DIR_PATH",default="//U-Crane-Previews")
    road: PointerProperty(name="Fahrbahn-Mesh",type=Object,poll=lambda s,o:o.type=='MESH')
    clearance: FloatProperty(name="Mindesthöhe über Asphalt (m)",default=.35,min=.05,max=5)
    focal: EnumProperty(update=refresh_view, name="Startbrennweite (Vollformat)",items=[(str(n),f"{n} mm","") for n in motion.LENSES],default="35")
    acceleration: FloatProperty(name="Vollgas (m/s²)",default=2.4,min=.1,max=20)
    braking: FloatProperty(name="Vollbremsung (m/s²)",default=2.6,min=.1,max=20)
    trigger_dead: FloatProperty(name="Pedal-Totzone",subtype='FACTOR',default=.01,min=0,max=.25)
    pedal_curve: FloatProperty(name="Feindosierung",subtype='FACTOR',default=.45,min=0,max=1)
    arm_damping: FloatProperty(name="Arm-Anlauf / Auslauf (s)",default=.12,min=.005,max=2)
    car: PointerProperty(update=refresh_view, name="Animiertes Auto", type=Object)
    target: PointerProperty(name="Tracking-Punkt", type=Object)
    offset: FloatVectorProperty(name="Ziel lokal", subtype='TRANSLATION', size=3)
    source: PointerProperty(update=refresh_view, name="Kamera als Vorlage", type=Object, poll=lambda s,o:o.type=='CAMERA')
    start: IntProperty(update=refresh_view, name="Start", default=1)
    end: IntProperty(update=refresh_view, name="Ende", default=100)
    profile: EnumProperty(update=refresh_view, name="Profil", items=PROFILES)
    distance: FloatProperty(name="Abstand (m)", default=8, min=.5)
    side: FloatProperty(name="Seite (m)", default=0)
    height: FloatProperty(name="Höhe (m)", default=1.5)
    arm_length: FloatProperty(name='Armlänge (m)', default=3.5,min=.25,max=15)
    arm_speed: FloatProperty(name='Armtempo (°/s)', default=42,min=1,max=180)
    dead: FloatProperty(name="Dead Zone", default=.10, min=0, max=.9)
    curve: FloatProperty(name="Reaktionskurve", default=1.4, min=.25, max=4)
    damping: FloatProperty(name="Dämpfung (s)", default=.08, min=0, max=2)
    pan_speed: FloatProperty(name="Pan (°/s)",default=65,min=1)
    tilt_speed: FloatProperty(name="Tilt (°/s)",default=50,min=1)
    roll_speed: FloatProperty(name="Roll (°/s)",default=35,min=1)
    shake: BoolProperty(update=refresh_view, name="Shake bei Start")
    freq: FloatProperty(name="Shake (Hz)",default=3,min=.1,max=30)
    strength: FloatProperty(name="Shake (°)",default=.35,min=0,max=10)
    details: BoolProperty(name="Einstellungen anzeigen")
    mapping: BoolProperty(name="Controller-Belegung")
    status: StringProperty(default="Bereit für Setup",options={'SKIP_SAVE'})
    takes: CollectionProperty(type=UCTake)
    index: IntProperty(min=0)


for key in ('lx','ly','rx','ry'):
    UCSettings.__annotations__['invert_'+key] = BoolProperty(name=key.upper()+" umkehren")


def lens_source(scene):
    selected = scene.ucrane.source
    if selected:
        return selected
    active = scene.camera
    return active if active and active.data.type == 'PERSP' else None


def view_camera(ctx):
    if ctx.area and ctx.area.type == 'VIEW_3D':
        space = ctx.area.spaces.active
        space.use_local_camera = True
        space.camera = ctx.scene.camera
        space.region_3d.view_camera_offset = (0,0)
        space.region_3d.view_camera_zoom = 0
        space.region_3d.view_perspective = 'CAMERA'
        ctx.area.tag_redraw()


class UCAction(Operator):
    bl_idname = 'ucrane.action'
    bl_label = "U-Crane"
    bl_options = {'UNDO'}
    action: StringProperty()
    speed: IntProperty()

    def execute(self, ctx):
        s = ctx.scene
        p = s.ucrane
        if ACTIVE:
            return {'CANCELLED'}
        new = None
        try:
            if self.action == 'bird_speed':
                p.bird_kmh = self.speed
                return {'FINISHED'}
            if self.action == 'live':
                if live.current:
                    live.stop()
                else:
                    live.show(ctx)
                return {'FINISHED'}
            if self.action not in ('car', 'target', 'road', 'range'):
                live.stop()
            if self.action in ('car','target','road'):
                obj = ctx.active_object
                if not obj or not obj.select_get():
                    raise ValueError("Zuerst ein Objekt im Viewport oder Outliner auswählen.")
                if self.action == 'road' and obj.type != 'MESH':
                    raise ValueError("Für die Fahrbahn ein Mesh auswählen.")
                if self.action == 'car' and p.car != obj:
                    p.target = None
                setattr(p,self.action,obj)
                return {'FINISHED'}
            if self.action == 'camera':
                if not s.camera:
                    raise ValueError('Zuerst einen Take erzeugen.')
                view_camera(ctx)
                return {'FINISHED'}
            if self.action == 'range':
                p.start, p.end = s.frame_start,s.frame_end
                return {'FINISHED'}
            mount_car = None
            if self.action == 'generate' and p.profile == 'HARDMOUNT':
                control = hardmount.Hardmount(ctx, p)
                mount_car = p.car
                pose = control.pose_at(None, 0, s.unit_settings.scale_length)
                poses = [pose] * (p.end - p.start + 1)
                start, label = p.start, 'Hardmount · ' + control.label
                cam = lens_source(s)
            elif self.action == 'generate':
                rows = motion.sample(ctx,p)
                poses = rig.generated(rows,p,s.unit_settings.scale_length)
                start,label = p.start,p.profile.title()
                cam = lens_source(s)
            else:
                if p.index >= len(p.takes):
                    raise ValueError("Zuerst einen Take wählen.")
                item = p.takes[p.index]
                cam = item.cam
                if not cam or cam.name not in ctx.view_layer.objects or not cam.parent or not cam.parent.parent:
                    raise ValueError("Take-Rig fehlt oder wurde umgebaut.")
                if self.action == 'settings':
                    cfg = next((c for c in cam.users_collection if 'profile' in c), None)
                    if cfg is None:
                        raise ValueError('Profilparameter fehlen am Take.')
                    for key in rig.RECIPE:
                        if key in cfg:
                            setattr(p,key,cfg[key])
                    p.road = item.road
                    p.car,p.target,p.source = item.car,item.target,item.source
                    return {'FINISHED'}
                if self.action in ('view','play','keys'):
                    s.camera = cam
                    view_camera(ctx)
                    if self.action == 'play':
                        s.frame_preview_start, s.frame_preview_end = item.start,item.end
                        s.use_preview_range = True
                        s.frame_set(item.start)
                        bpy.ops.screen.animation_play()
                    if self.action == 'keys':
                        bpy.ops.object.select_all(action='DESELECT')
                        for obj in (cam,cam.parent,cam.parent.parent):
                            obj.select_set(True)
                        ctx.view_layer.objects.active = cam.parent
                    return {'FINISHED'}
                start,label = item.start,item.name+" weich"
                source_cfg = next((col for col in cam.users_collection if "profile" in col), None)
                if source_cfg and source_cfg['profile'] == 'HARDMOUNT':
                    mount_car = item.car
                    if not mount_car:
                        raise ValueError('Das Fahrzeug dieses Hardmount-Takes fehlt.')
                old,sub = s.frame_current,s.frame_subframe
                samples = []
                try:
                    for f in range(start,item.end+1):
                        s.frame_set(f)
                        tip = cam.parent.parent
                        pos = tip.matrix_world.translation.copy()
                        pivot = tip.parent.matrix_world.translation.copy() if tip.parent else pos.copy()
                        if mount_car:
                            pos = tip.location.copy()
                            pivot.zero()
                        samples.append((pos,cam.parent.rotation_quaternion.copy(),bool(cam["Shake"]),cam.data.lens,pivot))
                finally:
                    s.frame_set(old,subframe=sub)
                poses = samples.copy()
                road = item.road or p.road
                surface = motion.Surface(road,ctx.evaluated_depsgraph_get()) if road and not mount_car else None
                for i in range(1,len(samples)-1):
                    a,b,c = samples[i-1:i+2]
                    loc = (a[0]+2*b[0]+c[0])/4
                    pivot = b[4]
                    length = (b[0]-pivot).length
                    if length > 1e-5:
                        loc = pivot+(loc-pivot).normalized()*length
                    floor = surface.support(loc,10/s.unit_settings.scale_length) if surface else None
                    if floor is not None:
                        if loc.z < floor+p.clearance/s.unit_settings.scale_length:
                            loc = b[0].copy() if length else loc
                            if not length:
                                loc.z = floor+p.clearance/s.unit_settings.scale_length
                    poses[i] = (loc,b[1].slerp(a[1].slerp(c[1],.5),.5),b[2],b[3],pivot if length else loc.copy())
            new = rig.Rig(s,cam,cam.get("Hz",p.freq) if self.action=='smooth' else p.freq,
                          cam.get("Degrees",p.strength) if self.action=='smooth' else p.strength)
            if mount_car:
                new.attach(mount_car)
            rig.commit(s,new,poses,start,label)
            if self.action == "smooth":
                result = p.takes[p.index]
                result.road = road
                result.car,result.target,result.source = item.car,item.target,item.source
                if source_cfg:
                    for key in source_cfg.keys():
                        if key != "ucrane_id":
                            new.collection[key] = source_cfg[key]
            view_camera(ctx)
            return {'FINISHED'}
        except Exception as exc:
            if new:
                new.discard()
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}


class UCRemove(Operator):
    bl_idname = 'ucrane.remove_take'
    bl_label = 'Ausgewählten Take samt Rig löschen'
    bl_options = {'UNDO'}

    @classmethod
    def poll(cls,ctx):
        return ACTIVE is None and bool(ctx.scene.ucrane.takes)

    def execute(self,ctx):
        try:
            live.stop()
            rig.remove_take(ctx)
        except ValueError as exc:
            self.report({'WARNING'},str(exc))
            return {'CANCELLED'}
        return {'FINISHED'}


class UCDrive(Operator):
    bl_idname = 'ucrane.drive'
    bl_label = "Controller starten"
    diagnostic: BoolProperty()
    timer = None
    recording = False
    crane = None

    def invoke(self, ctx, event):
        global ACTIVE
        if ACTIVE or ctx.screen.is_animation_playing:
            self.report({'WARNING'},"Wiedergabe oder aktiven Modus zuerst beenden.")
            return {'CANCELLED'}
        live.stop()
        self.scene = ctx.scene
        self.wm = ctx.window_manager
        p = self.scene.ucrane
        self.old = (self.scene.camera,self.scene.frame_current,self.scene.frame_subframe)
        self.space = ctx.area.spaces.active
        self.old_view = (self.space.region_3d.view_perspective,self.space.camera,self.space.use_local_camera,tuple(self.space.region_3d.view_camera_offset),self.space.region_3d.view_camera_zoom)
        self.samples = []
        try:
            self.pad = gamepad.Pad()
            state,self.connection = self.pad.poll()
            self.state = state or {}
            self.held = gamepad.pressed(self.state)
            if not self.diagnostic:
                if state is None:
                    raise ValueError(self.connection+" · per USB oder Bluetooth verbinden.")
                if p.end<=p.start:
                    raise ValueError("Das Ende muss nach dem Start liegen.")
                if p.profile == 'HARDMOUNT':
                    self.control = hardmount.Hardmount(ctx, p)
                    self.route = range(p.end - p.start + 1)
                elif p.profile=='BIRD':
                    self.route=range(p.end-p.start+1)
                    self.scene.frame_set(p.start)
                    camera=p.source or self.scene.camera
                    matrix=camera.matrix_world.copy() if camera else self.space.region_3d.view_matrix.inverted()
                    self.control=motion.Bird(p,matrix,self.scene.unit_settings.scale_length)
                else:
                    self.route=motion.sample(ctx,p)
                    self.control=motion.Controls(p)
                self.crane = rig.Rig(self.scene,lens_source(self.scene),p.freq,p.strength)
                self.scene.frame_set(p.start)
                if p.profile == 'HARDMOUNT':
                    self.crane.attach(p.car)
                self.scene.camera = self.crane.cam
                self.crane.apply(self.pose(0))
                view_camera(ctx)
            self.last = time.monotonic()
            self.timer = self.wm.event_timer_add(1/60,window=ctx.window)
            self.wm.modal_handler_add(self)
            ACTIVE = self
            if not self.diagnostic:
                p.status = "Bereit · X startet die Fahrt"
            return {'RUNNING_MODAL'}
        except Exception as exc:
            self.finish(False,str(exc))
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

    def pose(self, index):
        return self.control.pose_at(self.route,index,self.scene.unit_settings.scale_length)

    def finish(self, save, message):
        global ACTIVE
        if self.timer:
            self.wm.event_timer_remove(self.timer)
            self.timer = None
        ACTIVE = None
        s = self.scene
        p = s.ucrane
        try:
            if self.crane and save and self.samples:
                label = self.control.shot.title() + " Drive"
                if self.control.mode == 'HARDMOUNT':
                    label = 'Hardmount · ' + self.control.label
                rig.commit(s,self.crane,self.samples,p.start,label)
                self.crane = None
                if message:
                    p.status += " · "+message
            elif not self.diagnostic:
                p.status = message or "Bereit"
        finally:
            if self.crane:
                s.camera = self.old[0]
                s.frame_set(self.old[1],subframe=self.old[2])
                rv = self.space.region_3d
                rv.view_perspective,self.space.camera,self.space.use_local_camera,rv.view_camera_offset,rv.view_camera_zoom = self.old_view
                self.crane.discard()
                self.crane = None
        return {'FINISHED'}

    def cancel(self,ctx):
        if ACTIVE == self:
            self.finish(True,"Beendet")

    def modal(self,ctx,event):
        if ACTIVE != self:
            return {'CANCELLED'}
        try:
            if event.type in ('ESC','WINDOW_DEACTIVATE') or ctx.scene != self.scene:
                return self.finish(True,"Beendet")
            if event.type in ('UP_ARROW','DOWN_ARROW','LEFT_ARROW','RIGHT_ARROW') and not self.diagnostic:
                direction = event.type.split('_')[0].lower()
                if event.value == 'PRESS' and not event.is_repeat:
                    self.control.edges({direction})
                return {'RUNNING_MODAL'}
            if event.type != 'TIMER':
                return {'PASS_THROUGH'} if self.diagnostic else {'RUNNING_MODAL'}
            state,self.connection = self.pad.poll()
            self.state = state or {}
            if ctx.area:
                ctx.area.tag_redraw()
            if self.diagnostic:
                return {'PASS_THROUGH'}
            if state is None:
                return self.finish(True,self.connection)
            now = time.monotonic()
            dt,self.last = now-self.last,now
            keys = gamepad.pressed(state)
            edges = keys-self.held
            self.held = keys
            p = self.scene.ucrane
            if self.control.mode!='BIRD' and (not p.car or p.car.name not in ctx.view_layer.objects):
                return self.finish(True,"Auto fehlt im View Layer")
            fps = self.scene.render.fps/self.scene.render.fps_base
            # Advance missed timeline frames using the last known input.
            if self.recording:
                end_time = min((now-self.started)*fps,len(self.route)-1)
                before = len(self.samples)
                while self.input_frame < end_time:
                    i = len(self.samples)
                    stop = min(end_time,i)
                    step = motion.route_step(self.route,i)
                    elapsed = (stop - self.input_frame) / fps
                    self.control.drive(self.previous_input, elapsed, step, fps)
                    self.control.advance(p, self.previous_input, elapsed, stop / (len(self.route) - 1))
                    self.input_frame = stop
                    if stop == i:
                        self.samples.append(self.pose(i))
                count = len(self.samples)-before
                if count:
                    self.skipped += count-1
                    self.scene.frame_set(p.start+len(self.samples)-1)
                    self.crane.apply(self.samples[-1])
                if 'x' in edges or len(self.samples) == len(self.route):
                    return self.finish(True,f"Vorschau: {self.skipped} Frames übersprungen")
            self.control.edges(edges)
            if not self.recording:
                if self.control.mode == 'HARDMOUNT':
                    self.control.adjust(p, state, min(dt, .25))
                step = motion.route_step(self.route,1)
                self.control.drive(state,min(dt,.25),step,fps)
                self.control.advance(p,state,min(dt,.25),0)
                self.crane.apply(self.pose(0))
                if 'x' in edges:
                    self.input_frame = 0.
                    self.skipped = 0
                    self.started = now
                    self.recording = True
                    self.samples.append(self.pose(0))
                    p.status = "AUFNAHME · X oder Esc speichert"
            self.previous_input = state
            return {'RUNNING_MODAL'}
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return self.finish(bool(self.crane and self.samples),"Drive beendet · "+str(exc))


class UCPanel(Panel):
    bl_idname = 'VIEW3D_PT_ucrane'
    bl_label = 'U-Crane'
    bl_category = 'U-Crane'
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'

    def draw(self,ctx):
        ui,p = self.layout,ctx.scene.ucrane
        def button(layout,action,label):
            layout.operator('ucrane.action',text=label).action = action
        setup = ui.box()
        setup.enabled = ACTIVE is None
        setup.label(text="Setup")
        mounted = p.profile == 'HARDMOUNT'
        if not mounted and p.target and p.target.type == 'CURVE' and p.target != p.car:
            setup.label(text='Ziel ist der Kurvenursprung.',icon='INFO')
            setup.label(text='Für Fahrzeugtracking einen Punkt am Auto wählen.')
        for key in (('car',) if mounted else ('car','target','road')):
            setup.prop(p,key)
            button(setup,key,{'car':'Auswahl als Fahrzeug','target':'Auswahl als Tracking-Ziel','road':'Auswahl als Fahrbahn'}[key])
        if not mounted:
            setup.prop(p,'offset')
        setup.prop(p,'source')
        row = setup.row(align=True)
        row.prop(p,'start')
        row.prop(p,'end')
        button(setup,'range','Zeitraum der Szene übernehmen')
        drive = ui.box()
        drive.label(text="Drive")
        drive.label(text="Eingabediagnose · Esc beendet" if ACTIVE and ACTIVE.diagnostic else p.status)
        if ACTIVE:
            drive.label(text=ACTIVE.connection)
            if not ACTIVE.diagnostic and ACTIVE.control.mode=="BIRD":
                drive.label(text=f"Bird · {ACTIVE.control.lens} mm · {3.6*ACTIVE.control.vehicle_speed:.1f} km/h")
                drive.label(text=f"↑ / ↓ Flugtempo · {3.6*ACTIVE.control.speed_limit:.1f} km/h")
            elif not ACTIVE.diagnostic and ACTIVE.control.mode == 'HARDMOUNT':
                drive.label(text=ACTIVE.control.label)
                drive.label(text=f"Abstand {ACTIVE.control.distance:.3f} m · {ACTIVE.control.lens} mm")
            elif not ACTIVE.diagnostic:
                drive.label(text=ACTIVE.control.shot.title()+f" · Seite {ACTIVE.control.side:.2f} m")
                drive.label(text=f"R2 Gas {ACTIVE.state.get('r2',0):.0%} · L2 Bremse {ACTIVE.state.get('l2',0):.0%}")
                drive.label(text=f"Pedalwirkung {ACTIVE.control.command:+.2f} m/s²")
                if ACTIVE.recording:
                    drive.label(text=f"Vorschau übersprungen: {ACTIVE.skipped} Frames")
                drive.label(text=f"Kamerawagen {3.6*ACTIVE.control.vehicle_speed:.1f} km/h")
                drive.label(text=f"{ACTIVE.control.lens} mm · Abstand {abs(ACTIVE.control.longitudinal):.1f} m · Shake "+("an" if ACTIVE.control.shake else "aus"))
            else:
                for key in gamepad.AXES:
                    drive.label(text=f"{key.upper()}   {ACTIVE.state.get(key,0):+.3f}")
                drive.label(text="Gedrückt: "+' '.join(sorted(gamepad.pressed(ACTIVE.state))))
        else:
            drive.operator('ucrane.drive',text="Verbindung & Eingaben prüfen").diagnostic = True
        controls = drive.column()
        controls.enabled = not ACTIVE
        for key in (('profile','focal','shake') if mounted or p.profile=='BIRD' else ('profile','focal','distance','height','side','shake')):
            controls.prop(p,key)
        button(controls,'camera','Aktive Kamera öffnen')
        if mounted:
            controls.operator('ucrane.action', text='Live-Vorschau beenden' if live.current else 'Live-Vorschau',
                              icon='CAMERA_DATA', depress=bool(live.current)).action = 'live'
            for key in ('mount_preset', 'mount_axis', 'mount_distance'):
                controls.prop(p, key)
            for i, label in enumerate(('Vor / zurück (m)', 'Rechts / links (m)', 'Hoch / runter (m)')):
                controls.prop(p, 'mount_offset', index=i, text=label)
            controls.label(text='Vor X · links hoch / runter für Abstand')
            controls.label(text='Rechts Pan / Tilt · L1/R1 Roll')
            button(controls,'generate','Hardmount als Take anlegen')
        elif p.profile=='BIRD':
            controls.prop(p,'bird_kmh')
            for speeds in ((10, 50, 100), (160, 250, 360), (720, 1000, 1800)):
                row = controls.row(align=True)
                for speed in speeds:
                    op = row.operator('ucrane.action', text=str(speed), depress=abs(p.bird_kmh-speed)<.01)
                    op.action = 'bird_speed'
                    op.speed = speed
            controls.label(text='↑ / ↓ Tempo im Flug wechseln')
            controls.prop(p,'bird_climb')
            controls.prop(p,'bird_damping')
            controls.label(text='Links fliegen · Rechts Pan / Tilt')
            controls.label(text='L2 sinken · R2 steigen · L1/R1 Roll')
        else:
            button(controls,'generate','Profil als neuen Take erzeugen')
        controls.operator('ucrane.drive',text="Kamera öffnen & mit DualSense fahren")
        drive.prop(p,'mapping',toggle=True)
        if p.mapping:
            if mounted:
                lines = (MAP[0], 'Links · Abstand vor Aufnahme', 'L1 / R1 · Roll', MAP[2], *MAP[5:])
            elif p.profile == 'BIRD':
                lines = ('↑ / ↓ · schneller / langsamer', 'Links · vor / zurück / seitwärts','Rechts · Pan / Tilt',
                         'L2 / R2 · sinken / steigen','L1 / R1 · Roll',MAP[2],*MAP[5:])
            else:
                lines = ('L2 Bremse · R2 Gas · L1/R1 Roll', *MAP)
            for line in lines:
                drive.label(text=line)
        review = ui.box()
        review.enabled = not ACTIVE
        review.label(text="Review")
        if p.takes:
            take_list = review.row()
            take_list.template_list("UC_UL_takes","takes",p,"takes",p,"index",rows=3)
            take_list.column().operator("ucrane.remove_take",text="",icon="REMOVE")
            row = review.row(align=True)
            button(row,'view','Im Bild vergleichen')
            button(row,'play','Abspielen')
            button(review,'smooth','Geglättete Kopie anlegen')
            button(review,'keys','Rig-Keyframes auswählen')
            button(review,'settings','Ausgangsprofil ins Setup laden')
            review.prop(p,'export_folder')
            if preview.JOB:
                review.operator('ucrane.export_mp4',text='Export abbrechen').mode='CANCEL'
            else:
                review.operator('ucrane.export_mp4',text='Take als MP4 exportieren').mode='ONE'
                review.operator('ucrane.export_mp4',text='Markierte Takes nacheinander rendern').mode='QUEUE'
            if p.export_status:
                review.label(text=p.export_status)
        else:
            review.label(text="Hier erscheinen deine Takes.")
        ui.prop(p,'details',toggle=True)
        if p.details:
            crane = ('acceleration','braking','clearance','arm_damping','arm_length','arm_speed')
            specific = () if mounted or p.profile == 'BIRD' else crane
            triggers = () if mounted else ('trigger_dead', 'pedal_curve')
            for key in (*triggers,*specific,'dead','pan_speed','tilt_speed','roll_speed','curve','damping',
                        'invert_lx','invert_ly','invert_rx','invert_ry','strength','freq'):
                ui.prop(p,key)


class UC_UL_takes(bpy.types.UIList):
    def draw_item(self,context,layout,data,item,icon,active_data,active_propname,index):
        row=layout.row(align=True)
        row.prop(item,'queued',text='')
        row.prop(item,'name',text='',emboss=False)


class UCExport(Operator):
    bl_idname='ucrane.export_mp4'
    bl_label='MP4-Vorschau'
    mode: StringProperty(default='ONE')

    def execute(self,ctx):
        if self.mode=='CANCEL':
            preview.cancel()
            return {'FINISHED'}
        p=ctx.scene.ucrane
        try:
            entries=[t for t in p.takes if t.queued] if self.mode=='QUEUE' else [p.takes[p.index]]
            live.stop()
            preview.start(ctx.scene,entries,p.export_folder)
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}
        return {'FINISHED'}


CLASSES = (UCTake, UCSettings, UCAction, UCRemove, UCDrive, UC_UL_takes, UCExport, UCPanel)


@bpy.app.handlers.persistent
def before_load(_):
    live.stop()
    preview.cancel()
    if ACTIVE:
        ACTIVE.finish(False,"Dateiwechsel")


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.ucrane = PointerProperty(type=UCSettings)
    bpy.app.handlers.load_pre.append(before_load)
    bpy.app.handlers.save_pre.append(live.stop)
    bpy.app.handlers.undo_pre.append(live.stop)
    bpy.app.handlers.redo_pre.append(live.stop)


def unregister():
    live.stop()
    if bpy.app.timers.is_registered(live.refresh):
        bpy.app.timers.unregister(live.refresh)
    bpy.app.handlers.save_pre.remove(live.stop)
    bpy.app.handlers.undo_pre.remove(live.stop)
    bpy.app.handlers.redo_pre.remove(live.stop)
    preview.cancel()
    if ACTIVE:
        ACTIVE.finish(True,"Beendet")
    bpy.app.handlers.load_pre.remove(before_load)
    del bpy.types.Scene.ucrane
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)

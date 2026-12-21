"""Temporary, viewport-local Hardmount framing. No take or scene camera switch."""
import bpy
from . import hardmount, rig

current = None
pending = None


class View:
    def __init__(self, ctx):
        self.scene = ctx.scene
        self.area = ctx.area
        self.space = ctx.space_data
        region = self.space.region_3d
        self.previous = (self.space.camera, self.space.use_local_camera, region.view_perspective,
                         tuple(region.view_camera_offset), region.view_camera_zoom, self.space.lock_camera)
        self.rig = None
        self.signature = None

    def update(self, ctx):
        p = self.scene.ucrane
        signature = (p.car, p.source, p.start, p.end, p.mount_axis, p.mount_preset,
                     self.scene.unit_settings.scale_length)
        if self.signature != signature:
            self.control = hardmount.Hardmount(ctx, p)
            if not self.rig or self.signature[:2] != signature[:2]:
                source = p.source or self.scene.camera
                if self.rig:
                    self.rig.discard()
                self.rig = rig.Rig(self.scene, source, p.freq, p.strength)
                self.rig.attach(p.car)
                self.rig.collection.name = 'U-Crane · Live-Vorschau'
            self.signature = signature
        self.control.set_offset(p)
        self.control.distance = p.mount_distance
        self.control.lens = int(p.focal)
        self.control.shake = p.shake
        self.rig.apply(self.control.pose_at(None, 0, self.control.scale))
        self.space.use_local_camera = True
        self.space.camera = self.rig.cam
        self.space.lock_camera = False
        region = self.space.region_3d
        region.view_camera_offset = (0, 0)
        region.view_camera_zoom = 0
        region.view_perspective = 'CAMERA'
        self.area.tag_redraw()

    def close(self):
        try:
            region = self.space.region_3d
            (self.space.camera, self.space.use_local_camera, region.view_perspective,
             region.view_camera_offset, region.view_camera_zoom, self.space.lock_camera) = self.previous
            self.area.tag_redraw()
        except (ReferenceError, AttributeError):
            pass
        if self.rig:
            try:
                self.rig.discard()
            except ReferenceError:
                pass


@bpy.app.handlers.persistent
def stop(*_):
    global current, pending
    pending = None
    if current:
        view, current = current, None
        view.close()


def show(ctx):
    global current
    if current and (current.scene != ctx.scene or current.area != ctx.area):
        stop()
    if not current:
        current = View(ctx)
    try:
        current.update(ctx)
    except Exception:
        stop()
        raise


def refresh():
    global pending
    if not pending:
        return
    window, area, scene = pending
    pending = None
    try:
        if window.scene != scene or area not in list(window.screen.areas) or area.type != 'VIEW_3D':
            stop()
            return
        with bpy.context.temp_override(window=window, area=area):
            if scene.ucrane.profile == 'HARDMOUNT':
                show(bpy.context)
            else:
                stop()
    except (ValueError, RuntimeError, ReferenceError) as exc:
        stop()
        if bpy.context.scene:
            bpy.context.scene.ucrane.status = str(exc)


def schedule(ctx):
    global pending
    if ctx.area and ctx.area.type == 'VIEW_3D' and ctx.window:
        pending = ctx.window, ctx.area, ctx.scene
        if not bpy.app.timers.is_registered(refresh):
            bpy.app.timers.register(refresh, first_interval=0.)

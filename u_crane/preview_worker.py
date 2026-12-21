"""Render a frozen queue in a separate Blender process. No changes are saved."""
import bpy
import json
import os
from pathlib import Path
import sys
import time


def run(plan):
    s=bpy.data.scenes[plan['scene']]
    bpy.context.window.scene=s
    r=s.render
    # CPU Cycles supports material graphs and image textures on headless Macs.
    r.engine='CYCLES'
    s.cycles.device='CPU'
    r.use_persistent_data=True
    s.cycles.samples=2
    s.cycles.use_denoising=True
    s.cycles.max_bounces=2
    r.use_compositing=r.use_sequencer=r.use_border=r.use_multiview=False
    r.film_transparent=False
    r.use_stamp=False
    r.use_motion_blur=False
    ratio=min(1.,960/max(r.resolution_x,r.resolution_y))
    r.resolution_x=max(4,2*round(r.resolution_x*ratio/2))
    r.resolution_y=max(4,2*round(r.resolution_y*ratio/2))
    r.resolution_percentage=100
    r.image_settings.media_type='VIDEO'
    r.image_settings.file_format='FFMPEG'
    r.ffmpeg.format='MPEG4'
    r.ffmpeg.codec='H264'
    r.ffmpeg.audio_codec='NONE'
    r.ffmpeg.constant_rate_factor='MEDIUM'
    r.use_file_extension=False
    s.use_preview_range=False
    s.frame_step=1
    for marker in s.timeline_markers:
        marker.camera=None
    for n,job in enumerate(plan['jobs'],1):
        output=Path(job['output'])
        partial=Path(job['partial'])
        s.camera=s.objects[job['camera']]
        s.frame_start,s.frame_end=job['start'],job['end']
        s.frame_set(s.frame_start)
        r.filepath=str(partial)
        Path(plan['status']).write_text(f"{n}/{len(plan['jobs'])} · {job['name']}")
        last_update=0.
        def report_frame(scene,*_):
            nonlocal last_update
            now=time.monotonic()
            if now-last_update>.6:
                last_update=now
                frame=scene.frame_current-job['start']+1
                total=job['end']-job['start']+1
                Path(plan['status']).write_text(f"{n}/{len(plan['jobs'])} · {job['name']} · {frame}/{total}")
        bpy.app.handlers.render_write.append(report_frame)
        try:
            result=bpy.ops.render.render(animation=True,scene=s.name)
        finally:
            bpy.app.handlers.render_write.remove(report_frame)
        if 'FINISHED' not in result or not partial.exists() or partial.stat().st_size<128:
            raise RuntimeError(f"MP4 unvollständig: {job['name']}")
        # Publish only a finished file, without replacing an existing movie.
        with output.open('xb'):
            pass
        try:
            os.replace(partial,output)
        except OSError:
            output.unlink(missing_ok=True)
            raise


if __name__=='__main__':
    run(json.loads(Path(sys.argv[-1]).read_text()))

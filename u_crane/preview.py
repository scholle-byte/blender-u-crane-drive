import bpy
import json
from pathlib import Path
import subprocess
import tempfile
from uuid import uuid4

JOB=None


def start(scene,takes,folder):
    global JOB
    if JOB:
        raise ValueError("Ein Export läuft bereits.")
    folder=Path(bpy.path.abspath(folder)).expanduser().resolve()
    folder.mkdir(parents=True,exist_ok=True)
    jobs=[]
    used=set()
    for take in takes:
        if not take.cam or take.cam.name not in scene.objects:
            raise ValueError("Take-Kamera fehlt: "+take.name)
        stem=bpy.path.clean_name(take.name).strip('._') or 'Take'
        output=folder/(stem+'.mp4')
        n=1
        while output.exists() or output in used:
            n+=1
            output=folder/f'{stem}-{n}.mp4'
        used.add(output)
        partial=folder/f'.ucrane-{uuid4().hex}.mp4'
        jobs.append(dict(name=take.name,camera=take.cam.name,start=take.start,end=take.end,
                         output=str(output),partial=str(partial)))
    if not jobs:
        raise ValueError("Mindestens einen Take in der Liste anhaken.")
    tmp=tempfile.TemporaryDirectory(prefix='ucrane-export-')
    directory=Path(tmp.name)
    log=None
    try:
        snapshot=directory/'preview.blend'
        result=bpy.ops.wm.save_as_mainfile(filepath=str(snapshot),copy=True,relative_remap=True,compress=False)
        if 'FINISHED' not in result:
            raise ValueError("Szenenkopie für Export fehlgeschlagen.")
        status=directory/'status.txt'
        manifest=directory/'queue.json'
        manifest.write_text(json.dumps(dict(scene=scene.name,jobs=jobs,status=str(status))))
        log=(directory/'render.log').open('wb')
        cmd=[bpy.app.binary_path,'--background','--factory-startup',str(snapshot),
             '--python-exit-code','1','--python',str(Path(__file__).with_name('preview_worker.py')),'--',str(manifest)]
        proc=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT)
    except Exception:
        if log: log.close()
        tmp.cleanup()
        raise
    log.close()
    JOB=dict(proc=proc,tmp=tmp,status=status,jobs=jobs,scene=scene)
    scene.ucrane.export_status="Export startet"
    bpy.app.timers.register(poll,first_interval=.5)


def poll():
    global JOB
    if not JOB:
        return None
    scene=JOB['scene']
    proc=JOB['proc']
    code=proc.poll()
    if code is None:
        if JOB['status'].exists():
            scene.ucrane.export_status=JOB['status'].read_text()
        return .5
    completed=sum(Path(j['output']).is_file() for j in JOB['jobs'])
    message=f"{completed}/{len(JOB['jobs'])} MP4 gespeichert"
    if code:
        lines=(Path(JOB['tmp'].name)/'render.log').read_text(errors='replace').splitlines()
        reason=next((x for x in reversed(lines) if 'Error' in x or 'error' in x),f"Blender-Exit {code}")
        message+=" · "+reason[-160:]
    scene.ucrane.export_status=message
    cleanup()
    return None


def cleanup():
    global JOB
    if JOB:
        for j in JOB['jobs']:
            Path(j['partial']).unlink(missing_ok=True)
        JOB['tmp'].cleanup()
        JOB=None


def cancel():
    if JOB:
        proc=JOB['proc']
        if proc.poll() is None:
            proc.terminate()
            try: proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        JOB['scene'].ucrane.export_status="Export beendet"
        cleanup()
    if bpy.app.timers.is_registered(poll):
        bpy.app.timers.unregister(poll)

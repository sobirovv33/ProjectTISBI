# -*- coding: utf-8 -*-
"""Open the provided editable GLB in Blender and save a native .blend.
UI: Scripting > Open > Run Script. CLI: blender --background --python OPEN_IN_BLENDER.py -- path/to/TISBI_College.glb
"""
import bpy, os, sys, math
from pathlib import Path
from mathutils import Vector
from bpy.props import StringProperty

def unique_path(path):
    path=Path(path)
    if not path.exists(): return path
    i=2
    while path.with_name(f'{path.stem}_{i}{path.suffix}').exists(): i+=1
    return path.with_name(f'{path.stem}_{i}{path.suffix}')

def setup(path):
    path=Path(path).resolve()
    if not path.is_file(): raise FileNotFoundError(str(path))
    # Use a fresh scene; don't delete objects in the user's existing scene.
    scene=bpy.data.scenes.new('TISBI College | открытый этаж')
    bpy.context.window.scene=scene
    bpy.ops.import_scene.gltf(filepath=str(path))
    def coll(name):
        c=bpy.data.collections.new(name);scene.collection.children.link(c);return c
    cats={}
    def group(name):
        if name not in cats:cats[name]=coll(name)
        return cats[name]
    def assign(obj,c):
        if c not in obj.users_collection:c.objects.link(obj)
        for old in list(obj.users_collection):
            if old!=c:old.objects.unlink(obj)
    for o in list(scene.objects):
        n=o.name
        if n.startswith('ROOM_') or n.startswith('SIGN_') or n.startswith('DOOR_'):
            parts=n.split('_');rid=parts[1] if len(parts)>1 else ''
            label={'WT':'Женский туалет','MT':'Мужской туалет','MED':'Медпункт','EXTRA':'Резерв'}.get(rid,'Кабинет '+rid)
            category='02 | '+label
        elif n.startswith(('WT_','MT_','MED_')):category='02 | '+{'WT':'Женский туалет','MT':'Мужской туалет','MED':'Медпункт'}[n.split('_')[0]]
        elif n.startswith('VENDING_'):category='03 | Автомат еды и напитков'
        elif n.startswith('BRAND_'):category='04 | Логотипы TISBI'
        elif n.startswith('CORRIDOR_'):category='05 | Коридоры и мебель'
        elif n.startswith('WP_'):
            category='06 | Точки навигации';o.empty_display_size=.18
        elif n.startswith('ARCH_'):category='01 | Архитектура и окна'
        else:category='00 | Служебные объекты'
        assign(o,group(category));o.hide_select=False
    stage=group('07 | Камера и освещение')
    target=Vector((12.4,-15.1,.65))
    data=bpy.data.cameras.new('TISBI_Ortho');cam=bpy.data.objects.new('TISBI_Ortho',data);stage.objects.link(cam)
    cam.location=(43,-50,57);cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();data.type='ORTHO';data.ortho_scale=48;data.clip_end=250;scene.camera=cam
    for name,loc,power,size in [('Key',(-12,-10,34),15000,20),('Fill',(37,-24,29),9500,17),('Rim',(11,12,24),7000,14)]:
        d=bpy.data.lights.new(name,'AREA');d.energy=power;d.size=size;o=bpy.data.objects.new(name,d);stage.objects.link(o);o.location=loc;o.rotation_euler=(target-o.location).to_track_quat('-Z','Y').to_euler()
    scene.world=bpy.data.worlds.new('TISBI_SoftWorld');scene.world.use_nodes=True;scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.65,.72,.80,1);scene.world.node_tree.nodes['Background'].inputs[1].default_value=.55
    for engine in ('BLENDER_EEVEE_NEXT','BLENDER_EEVEE','CYCLES'):
        try:scene.render.engine=engine;break
        except (TypeError,ValueError):pass
    scene.render.resolution_x=1600;scene.render.resolution_y=1400;scene.render.resolution_percentage=100
    scene.unit_settings.system='METRIC';scene['source']='Approximate plan supplied by user; no survey measurements.'
    scene['cross_passage_109_110_m']=2.3
    bpy.ops.object.select_all(action='DESELECT')
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                sp=area.spaces.active;sp.clip_end=250;sp.overlay.show_overlays=True;sp.overlay.show_floor=False;sp.overlay.show_axis_x=False;sp.overlay.show_axis_y=False;sp.shading.type='MATERIAL';sp.region_3d.view_location=target;sp.region_3d.view_rotation=cam.rotation_euler.to_quaternion();sp.region_3d.view_distance=45;sp.region_3d.view_perspective='ORTHO'
    bpy.ops.file.pack_all()
    out=unique_path(path.with_name('TISBI_College.blend'));bpy.ops.wm.save_as_mainfile(filepath=str(out));print('Saved native Blender project:',out);return out

class TISBI_OT_open_college(bpy.types.Operator):
    bl_idname='import_scene.tisbi_college_floor'
    bl_label='Открыть модель колледжа TISBI'
    filepath:StringProperty(subtype='FILE_PATH')
    filter_glob:StringProperty(default='*.glb',options={'HIDDEN'})
    def invoke(self,context,event):context.window_manager.fileselect_add(self);return {'RUNNING_MODAL'}
    def execute(self,context):
        try:out=setup(self.filepath)
        except Exception as e:self.report({'ERROR'},str(e));raise
        self.report({'INFO'},'Saved: '+str(out));return {'FINISHED'}

if __name__=='__main__':
    if '--' in sys.argv and sys.argv.index('--')+1<len(sys.argv):setup(sys.argv[sys.argv.index('--')+1])
    else:
        candidates=[]
        try:
            p=bpy.context.space_data.text.filepath
            if p:candidates.append(Path(bpy.path.abspath(p)).parent/'TISBI_College.glb')
        except (AttributeError,TypeError):pass
        try:candidates.append(Path(__file__).resolve().parent/'TISBI_College.glb')
        except NameError:pass
        match=next((p for p in candidates if p.is_file()),None)
        if match:setup(match)
        else:
            old=getattr(bpy.types,'TISBI_OT_open_college',None)
            if old:
                try:bpy.utils.unregister_class(old)
                except RuntimeError:pass
            bpy.utils.register_class(TISBI_OT_open_college);bpy.ops.import_scene.tisbi_college_floor('INVOKE_DEFAULT')

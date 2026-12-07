# -*- coding: utf-8 -*-
"""Blender 3.x–5.x. Open in Scripting and Run Script, or use CREATE_BLEND_WINDOWS.bat."""
import bpy, sys, math, json, re
from pathlib import Path
from mathutils import Vector
from bpy_extras.io_utils import ImportHelper
from bpy.props import StringProperty

def save_unique(folder,name):
 p=folder/name;i=2
 while p.exists():p=folder/(Path(name).stem+'_'+str(i)+'.blend');i+=1
 return p

def setup(path):
 path=Path(path).resolve(); assert path.is_file(),path
 demo=path.name in ('college_demo.glb','college_parallel_tracks.glb');reg=json.loads((path.parent/'agents_routes.json').read_text(encoding='utf8'))
 # Fresh scene; no deletion of preexisting project geometry.
 scene=bpy.data.scenes.new('TISBI | Студенческий совет | '+('Демонстрация' if demo else 'Библиотека действий'))
 if bpy.context.window:bpy.context.window.scene=scene
 else:
  # Background launch from CREATE_BLEND_WINDOWS.bat uses --factory-startup.
  bpy.data.scenes.remove(scene);scene=bpy.context.scene;scene.name='TISBI | Студенческий совет V6'
  if bpy.app.background:
   for o in list(scene.objects):bpy.data.objects.remove(o,do_unlink=True)
  else:raise RuntimeError('No active Blender window context; import the GLB manually.')
 scene.render.fps=24;scene.render.fps_base=1.0
 bpy.ops.import_scene.gltf(filepath=str(path))
 groups={}
 def collection(name):
  if name not in groups:groups[name]=bpy.data.collections.new(name);scene.collection.children.link(groups[name])
  return groups[name]
 def assign(o,name):
  c=collection(name)
  if c not in o.users_collection:c.objects.link(o)
  for other in list(o.users_collection):
   if other!=c:other.objects.unlink(o)
  o.hide_select=False
 rolelabels={a['id']:a['label'] for a in reg['agents']};roomlabels={a['room']:a['label'] for a in reg['agents']}
 roomlabels.update({'109':'Общая зона','113':'Штаб / резерв','114':'Кухня-столовая','GUARD':'Пост охраны','EXTRA':'Доп. кабинет','WT':'Женский туалет','MT':'Мужской туалет','MED':'Медпункт'})
 ranges=[]
 for o in list(scene.objects):
  n=o.name;parts=n.split('_');role=parts[1] if len(parts)>1 else ''
  if n.startswith('Agent_') and role in rolelabels:
   group='03 | Агент | '+rolelabels[role]
   if n=='Agent_'+role or re.fullmatch('Agent_'+role+r'\.\d+',n):o['agent_id']=role;o['label_ru']=rolelabels[role];o.empty_display_size=.25
  elif n.startswith('ARCH_Wall_') or n.startswith(('DOOR_','DoorPivot_')):group='01 | Стены, окна и двери (можно скрыть)'
  elif n.startswith(('ROOM_','SIGN_','COUNCIL_')):group='02 | '+role+' '+roomlabels.get(role,'')
  elif n.startswith(('KITCHEN_','GUARD_','CCTV_')):group={'KITCHEN':'02 | 114 Кухня-столовая','GUARD':'02 | Пост охраны','CCTV':'04 | Камеры (анимированные модели)'}[parts[0]]
  elif n.startswith(('WT_','MT_','MED_')):group='02 | '+roomlabels.get(parts[0],parts[0])
  elif n.startswith('WP_'):group='05 | Точки навигации';o.empty_display_size=.18
  elif n.startswith('VENDING_'):group='04 | Автомат'
  elif n.startswith('BRAND_'):group='04 | Логотип TISBI'
  else:group='00 | Пол, коридоры и прочее'
  assign(o,group);ad=o.animation_data
  if ad:
   if ad.action:ranges.append(tuple(ad.action.frame_range))
   for tr in ad.nla_tracks:
    tr.mute=not demo
    for s in tr.strips:ranges.append((s.frame_start,s.frame_end))
   if not demo and ad.action:
    # Store the active action as an inactive NLA strip if importer did not stash it.
    action=ad.action;action.use_fake_user=True
    if not any(s.action==action for tr in ad.nla_tracks for s in tr.strips):
     tr=ad.nla_tracks.new();tr.name=action.name;strip=tr.strips.new(action.name,int(action.frame_range[0]),action);tr.mute=True
    ad.action=None
 if demo:
  scene.frame_start=math.floor(min((x[0] for x in ranges),default=1));scene.frame_end=math.ceil(max((x[1] for x in ranges),default=reg['duration_seconds']*24+1));offset=scene.frame_start
  for marker in reg['scenes']:
   scene.timeline_markers.new(f'{marker["scene"]}. {marker["title"]}',frame=round(marker['start']*24)+offset)
 else:
  scene.frame_start=1;scene.frame_end=96
 scene.frame_set(scene.frame_start)
 stage=collection('06 | Камера и освещение');target=Vector((12.4,-15.1,.65));cd=bpy.data.cameras.new('TISBI_Isometric');cam=bpy.data.objects.new('TISBI_Isometric',cd);stage.objects.link(cam);cam.location=(43,-50,57);cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();cd.type='ORTHO';cd.ortho_scale=48;cd.clip_end=250;scene.camera=cam
 for name,loc,power,size in [('Key',(-12,-10,34),15000,20),('Fill',(37,-24,29),9500,17),('Rim',(11,12,24),7000,14)]:
  d=bpy.data.lights.new(name,'AREA');d.energy=power;d.size=size;o=bpy.data.objects.new(name,d);stage.objects.link(o);o.location=loc;o.rotation_euler=(target-o.location).to_track_quat('-Z','Y').to_euler()
 scene.world=bpy.data.worlds.new('TISBI_SoftWorld');scene.world.use_nodes=True;bg=scene.world.node_tree.nodes['Background'];bg.inputs[0].default_value=(.65,.72,.80,1);bg.inputs[1].default_value=.55
 for engine in ('BLENDER_EEVEE_NEXT','BLENDER_EEVEE','CYCLES'):
  try:scene.render.engine=engine;break
  except (TypeError,ValueError):pass
 scene.render.resolution_x=1600;scene.render.resolution_y=1400;scene.render.resolution_percentage=100;scene.unit_settings.system='METRIC';scene['simulation']='Parallel reservation simulation, baked to animation; regenerate with a different seed.';scene['agent_count']=13
 bpy.ops.object.select_all(action='DESELECT')
 for screen in bpy.data.screens:
  for a in screen.areas:
   if a.type=='VIEW_3D':
    sp=a.spaces.active;sp.clip_end=250;sp.overlay.show_overlays=True;sp.overlay.show_floor=False;sp.overlay.show_axis_x=False;sp.overlay.show_axis_y=False;sp.overlay.show_extras=False;sp.overlay.show_relationship_lines=False;sp.shading.type='MATERIAL';sp.region_3d.view_location=target;sp.region_3d.view_rotation=cam.rotation_euler.to_quaternion();sp.region_3d.view_distance=45;sp.region_3d.view_perspective='CAMERA'
 bpy.ops.file.pack_all();out=save_unique(path.parent,('TISBI_ParallelTracks_V6.blend' if path.name=='college_parallel_tracks.glb' else 'TISBI_StudentCouncil_V6.blend') if demo else 'TISBI_AnimationLibrary_V6.blend');bpy.ops.wm.save_as_mainfile(filepath=str(out));print('Saved:',out);return out

class TISBI_OT_open_council(bpy.types.Operator,ImportHelper):
 bl_idname='import_scene.tisbi_council';bl_label='Открыть TISBI Student Council';filename_ext='.glb';filter_glob:StringProperty(default='*.glb',options={'HIDDEN'})
 def execute(self,context):
  if Path(self.filepath).name not in ('college_demo.glb','college_runtime.glb','college_parallel_tracks.glb'):self.report({'ERROR'},'Choose college_demo.glb, college_parallel_tracks.glb or college_runtime.glb');return {'CANCELLED'}
  out=setup(self.filepath);self.report({'INFO'},'Saved '+str(out));return {'FINISHED'}
if __name__=='__main__':
 if '--' in sys.argv and sys.argv.index('--')+1<len(sys.argv):setup(sys.argv[sys.argv.index('--')+1])
 else:
  old=getattr(bpy.types,'TISBI_OT_open_council',None)
  if old:
   try:bpy.utils.unregister_class(old)
   except RuntimeError:pass
  bpy.utils.register_class(TISBI_OT_open_council);bpy.ops.import_scene.tisbi_council('INVOKE_DEFAULT')

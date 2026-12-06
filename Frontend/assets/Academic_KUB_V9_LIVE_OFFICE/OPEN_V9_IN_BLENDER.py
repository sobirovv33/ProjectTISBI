# Blender 3.x / 4.x / 5.x: Scripting > Open > Run Script.
# Creates a NEW scene in the current project; the old scene is not deleted.
import bpy, os, math
from mathutils import Vector
from bpy.props import StringProperty
from bpy_extras.io_utils import ImportHelper

class IMPORT_OT_kub_v9_demo(bpy.types.Operator, ImportHelper):
    bl_idname = 'import_scene.kub_v9_demo'
    bl_label = 'Open Academic KUB V9 demo'
    filename_ext = '.glb'
    filter_glob: StringProperty(default='*.glb', options={'HIDDEN'})

    def execute(self, context):
        path = bpy.path.abspath(self.filepath)
        if not os.path.isfile(path):
            self.report({'ERROR'}, 'GLB file not found')
            return {'CANCELLED'}
        if os.path.basename(path) != 'office_demo.glb':
            self.report({'ERROR'}, 'Select office_demo.glb (the full demo)')
            return {'CANCELLED'}
        scene = bpy.data.scenes.new('Academic KUB V9 Demo')
        context.window.scene = scene
        scene.render.fps = 24
        scene.render.fps_base = 1.0
        scene.frame_start = 1
        scene.frame_end = 1537
        bpy.ops.import_scene.gltf(filepath=path)
        # glTF's single shared clip is imported into actions/NLA, without manual rigging.
        ranges = []
        for obj in scene.objects:
            ad = obj.animation_data
            if not ad:
                continue
            if ad.action:
                ranges.append(tuple(ad.action.frame_range))
            for track in ad.nla_tracks:
                track.mute = False
                for strip in track.strips:
                    ranges.append((strip.frame_start, strip.frame_end))
        if ranges:
            scene.frame_start = math.floor(min(a for a,b in ranges))
            scene.frame_end = math.ceil(max(b for a,b in ranges))
        else:
            self.report({'WARNING'}, 'No animation imported. Check glTF importer settings.')
        scene.frame_set(scene.frame_start)
        target = Vector((-1.3,0,1.25))
        camera_data = bpy.data.cameras.new('V9 Isometric Camera')
        camera = bpy.data.objects.new('V9 Isometric Camera',camera_data)
        scene.collection.objects.link(camera)
        camera.location = (24,-31,25)
        camera.rotation_euler = (target-camera.location).to_track_quat('-Z','Y').to_euler()
        camera_data.type = 'ORTHO'; camera_data.ortho_scale = 29
        scene.camera = camera
        for name,pos,power,size in [('Key',(-8,-10,17),2600,12),('Fill',(10,2,12),1600,10),('Rim',(-2,8,10),1300,8)]:
            ld=bpy.data.lights.new(name,type='AREA');ld.energy=power;ld.size=size
            obj=bpy.data.objects.new(name,ld);scene.collection.objects.link(obj);obj.location=pos
            obj.rotation_euler=(target-obj.location).to_track_quat('-Z','Y').to_euler()
        scene.world=bpy.data.worlds.new('V9 World');scene.world.use_nodes=True
        bg=scene.world.node_tree.nodes.get('Background');bg.inputs[0].default_value=(.30,.30,.30,1);bg.inputs[1].default_value=.65
        for engine in ('BLENDER_EEVEE_NEXT','BLENDER_EEVEE','BLENDER_WORKBENCH'):
            try:
                scene.render.engine=engine;break
            except (TypeError,ValueError):pass
        scene.render.resolution_x=1600;scene.render.resolution_y=1100;scene.render.resolution_percentage=100
        # Editable geometry; do not hide overlays or selection outlines.
        for screen in bpy.data.screens:
            for area in screen.areas:
                if area.type=='VIEW_3D':
                    sp=area.spaces.active;sp.overlay.show_overlays=True
                    sp.overlay.show_floor=False;sp.overlay.show_axis_x=False;sp.overlay.show_axis_y=False
                    sp.shading.type='MATERIAL'
                    if sp.region_3d:sp.region_3d.view_perspective='CAMERA'
        bpy.ops.object.select_all(action='DESELECT')
        # No silent overwrite: choose your own save filename via Save As.
        self.report({'INFO'}, 'V9 imported. Press Space to play; Save As to keep the project.')
        print('V9 timeline:',scene.frame_start,scene.frame_end,'animated objects:',sum(bool(o.animation_data) for o in scene.objects))
        return {'FINISHED'}

if __name__=='__main__':
    old=getattr(bpy.types,'IMPORT_OT_kub_v9_demo',None)
    if old:
        try:bpy.utils.unregister_class(old)
        except RuntimeError:pass
    bpy.utils.register_class(IMPORT_OT_kub_v9_demo)
    bpy.ops.import_scene.kub_v9_demo('INVOKE_DEFAULT')

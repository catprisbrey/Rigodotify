rigify_info = {
    "name": "Rigodotify Rigs",
    "description": "Rigs built with Godot/Unity/Unreal compatible skeletons in mind.",
    "author": "Cat Prisbrey",
    "warning": "Experimental.",
    # Web site links
    "link": "https://github.com/catprisbrey/Rigodotify",
}
#script to make rigify compatible with Godot humanoid
#HOWTO: right after generating rig using rigify
#	press armature -> Rigify To Godot Converter -> (Prepare rig for Godot) button
bl_info = {
    "name": "Rigodotify",
    "category": "Rigging",
    "description": "Rigify rig converter for Godot/Unity/Unreal compatible humanoids",
    "location": "At the bottom of Rigify rig data/armature tab",
    "link": "https://github.com/catprisbrey/Rigodotify",
    "version": (2, 6,0),
    "blender":(4,0,0)
}

import bpy
import re
import mathutils

def check_and_parent(child_bone,parent_bone,to_tail = False) :
    ob = bpy.context.object

    if child_bone in ob.data.edit_bones and parent_bone in ob.data.edit_bones:
        if to_tail:
            ob.data.edit_bones[child_bone].tail = ob.data.edit_bones[parent_bone].tail
        else:
            ob.data.edit_bones[child_bone].parent = ob.data.edit_bones[parent_bone]

def check_and_remove(bone_name) :
    ob = bpy.context.object
    if bone_name in ob.data.edit_bones :
        ob.data.edit_bones.remove(ob.data.edit_bones[bone_name])

def remove_all_drivers_and_stretch_constraints(armature_obj):
    # Remove drivers only for DEF bones
    if armature_obj.animation_data:
        for fcurve in list(armature_obj.animation_data.drivers):
            if 'pose.bones["DEF-' in fcurve.data_path:
                armature_obj.animation_data.drivers.remove(fcurve)
    for bone in armature_obj.pose.bones:
        # Skip hips
        if bone.name.startswith("DEF-")  :
            # Remove "Stretch To" constraints
            if bone.name not in ["DEF-spine","DEF-eye.L","DEF-eye.R","DEF-jaw"]:
                # Replace "Copy Transforms" with "Copy Rotation"
                copy_transform_constraints = [c for c in bone.constraints if c.type == 'COPY_TRANSFORMS']
                for ct in copy_transform_constraints:
                    new_constraint = bone.constraints.new('COPY_ROTATION')
                    new_constraint.target = ct.target
                    new_constraint.subtarget = ct.subtarget
                    bone.constraints.remove(ct)



                    # if bone.name in ["DEF-spine.001"]:
                    #     new_constraint.influence = .3 # Too stiff at 1.0, set low to .3
                    #     another_new_constraint = bone.constraints.new('COPY_ROTATION')
                    #     another_new_constraint.target = armature_obj
                    #     another_new_constraint.subtarget = "tweak_spine.002"
                    #     bone.constraints.move(2, 0) #move this spine .001 rotation to slot 0
                    # if bone.name in ["DEF-spine.002"]:
                    #     new_constraint.influence = .5 # Too stiff at 1.0, set low to .2
                    #     another_new_constraint = bone.constraints.new('COPY_ROTATION')
                    #     another_new_constraint.target = armature_obj
                    #     another_new_constraint.subtarget = "tweak_spine.003"
                    #     another_new_constraint.influence = 1.0

                # Special case: Upper Arm tweaks
                if "upper_arm" in bone.name.lower():
                    new_constraint = bone.constraints.new('COPY_ROTATION')
                    new_constraint.target = armature_obj
                    if "L" in bone.name:
                        new_constraint.subtarget = "upper_arm_tweak.L.001"
                    else:
                        new_constraint.subtarget = "upper_arm_tweak.R.001"

            stretch_constraints = [c for c in bone.constraints if c.type == 'STRETCH_TO']
            for c in stretch_constraints:
                if bone.name in ["DEF-spine.002"]:
                    bone.constraints.move(0, 1) #move this spine .002 rotation to slot 0
                    c.influence = .9
                    # bone.constraints.move(2, 1) #move this spine .001 rotation to slot 0
                    # bone.constraints.move(0, 2) #move this spine strech_to to the last slot


                else:
                    bone.constraints.remove(c)
            if bone.name not in ["DEF-eye.L","DEF-eye.R","DEF-jaw"]:
                # Add Limit Scale constraint
                limit_scale = bone.constraints.new('LIMIT_SCALE')
                limit_scale.use_min_x = True
                limit_scale.use_min_y = True
                limit_scale.use_min_z = True
                limit_scale.use_max_x = True
                limit_scale.use_max_y = True
                limit_scale.use_max_z = True
                limit_scale.min_x = 1.0
                limit_scale.min_y = 1.0
                limit_scale.min_z = 1.0
                limit_scale.max_x = 1.0
                limit_scale.max_y = 1.0
                limit_scale.max_z = 1.0
            # Special case: thigh or shin
            if "thigh" in bone.name.lower() or "shin" in bone.name.lower():
                limit_scale.use_transform_limit = True
                limit_scale.owner_space = 'LOCAL'


    # Disable stretch on MCH-shin_ik bones
    for bone_name in ["MCH-shin_ik.L", "MCH-shin_ik.R"]:
        if bone_name in armature_obj.pose.bones:
            bone = armature_obj.pose.bones[bone_name]
            for constraint in bone.constraints:
                # Check for IK constraints (most common with stretch)
                if constraint.type == 'IK':
                    constraint.use_stretch = False
                # Also check for Stretch To constraints
                elif constraint.type == 'STRETCH_TO':
                    constraint.use_bulge_max = False
                    constraint.use_bulge_min = False

        # Set control IK stretch to 0.0
    if "upper_arm_parent.L" in armature_obj.pose.bones:
        armature_obj.pose.bones["upper_arm_parent.L"]["IK_Stretch"] = 0.0
    if "upper_arm_parent.R" in armature_obj.pose.bones:
        armature_obj.pose.bones["upper_arm_parent.R"]["IK_Stretch"] = 0.0
    if "thigh_parent.L" in armature_obj.pose.bones:
        armature_obj.pose.bones["thigh_parent.L"]["IK_Stretch"] = 0.0
    if "thigh_parent.R" in armature_obj.pose.bones:
        armature_obj.pose.bones["thigh_parent.R"]["IK_Stretch"] = 0.0

## Adding leaf bones to fingers and toes in order to make Unreal happy
def add_leaf_bones_for_fingers_and_toes(armature_obj):
    bpy.context.view_layer.objects.active = armature_obj
    bpy.ops.object.mode_set(mode='EDIT')
    edit_bones = armature_obj.data.edit_bones

    added_bone_names = []

    for bone in edit_bones:
        name = bone.name.lower()
        is_finger_tip = name.startswith("def-") and (name.endswith(".03.l") or name.endswith(".03.r"))
        is_toe_tip = name in {"def-toe.l", "def-toe.r"}

        if not (is_finger_tip or is_toe_tip):
            continue

        if bone.name.endswith(".L") or bone.name.endswith(".R"):
            base = bone.name[:-2]
            side = bone.name[-2:]
            leaf_name = f"{base}.end{side}"
        else:
            leaf_name = bone.name + ".end"

        if leaf_name in edit_bones:
            continue

        leaf_bone = edit_bones.new(leaf_name)
        leaf_bone.head = bone.tail.copy()

        direction = (bone.tail - bone.head).normalized()
        offset = direction * 0.05 # just to stretch the bone enough to be seen
        leaf_bone.tail = bone.tail + offset

        leaf_bone.parent = bone
        leaf_bone.use_connect = True

        added_bone_names.append(leaf_name)

    bpy.ops.object.mode_set(mode='POSE')

    ## Add these end leaf bones to the DEF group
    def_collection = armature_obj.data.collections.get("DEF")
    if def_collection:
        for name in added_bone_names:
            bone = armature_obj.data.bones.get(name)
            if bone:
                def_collection.assign(bone)

def rename_for_unreal(ob):
        namelist = [
        ("DEF-spine", "pelvis"),
        ("DEF-spine.001","spine_01"),
        ("DEF-spine.002","spine_02"),
        ("DEF-spine.003","spine_03"),
        ("DEF-spine.004","neck_01"),
        ("DEF-spine.005", "Head"),
        ("DEF-jaw", "Jaw"),
        ("DEF-eye.L", "eye_l"),
        ("DEF-eye.R", "eye_r"),
        ("DEF-shoulder.L", "clavicle_l"),
        ("DEF-shoulder.R", "clavicle_r"),
        ("DEF-upper_arm.L","upperarm_l"),
        ("DEF-upper_arm.R","upperarm_r"),
        ("DEF-forearm.L","lowerarm_l"),
        ("DEF-forearm.R","lowerarm_r"),
        ("DEF-hand.L","hand_l"),
        ("DEF-hand.R","hand_r"),
        #left hand
        ("DEF-f_index.01.L","index_01_l"),
        ("DEF-f_index.02.L","index_02_l"),
        ("DEF-f_index.03.L","index_03_l"),
        ("DEF-f_index.03.end.L","index_04_leaf_l"),
        ("DEF-f_middle.01.L","middle_01_l"),
        ("DEF-f_middle.02.L","middle_02_l"),
        ("DEF-f_middle.03.L","middle_03_l"),
        ("DEF-f_middle.03.end.L","middle_04_leaf_l"),
        ("DEF-f_ring.01.L","ring_01_l"),
        ("DEF-f_ring.02.L","ring_02_l"),
        ("DEF-f_ring.03.L","ring_03_l"),
        ("DEF-f_ring.03.end.L","ring_04_leaf_l"),
        ("DEF-f_pinky.01.L","pinky_01_l"),
        ("DEF-f_pinky.02.L","pinky_02_l"),
        ("DEF-f_pinky.03.L","pinky_03_l"),
        ("DEF-f_pinky.03.end.L","pinky_04_leaf_l"),
        ("DEF-thumb.01.L","thumb_01_l"),
        ("DEF-thumb.02.L","thumb_02_l"),
        ("DEF-thumb.03.L","thumb_03_l"),
        ("DEF-thumb.03.end.L","thumb_04_leaf_l"),
        # right hand
        ("DEF-f_index.01.R", "index_01_r"),
        ("DEF-f_index.02.R", "index_02_r"),
        ("DEF-f_index.03.R", "index_03_r"),
        ("DEF-f_index.03.end.R","index_04_leaf_r"),
        ("DEF-f_middle.01.R", "middle_01_r"),
        ("DEF-f_middle.02.R", "middle_02_r"),
        ("DEF-f_middle.03.R", "middle_03_r"),
        ("DEF-f_middle.03.end.R","middle_04_leaf_r"),
        ("DEF-f_ring.01.R", "ring_01_r"),
        ("DEF-f_ring.02.R", "ring_02_r"),
        ("DEF-f_ring.03.R", "ring_03_r"),
        ("DEF-f_ring.03.end.R","ring_04_leaf_r"),
        ("DEF-f_pinky.01.R", "pinky_01_r"),
        ("DEF-f_pinky.02.R", "pinky_02_r"),
        ("DEF-f_pinky.03.R", "pinky_03_r"),
        ("DEF-f_pinky.03.end.R","pinky_04_leaf_r"),
        ("DEF-thumb.01.R", "thumb_01_r"),
        ("DEF-thumb.02.R", "thumb_02_r"),
        ("DEF-thumb.03.R", "thumb_03_r"),
        ("DEF-thumb.03.end.R","thumb_04_leaf_r"),
        ("DEF-breast.L", "breast_l"),
        ("DEF-breast.R", "breast_r"),
        ("DEF-thigh.L", "thigh_l"),
        ("DEF-thigh.R", "thigh_r"),
        ("DEF-shin.L", "calf_l"),
        ("DEF-shin.R", "calf_r"),
        ("DEF-foot.L", "foot_l"),
        ("DEF-foot.R", "foot_r"),
        ("DEF-toe.L", "ball_l"),
        ("DEF-toe.R", "ball_r"),
        ("DEF-toe.end.L", "ball_leaf_l"),
        ("DEF-toe.end.R", "ball_leaf_r")
        ]

        for name, newname in namelist:
            # get the pose bone with name
            pb = ob.pose.bones.get(name)
            # continue if no bone of that name
            if pb is None:
                continue
            # rename
            pb.name = newname

def remove_invalid_drivers_from_armature(armature_obj):
    # Save the current context (area and space data)
    current_area = bpy.context.area
    current_ui_type = current_area.ui_type  # Track the current UI section type (e.g., 'DOPESHEET', '3D', etc.)

    # Switch to the 'DRIVERS' editor context
    bpy.context.area.ui_type = 'DRIVERS'

    # Execute the invalid driver cleanup
    bpy.ops.graph.driver_delete_invalid()

    # Return the context to its original state
    current_area.ui_type = current_ui_type

    # Toggle Pose Mode if needed (if armature was in Pose Mode before)
    bpy.ops.object.posemode_toggle()


class GodotMecanim_Panel(bpy.types.Panel):
    bl_label = "Rigify to Game Dev skeleton converter"
    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = "data"

    @classmethod
    def poll(cls, context):
        obj = context.object
        if not obj or obj.type != 'ARMATURE':
            return False

        current_rig_id = obj.data.get("rig_id")
        if current_rig_id is None:
            return False

        # Check if rig_id changed (indicates regeneration)
        stored_rig_id = obj.data.get("last_rig_id")
        return current_rig_id != stored_rig_id

    def draw(self, context):
        self.layout.operator("rig4mec.convert2godot")

class GodotMecanim_Convert2Godot(bpy.types.Operator):
    bl_idname = "rig4mec.convert2godot"
    bl_label = "Convert to Rigodotify rig"

    def execute(self, context):
        # The active armature is the rig being converted
        ob = context.active_object

        if ob is None or ob.type != 'ARMATURE':
            self.report({'ERROR'}, 'Active object must be an armature.')
            return {'CANCELLED'}

        bpy.ops.object.mode_set(mode='OBJECT')

        if 'root' in ob.data.bones:
            ob.data.bones['root'].use_deform = True
        if 'DEF-breast.L' in ob.data.bones:
            ob.data.bones['DEF-breast.L'].use_deform = True
        if 'DEF-breast.R' in ob.data.bones:
            ob.data.bones['DEF-breast.R'].use_deform = True

        if 'DEF-pelvis.L' in ob.data.bones:
            ob.data.bones['DEF-pelvis.L'].use_deform = False
        if 'DEF-pelvis.R' in ob.data.bones:
            ob.data.bones['DEF-pelvis.R'].use_deform = False

        bpy.ops.object.mode_set(mode='EDIT')

        check_and_parent('DEF-shoulder.L', 'DEF-spine.003')
        check_and_parent('DEF-shoulder.R', 'DEF-spine.003')
        check_and_parent('DEF-upper_arm.L', 'DEF-shoulder.L')
        check_and_parent('DEF-upper_arm.R', 'DEF-shoulder.R')
        check_and_parent('DEF-thigh.L', 'DEF-spine')
        check_and_parent('DEF-thigh.R', 'DEF-spine')
        check_and_parent('DEF-jaw', 'DEF-spine.005')
        check_and_parent('DEF-eye.L', 'DEF-spine.005')
        check_and_parent('DEF-eye.R', 'DEF-spine.005')

        check_and_parent('DEF-upper_arm.L', 'DEF-upper_arm.L.001', True)
        check_and_parent('DEF-forearm.L', 'DEF-forearm.L.001', True)
        check_and_parent('DEF-forearm.L', 'DEF-upper_arm.L.001')
        check_and_remove('DEF-upper_arm.L.001')
        check_and_remove('DEF-forearm.L.001')

        check_and_parent('DEF-hands.L', 'DEF-hands.L.001', True)
        check_and_parent('DEF-hands.L', 'DEF-forearm.L.001')
        check_and_parent('DEF-fingers.L', 'DEF-hands.L.001')
        check_and_parent('DEF-hand.L', 'DEF-forearm.L')
        check_and_parent('DEF-thumb.01.L', 'DEF-hand.L')
        check_and_parent('DEF-f_index.01.L', 'DEF-hand.L')
        check_and_parent('DEF-f_middle.01.L', 'DEF-hand.L')
        check_and_parent('DEF-f_ring.01.L', 'DEF-hand.L')
        check_and_parent('DEF-f_pinky.01.L', 'DEF-hand.L')

        check_and_parent('DEF-upper_arm.R', 'DEF-upper_arm.R.001', True)
        check_and_parent('DEF-forearm.R', 'DEF-forearm.R.001', True)
        check_and_parent('DEF-forearm.R', 'DEF-upper_arm.R.001')
        check_and_remove('DEF-upper_arm.R.001')
        check_and_remove('DEF-forearm.R.001')

        check_and_parent('DEF-hands.R', 'DEF-hands.R.001', True)
        check_and_parent('DEF-hands.R', 'DEF-forearm.R.001')
        check_and_parent('DEF-fingers.R', 'DEF-hands.R.001')
        check_and_parent('DEF-hand.R', 'DEF-forearm.R')
        check_and_parent('DEF-thumb.01.R', 'DEF-hand.R')
        check_and_parent('DEF-f_index.01.R', 'DEF-hand.R')
        check_and_parent('DEF-f_middle.01.R', 'DEF-hand.R')
        check_and_parent('DEF-f_ring.01.R', 'DEF-hand.R')
        check_and_parent('DEF-f_pinky.01.R', 'DEF-hand.R')

        # Common bones
        check_and_parent('DEF-thigh.L', 'DEF-thigh.L.001', True)
        check_and_parent('DEF-shin.L', 'DEF-shin.L.001', True)
        check_and_parent('DEF-shin.L', 'DEF-thigh.L.001')
        check_and_parent('DEF-foot.L', 'DEF-shin.L.001')

        check_and_parent('DEF-feet.L', 'DEF-feet.L.001', True)
        check_and_parent('DEF-feet.L', 'DEF-shin.L.001')
        check_and_parent('DEF-toes.L', 'DEF-feet.L.001')
        check_and_parent('DEF-toe.R', 'DEF-foot.R.001')
        check_and_remove('DEF-feet.L.001')
        check_and_remove('DEF-hands.L.001')

        check_and_remove('DEF-thigh.L.001')
        check_and_remove('DEF-shin.L.001')
        check_and_remove('DEF-foot.L.001')

        check_and_parent('DEF-thigh.R', 'DEF-thigh.R.001', True)
        check_and_parent('DEF-shin.R', 'DEF-shin.R.001', True)
        check_and_parent('DEF-shin.R', 'DEF-thigh.R.001')
        check_and_parent('DEF-foot.R', 'DEF-shin.R.001')

        check_and_parent('DEF-feet.R', 'DEF-feet.R.001', True)
        check_and_parent('DEF-feet.R', 'DEF-shin.R.001')
        check_and_parent('DEF-toes.R', 'DEF-feet.R.001')
        check_and_parent('DEF-toe.R', 'DEF-foot.R.001')
        check_and_remove('DEF-feet.R.001')
        check_and_remove('DEF-hands.R.001')

        check_and_remove('DEF-thigh.R.001')
        check_and_remove('DEF-shin.R.001')
        check_and_remove('DEF-foot.R.001')

        check_and_parent('DEF-breast.L', 'DEF-spine.003')
        check_and_parent('DEF-breast.R', 'DEF-spine.003')
        check_and_parent('DEF-tail', 'DEF-spine')

        # Fix some odd parenting issues of failed constraints

        if "DEF-breast.R" in ob.data.edit_bones:
            constraint = ob.pose.bones["DEF-breast.R"].constraints.new(
                'COPY_TRANSFORMS'
            )
            constraint.target = ob
            constraint.subtarget = "breast.R"

        if "DEF-breast.L" in ob.data.edit_bones:
            constraint = ob.pose.bones["DEF-breast.L"].constraints.new(
                'COPY_TRANSFORMS'
            )
            constraint.target = ob
            constraint.subtarget = "breast.L"

        if "DEF-shoulder.R" in ob.data.edit_bones:
            constraint = ob.pose.bones["DEF-shoulder.R"].constraints.new(
                'COPY_TRANSFORMS'
            )
            constraint.target = ob
            constraint.subtarget = "shoulder.R"

        if "DEF-shoulder.L" in ob.data.edit_bones:
            constraint = ob.pose.bones["DEF-shoulder.L"].constraints.new(
                'COPY_TRANSFORMS'
            )
            constraint.target = ob
            constraint.subtarget = "shoulder.L"

        if "DEF-jaw" in ob.data.edit_bones:
            constraint = ob.pose.bones["DEF-jaw"].constraints.new(
                'COPY_TRANSFORMS'
            )
            constraint.target = ob
            constraint.subtarget = "jaw"

        if "DEF-eye.L" in ob.data.edit_bones:
            constraint = ob.pose.bones["DEF-eye.L"].constraints.new(
                'COPY_TRANSFORMS'
            )
            constraint.target = ob
            constraint.subtarget = "eye.L"

        if "DEF-eye.R" in ob.data.edit_bones:
            constraint = ob.pose.bones["DEF-eye.R"].constraints.new(
                'COPY_TRANSFORMS'
            )
            constraint.target = ob
            constraint.subtarget = "eye.R"

        bpy.ops.object.mode_set(mode='OBJECT')

        # Reparent bones based on the selected metarig
        reparent_bones_to_metarig_parents()

        # Hide all the uncommonly used controls

        collections_to_hide = [
            "Torso (Tweak)",
            "Arm.R (Tweak)",
            "Arm.L (Tweak)",
            "Leg.L (Tweak)",
            "Leg.R (Tweak)",
            "Fingers (Detail)",
            "Torso (Tweak)",
            "Fingers (Detail)",
            "Spine (Tweak)"
        ]



        for collection_name in collections_to_hide:
            if collection_name in ob.data.collections:
                ob.data.collections[collection_name].is_visible = False
            else:
                print(f"Collection '{collection_name}' not found.")

        bpy.ops.object.posemode_toggle()

        # Set IK_Stretch property to 0 for specified bones
        remove_all_drivers_and_stretch_constraints(ob)
        add_leaf_bones_for_fingers_and_toes(ob)
        rename_for_unreal(ob)
        remove_invalid_drivers_from_armature(ob)

        ob.data["last_rig_id"] = ob.data.get("rig_id")

        bpy.ops.object.mode_set(mode='OBJECT')

        # Set armature display mode to 'Wire'
        # ob.display_type = 'WIRE'

        # Name the converted rig "Armature" if that name is available
        existing_armature = bpy.data.objects.get("Armature")

        if existing_armature is None or existing_armature == ob:
            ob.name = "Armature"

        self.report({'INFO'}, 'Rigodotify rig is ready!')

        # Set armature viewport display to 'In Front'
        ob.show_in_front = True

        return {'FINISHED'}

def reparent_bones_to_metarig_parents():
    # Active armature = Godot rig
    godot_rig = bpy.context.active_object

    # Check if the active object is an armature
    if godot_rig is None or godot_rig.type != 'ARMATURE':
        print("Error: The active object is not an armature.")
        return

    # Any other selected armature = metarig
    selected_armatures = [
        obj for obj in bpy.context.selected_objects
        if obj.type == 'ARMATURE' and obj != godot_rig
    ]

    # Make sure exactly one other armature is selected
    if len(selected_armatures) != 1:
        print("Error: Select the Godot rig and exactly one metarig.")
        return

    metarig_armature = selected_armatures[0]

    print(f"Godot rig: {godot_rig.name}")
    print(f"Metarig: {metarig_armature.name}")

    # EDIT MODE IN GODOT RIG
    bpy.ops.object.mode_set(mode='EDIT')

    # Loop through each bone in the active armature
    print("START BONE LOOP")
    for bone in godot_rig.data.edit_bones:

        # Check if the parent bone name starts with "ORG-"
        # This means it is an extra bone
        if bone.parent:
            if bone.parent.name.startswith("ORG-"):

                # Check if the bone name starts with "DEF-"
                if bone.name.startswith("DEF-"):

                    # Remove the 'DEF-' prefix to match the
                    # corresponding bone name in the metarig
                    active_bone_name = bone.name[4:]

                    # Try to get the corresponding bone from the metarig
                    if active_bone_name in metarig_armature.data.bones:
                        print(f"Bone {active_bone_name} found in '{metarig_armature.name}'.")

                        metarig_bone_name = active_bone_name
                        metarig_bone = metarig_armature.data.bones[metarig_bone_name]

                        # Check the parent of the bone in the metarig
                        if metarig_bone.parent:
                            parent_bone_name = metarig_bone.parent.name

                            # Fix different bone names between rigs
                            if parent_bone_name == "spine.005":
                                parent_bone_name = "Head"

                            if parent_bone_name == "spine.004":
                                parent_bone_name = "neck_01"

                            if parent_bone_name == "spine":
                                parent_bone_name = "pelvis"

                            print(
                                f"PARENT OF {active_bone_name} = {parent_bone_name}."
                            )

                            parent_bone_name = "DEF-" + parent_bone_name

                            # Set the parent of the active armature's bone
                            # to match the metarig bone's parent
                            if parent_bone_name in godot_rig.data.bones:

                                active_bone = godot_rig.data.bones[bone.name]
                                parent_bone = godot_rig.data.edit_bones[parent_bone_name]

                                bone.parent = parent_bone

                                print(
                                    f"Reparented {bone.name} to {parent_bone_name}"
                                )

                                # Constraint the bone to its controller
                                constraint = godot_rig.pose.bones[
                                    bone.name
                                ].constraints.new('COPY_TRANSFORMS')

                                constraint.target = godot_rig
                                constraint.subtarget = bone.name[4:]

def register():
    #classes
    bpy.utils.register_class(GodotMecanim_Panel)
    bpy.utils.register_class(GodotMecanim_Convert2Godot)


def unregister():
    #classes
    bpy.utils.unregister_class(GodotMecanim_Panel)
    bpy.utils.unregister_class(GodotMecanim_Convert2Godot)

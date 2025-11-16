#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Blender Worker Script - выполняется внутри Blender (bpy)
Обрабатывает сцену согласно параметрам из JSON и экспортирует STL
"""
import sys
import json
from typing import Optional
import bpy
from pathlib import Path
from mathutils import Vector


def load_json_params(json_path: str) -> dict:
    """Загружает параметры из JSON файла"""
    with open(json_path, 'r', encoding='utf-8') as f:
        return json.load(f)


def find_object(name: str, required: bool = True) -> Optional[bpy.types.Object]:
    """Находит объект по имени"""
    obj = bpy.data.objects.get(name)
    if required and obj is None:
        raise ValueError(f"Required object not found: {name}")
    return obj


def get_sphere_diameter(sphere: bpy.types.Object) -> float:
    """Вычисляет диаметр сферы"""
    # Получаем масштабированные размеры
    dimensions = sphere.dimensions
    # Диаметр - максимальный размер
    diameter = max(dimensions.x, dimensions.y, dimensions.z)
    return diameter


def scale_object_to_diameter(obj: bpy.types.Object, target_diameter: float, is_cylinder: bool = False):
    """
    Изменяет размеры объекта до целевого диаметра путем изменения scale
    
    Args:
        obj: Объект Blender
        target_diameter: Целевой диаметр в метрах
        is_cylinder: Если True, изменяет только X и Y размеры (для цилиндров), 
                     если False, изменяет все размеры (для сфер)
    """
    # Убеждаемся, что объект активен
    bpy.context.view_layer.objects.active = obj
    
    # Получаем текущие размеры (уже с учетом scale)
    current_dimensions = obj.dimensions
    
    if is_cylinder:
        # Для цилиндров: изменяем только X и Y размеры, Z оставляем без изменений
        # Определяем текущий диаметр цилиндра в плоскости XY
        current_diameter_xy = max(current_dimensions.x, current_dimensions.y)
        current_z = current_dimensions.z
        
        if current_diameter_xy > 0:
            # Вычисляем коэффициент масштабирования для X и Y
            # dimensions = base_dimensions * scale, поэтому:
            # target_dimensions = current_dimensions * (target_diameter / current_diameter)
            scale_factor_xy = target_diameter / current_diameter_xy
            
            # Применяем масштабирование только к X и Y осям
            obj.scale.x = obj.scale.x * scale_factor_xy
            obj.scale.y = obj.scale.y * scale_factor_xy
            # Z оставляем без изменений (scale.z остается прежним)
            
            print(f"  Cylinder scaled: target diameter XY={target_diameter:.4f}m, Z={current_z:.4f}m (unchanged)")
            print(f"  New scale: X={obj.scale.x:.4f}, Y={obj.scale.y:.4f}, Z={obj.scale.z:.4f}")
        else:
            raise ValueError(f"Cannot scale cylinder: current diameter is 0 or negative")
    else:
        # Для сфер: изменяем все размеры одинаково
        current_diameter = max(current_dimensions.x, current_dimensions.y, current_dimensions.z)
        
        if current_diameter > 0:
            # Вычисляем коэффициент масштабирования для всех осей
            scale_factor = target_diameter / current_diameter
            
            # Применяем масштабирование ко всем осям
            obj.scale.x = obj.scale.x * scale_factor
            obj.scale.y = obj.scale.y * scale_factor
            obj.scale.z = obj.scale.z * scale_factor
            
            print(f"  Sphere scaled: target diameter={target_diameter:.4f}m")
            print(f"  New scale: X={obj.scale.x:.4f}, Y={obj.scale.y:.4f}, Z={obj.scale.z:.4f}")
        else:
            raise ValueError(f"Cannot scale sphere: current diameter is 0 or negative")


def apply_displace_modifier(sphere: bpy.types.Object, texture_path: str):
    """Применяет модификатор Displace с новой текстурой"""
    # Находим модификатор Displace
    displace_mod = None
    for mod in sphere.modifiers:
        if mod.type == 'DISPLACE':
            displace_mod = mod
            break
    
    if displace_mod is None:
        raise ValueError("Displace modifier not found on Sphere")
    
    # Загружаем текстуру
    try:
        # Загружаем изображение
        image = bpy.data.images.load(texture_path)
        
        # Если модификатор использует текстуру, обновляем её
        if displace_mod.texture:
            texture = displace_mod.texture
            if texture.type == 'IMAGE':
                texture.image = image
        else:
            # Создаем новую текстуру, если её нет
            texture = bpy.data.textures.new(name="DisplaceTexture", type='IMAGE')
            texture.image = image
            displace_mod.texture = texture
        
        # Применяем модификатор
        bpy.context.view_layer.objects.active = sphere
        bpy.ops.object.modifier_apply(modifier=displace_mod.name)
        
        print(f"Applied Displace modifier with texture: {texture_path}")
        
    except Exception as e:
        raise ValueError(f"Failed to apply Displace modifier: {str(e)}")


def boolean_difference(target_obj: bpy.types.Object, cut_obj: bpy.types.Object):
    """Выполняет булеву операцию DIFFERENCE"""
    bpy.context.view_layer.objects.active = target_obj
    
    # Добавляем булев модификатор
    bool_mod = target_obj.modifiers.new(name="BooleanDifference", type='BOOLEAN')
    bool_mod.operation = 'DIFFERENCE'
    bool_mod.object = cut_obj
    bool_mod.solver = 'EXACT'  # Или 'FAST' для более быстрых результатов
    
    # Применяем модификатор
    bpy.ops.object.modifier_apply(modifier=bool_mod.name)
    
    print(f"Applied Boolean Difference: {cut_obj.name}")


def boolean_union(target_obj: bpy.types.Object, union_obj: bpy.types.Object):
    """Выполняет булеву операцию UNION"""
    bpy.context.view_layer.objects.active = target_obj
    
    # Добавляем булев модификатор
    bool_mod = target_obj.modifiers.new(name="BooleanUnion", type='BOOLEAN')
    bool_mod.operation = 'UNION'
    bool_mod.object = union_obj
    bool_mod.solver = 'FAST'  # Используем FAST solver для лучшей производительности
    
    # Применяем модификатор
    bpy.ops.object.modifier_apply(modifier=bool_mod.name)
    
    print(f"Applied Boolean Union: {union_obj.name}")


def fix_mesh_normals(obj: bpy.types.Object):
    """Исправляет нормали меша"""
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode='OBJECT')


def process_litofan_scene(json_path: str):
    """Основная функция обработки сцены"""
    try:
        # Загружаем параметры
        params = load_json_params(json_path)
        print(f"Loaded parameters: {params}")
        
        # Получаем путь к выходному файлу из параметров
        output_path = params.get('output_file')
        if not output_path:
            raise ValueError("output_file not specified in parameters")
        
        # Загружаем сцену
        scene_path = params['scene_path']
        # Загружаем сцену (в background режиме текущая сцена будет пустой)
        bpy.ops.wm.open_mainfile(filepath=scene_path)
        print(f"Loaded scene: {scene_path}")
        
        # Проверяем единицы измерения (должны быть метры)
        unit_settings = bpy.context.scene.unit_settings
        if unit_settings.system != 'METRIC':
            print(f"Warning: Scene units are not METRIC, current: {unit_settings.system}")
        
        # Находим объекты
        sphere = find_object("Sphere", required=True)
        sphere_cut = find_object("Sphere_cut", required=True)
        holder = find_object("Holder_nightlamp", required=True)
        bottom_cut = find_object("Bottom_cut", required=True)
        top_cut = find_object("Top_cut", required=False)
        
        print("Found all required objects")
        
        # Получаем диаметр сферы
        sphere_diameter = params.get('sphere_diameter')
        if sphere_diameter is None:
            sphere_diameter = get_sphere_diameter(sphere_cut) # sphere_cut = sphere без модификатора Displace
        print(f"Sphere diameter: {sphere_diameter} m")
        
        # Вычисляем диаметр внутренней сферы
        inner_thickness = params['inner_thickness']
        sphere_cut_diameter = sphere_diameter - 2 * inner_thickness
        
        if sphere_cut_diameter <= 0:
            raise ValueError(f"Sphere_cut diameter must be > 0, got {sphere_cut_diameter}")
        
        print(f"Sphere_cut diameter: {sphere_cut_diameter} m")
        
        # Масштабируем Sphere_cut
        scale_object_to_diameter(sphere_cut, sphere_cut_diameter)
        print("Scaled Sphere_cut")
        
        # Применяем Displace модификатор
        texture_path = params['sphere_displace_texture_path']
        apply_displace_modifier(sphere, texture_path)
        
        # Булева операция: удаление Sphere_cut
        boolean_difference(sphere, sphere_cut)
        # fix_mesh_normals(sphere)
        
        # Булева операция: добавление Holder
        boolean_union(sphere, holder)
        # fix_mesh_normals(sphere)
        
        # Обработка Bottom_cut
        bottom_cut_diameter = params['bottom_cut_diameter']
        holder_size_x = holder.dimensions.x
        if bottom_cut_diameter > holder_size_x:
            print(f"Warning: bottom_cut_diameter ({bottom_cut_diameter}) > holder.size_x ({holder_size_x}), clamping")
            bottom_cut_diameter = holder_size_x
        
        scale_object_to_diameter(bottom_cut, bottom_cut_diameter, is_cylinder=True)
        
        # Логируем размеры Bottom_cut перед применением Boolean Difference
        bottom_cut_dimensions = bottom_cut.dimensions
        bottom_cut_actual_diameter = max(bottom_cut_dimensions.x, bottom_cut_dimensions.y, bottom_cut_dimensions.z)
        print(f"Bottom_cut dimensions before Boolean Difference:")
        print(f"  - Target diameter: {bottom_cut_diameter} m")
        print(f"  - Actual diameter: {bottom_cut_actual_diameter:.4f} m")
        print(f"  - Dimensions (X, Y, Z): ({bottom_cut_dimensions.x:.4f}, {bottom_cut_dimensions.y:.4f}, {bottom_cut_dimensions.z:.4f}) m")
        print(f"  - Scale: ({bottom_cut.scale.x:.4f}, {bottom_cut.scale.y:.4f}, {bottom_cut.scale.z:.4f})")
        
        boolean_difference(sphere, bottom_cut)
        # fix_mesh_normals(sphere)
        print("Applied Bottom_cut Boolean Difference")
        
        # Обработка Top_cut (опционально)
        top_cut_params = params.get('top_cut', {})
        if top_cut_params.get('enabled', False) and top_cut is not None:
            top_cut_diameter = top_cut_params.get('diameter', 0.3)
            if not (0.1 <= top_cut_diameter <= 1.0):
                print(f"Warning: top_cut_diameter ({top_cut_diameter}) out of range, clamping")
                top_cut_diameter = max(0.1, min(1.0, top_cut_diameter))
            
            scale_object_to_diameter(top_cut, top_cut_diameter, is_cylinder=True)
            
            # Логируем размеры Top_cut перед применением Boolean Difference
            top_cut_dimensions = top_cut.dimensions
            top_cut_actual_diameter = max(top_cut_dimensions.x, top_cut_dimensions.y, top_cut_dimensions.z)
            print(f"Top_cut dimensions before Boolean Difference:")
            print(f"  - Target diameter: {top_cut_diameter} m")
            print(f"  - Actual diameter: {top_cut_actual_diameter:.4f} m")
            print(f"  - Dimensions (X, Y, Z): ({top_cut_dimensions.x:.4f}, {top_cut_dimensions.y:.4f}, {top_cut_dimensions.z:.4f}) m")
            print(f"  - Scale: ({top_cut.scale.x:.4f}, {top_cut.scale.y:.4f}, {top_cut.scale.z:.4f})")
            
            boolean_difference(sphere, top_cut)
            # fix_mesh_normals(sphere)
            print("Applied Top_cut Boolean Difference")
        else:
            print("Top_cut is disabled, skipping")
        
        # Финальные проверки и подготовка к экспорту
        bpy.context.view_layer.objects.active = sphere
        bpy.ops.object.select_all(action='DESELECT')
        sphere.select_set(True)
        
        # Сохранение итоговой сцены в .blend файл (если требуется)
        blend_output_file = params.get('blend_output_file')
        if blend_output_file:
            try:
                print(f"Saving final scene to: {blend_output_file}")
                bpy.ops.wm.save_as_mainfile(filepath=blend_output_file)
                print(f"Scene saved successfully to: {blend_output_file}")
            except Exception as e:
                print(f"Warning: Failed to save blend file: {str(e)}", file=sys.stderr)
        
        # Экспорт STL
        export_scale = params.get('export_scale', 10.0)
        
        # Включаем аддон для экспорта STL (необходимо для Blender 4.0+)
        try:
            import addon_utils
            # Пробуем разные имена аддонов
            addon_names = ["io_mesh_stl", "io_scene_stl", "stl_export"]
            addon_enabled = False
            for addon_name in addon_names:
                try:
                    addon_utils.enable(addon_name, default_set=True, persistent=True)
                    print(f"STL export addon '{addon_name}' enabled")
                    addon_enabled = True
                    break
                except:
                    continue
            if not addon_enabled:
                print("Warning: Could not enable STL addon automatically")
        except Exception as e:
            print(f"Warning: Could not enable STL addon: {str(e)}")
        
        # Пытаемся экспортировать STL (поддержка разных версий Blender)
        export_success = False
        last_error = None
        
        # Метод 1: Новый API для Blender 4.0+ (wm.stl_export) - пробуем разные варианты параметров
        if not export_success:
            try:
                # Вариант 1: с полным набором параметров
                bpy.ops.wm.stl_export(
                    filepath=output_path,
                    check_existing=False,
                    filter_glob="*.stl",
                    use_selection=True,
                    global_scale=export_scale,
                    ascii=False
                )
                export_success = True
                print("Exported STL using wm.stl_export (Blender 4.0+)")
            except (AttributeError, RuntimeError, TypeError) as e:
                last_error = str(e)
                print(f"wm.stl_export (variant 1) failed: {str(e)}")
                
                # Вариант 2: с минимальным набором параметров
                if not export_success:
                    try:
                        bpy.ops.wm.stl_export(
                            filepath=output_path,
                            use_selection=True,
                            global_scale=export_scale
                        )
                        export_success = True
                        print("Exported STL using wm.stl_export (minimal params)")
                    except Exception as e2:
                        last_error = str(e2)
                        print(f"wm.stl_export (variant 2) failed: {str(e2)}")
        
        # Метод 2: Старый API (Blender 2.8-3.x)
        if not export_success:
            try:
                bpy.ops.export_mesh.stl(
                    filepath=output_path,
                    use_selection=True,
                    global_scale=export_scale
                )
                export_success = True
                print("Exported STL using export_mesh.stl (Blender 2.8-3.x)")
            except (AttributeError, RuntimeError) as e:
                last_error = str(e)
                print(f"export_mesh.stl not available: {str(e)}")
        
        # Метод 3: Прямой экспорт через bmesh (резервный метод)
        if not export_success:
            try:
                import bmesh
                import struct
                
                print("Using direct mesh export method...")
                
                # Получаем меш объекта
                mesh = sphere.data
                # Создаем копию меша для экспорта
                bm = bmesh.new()
                bm.from_mesh(mesh)
                
                # Применяем трансформации объекта
                bm.transform(sphere.matrix_world)
                
                # Масштабируем
                from mathutils import Matrix
                scale_matrix = Matrix.Scale(export_scale, 4)
                bm.transform(scale_matrix)
                
                # Убеждаемся, что меш в правильном состоянии
                bm.faces.ensure_lookup_table()
                bm.verts.ensure_lookup_table()
                
                # Экспортируем в STL формат
                with open(output_path, 'wb') as f:
                    # Заголовок STL (80 байт)
                    header = b'STL exported from Blender - Litofan App' + b'\x00' * 43
                    f.write(header[:80])
                    
                    # Конвертируем все грани в треугольники (STL требует только треугольники)
                    bmesh.ops.triangulate(bm, faces=bm.faces)
                    bm.faces.ensure_lookup_table()
                    
                    # Все грани теперь треугольные
                    triangles = list(bm.faces)
                    
                    # Количество треугольников
                    num_triangles = len(triangles)
                    f.write(struct.pack('<I', num_triangles))
                    
                    # Записываем треугольники
                    for face in triangles:
                        # Нормаль грани
                        normal = face.normal
                        # Вершины (всегда 3, так как мы триангулировали)
                        verts = list(face.verts)
                        
                        # Нормаль
                        f.write(struct.pack('<fff', float(normal.x), float(normal.y), float(normal.z)))
                        
                        # Вершины (всегда 3 вершины)
                        for vert in verts:
                            f.write(struct.pack('<fff', float(vert.co.x), float(vert.co.y), float(vert.co.z)))
                        
                        # Атрибут байт (обычно 0)
                        f.write(struct.pack('<H', 0))
                
                bm.free()
                export_success = True
                print("Exported STL using direct mesh export (bmesh)")
            except Exception as e:
                last_error = str(e)
                print(f"Failed to export using direct method: {str(e)}")
                import traceback
                traceback.print_exc()
        
        if not export_success:
            error_msg = f"Failed to export STL. Last error: {last_error}"
            print(error_msg, file=sys.stderr)
            raise ValueError(error_msg)
        
        print(f"Exported STL to: {output_path}")
        print("Processing completed successfully")
        
        return 0
        
    except Exception as e:
        print(f"Error: {str(e)}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    # Обработка аргументов командной строки
    # Blender передает аргументы после -- в sys.argv
    # Формат: blender --background --python script.py -- arg1 arg2 ...
    
    try:
        # Находим индекс "--" в аргументах
        if "--" in sys.argv:
            args_start = sys.argv.index("--") + 1
            args = sys.argv[args_start:]
        else:
            # Если "--" нет, берем все аргументы кроме первого (путь к скрипту)
            args = sys.argv[1:]
        
        if len(args) < 1:
            print("Error: Missing required argument: json_path", file=sys.stderr)
            print("Usage: blender --background --python blender_worker.py -- <json_path>", file=sys.stderr)
            sys.exit(1)
        
        json_path = args[0]
        
        # Проверяем существование файла
        if not Path(json_path).exists():
            print(f"Error: JSON file not found: {json_path}", file=sys.stderr)
            sys.exit(1)
        
        exit_code = process_litofan_scene(json_path)
        sys.exit(exit_code)
        
    except Exception as e:
        print(f"Fatal error: {str(e)}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)


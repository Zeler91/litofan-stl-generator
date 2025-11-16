#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Скрипт для создания структуры проекта и перемещения .blend файлов
"""
import os
import shutil
from pathlib import Path

# Создаем структуру папок
base_path = Path("litofan_app")

directories = [
    "app/resources",
    "blender_scripts/templates",
    "exports",
    "tests",
    "temp",
    "logs"
]

print("Creating directory structure...")
for directory in directories:
    dir_path = base_path / directory
    dir_path.mkdir(parents=True, exist_ok=True)
    print(f"  Created: {dir_path}")

# Перемещаем .blend файлы
print("\nMoving .blend files to templates...")
blend_files = [
    "Happy_new_year.blend",
    "sphere (12cm).blend",
    "sphere_v3(9cm).blend"
]

templates_dir = base_path / "blender_scripts" / "templates"
for blend_file in blend_files:
    source = Path(blend_file)
    if source.exists():
        destination = templates_dir / source.name
        shutil.move(str(source), str(destination))
        print(f"  Moved: {source} -> {destination}")
    else:
        print(f"  Warning: {blend_file} not found, skipping...")

print("\nProject structure setup completed!")


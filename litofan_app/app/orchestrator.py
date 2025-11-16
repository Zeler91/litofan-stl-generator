#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Orchestrator - основной модуль для запуска Blender и обработки задач
"""
# ИЗМЕНЕНИЕ: Добавлены импорты json, tempfile, os и asdict
import json
import subprocess
import tempfile
import os # Для удаления временного файла
import uuid
from pathlib import Path
from typing import Dict, Optional, Tuple
from dataclasses import dataclass, asdict

from .logger_config import get_logger
from .file_manager import FileManager


logger = get_logger("orchestrator")


@dataclass
class ProcessingParams:
    """Параметры для обработки литофана"""
    scene_path: str
    output_dir: str
    base_name: str
    sphere_displace_texture_path: str
    inner_thickness: float
    sphere_diameter: Optional[float] = None
    bottom_cut_diameter: float = 0.5
    top_cut: Dict = None
    export_scale: float = 10.0
    export_selection_only: bool = True
    save_blend_file: bool = False
    request_id: Optional[str] = None
    
    def __post_init__(self):
        if self.top_cut is None:
            self.top_cut = {"enabled": False, "diameter": 0.3}
        if self.request_id is None:
            self.request_id = str(uuid.uuid4())


class Orchestrator:
    """Оркестратор для запуска Blender и обработки задач"""
    
    def __init__(self, blender_exe_path: Path, file_manager: Optional[FileManager] = None, template_path: Optional[Path] = None):
        """
        Инициализация Orchestrator
        
        Args:
            blender_exe_path: Путь к исполняемому файлу Blender
            file_manager: Менеджер файлов. Если None, создается новый
            template_path: Путь к директории с шаблонами или к одному .blend файлу.
        """
        self.blender_exe_path = Path(blender_exe_path)
        self.file_manager = file_manager or FileManager()
        self.template_path = template_path 
        
        if not self.blender_exe_path.exists():
            raise FileNotFoundError(f"Blender executable not found: {blender_exe_path}")
    
    def validate_params(self, params: ProcessingParams) -> Tuple[bool, str]:
        """Проверяет валидность параметров"""
        if not Path(params.scene_path).exists():
            return False, "Файл сцены не найден"
        if not Path(params.sphere_displace_texture_path).exists():
            logger.warning(f"Файл текстуры не найден: {params.sphere_displace_texture_path}")
            # return False, "Текстура displacement не найдена" # Ослабляем для отладки
        return True, ""
    
    def get_available_templates(self) -> list:
        """Получает список доступных шаблонов сцен из файла или папки"""
        templates = []
        if self.template_path and self.template_path.exists():
            if self.template_path.is_dir():
                for file_path in self.template_path.glob("*.blend"):
                    templates.append(str(file_path))
            elif self.template_path.is_file() and self.template_path.suffix.lower() == ".blend":
                templates.append(str(self.template_path))
        
        return templates
    
    # ИЗМЕНЕНИЕ: Метод process_litofan полностью переписан для использования JSON
    def process_litofan(self, params: ProcessingParams) -> Tuple[bool, Optional[str], Optional[Path]]:
        """Обрабатывает литофан с использованием JSON-конфига"""
        
        temp_json_path = None
        try:
            # 1. Проверяем параметры
            is_valid, error_msg = self.validate_params(params)
            if not is_valid:
                return False, error_msg, None
            
            # 2. Определяем полные пути для worker'а
            output_dir = Path(params.output_dir)
            output_dir.mkdir(parents=True, exist_ok=True)
            
            # Полный путь к .stl
            output_stl_path = output_dir / f"{params.base_name}.stl"
            
            # Полный путь к .blend (если нужно)
            output_blend_path = None
            if params.save_blend_file:
                output_blend_path = output_dir / f"{params.base_name}_{params.request_id[:8]}.blend"
            
            # 3. Готовим словарь параметров для JSON
            # Он должен точно соответствовать тому, что ожидает blender_worker.py
            params_dict = asdict(params)
            
            # Добавляем/переопределяем пути, которые ожидает worker
            params_dict['output_file'] = str(output_stl_path)
            params_dict['blend_output_file'] = str(output_blend_path) if output_blend_path else None
            
            # 4. Создаем временный JSON-файл с явной кодировкой UTF-8
            # (Это и есть исправление вашей ошибки)
            with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', delete=False, suffix='.json') as f:
                json.dump(params_dict, f, indent=2, ensure_ascii=False)
                temp_json_path = f.name
            
            logger.info(f"Создан временный JSON-конфиг: {temp_json_path}")
            
            # 5. Собираем команду для Blender
            # Определяем путь к blender_worker.py (он лежит в /blender_scripts)
            # __file__ -> app/orchestrator.py
            # .parent -> app/
            # .parent -> litofan_app/
            # / "blender_scripts" / "blender_worker.py"
            worker_script_path = Path(__file__).parent.parent / "blender_scripts" / "blender_worker.py"
            
            if not worker_script_path.exists():
                raise FileNotFoundError(f"Не найден скрипт worker'а: {worker_script_path}")
            
            blender_cmd = [
                str(self.blender_exe_path),
                "--background",
                "--python", 
                str(worker_script_path),
                "--",
                temp_json_path # <-- Передаем ТОЛЬКО путь к JSON
            ]
            
            # 6. Запускаем процесс
            logger.info(f"Запуск Blender с командой: {' '.join(blender_cmd)}")
            
            # ИЗМЕНЕНИЕ: Добавляем 'encoding' и 'errors' для обработки вывода Blender
            result = subprocess.run(
                blender_cmd, 
                capture_output=True, 
                text=True, 
                cwd=Path(__file__).parent, 
                encoding='utf-8', 
                errors='replace' # Заменяет некорректные символы, чтобы 'decode' не падал
            )
            
            if result.returncode != 0:
                logger.error(f"Ошибка выполнения Blender:\nSTDOUT: {result.stdout}\nSTDERR: {result.stderr}")
                return False, f"Ошибка выполнения Blender: {result.stderr}", None
            
            logger.info(f"Blender STDOUT: {result.stdout}")
            
            # 7. Проверяем результат
            if not output_stl_path.exists():
                logger.error(f"Blender отработал, но файл {output_stl_path} не создан.")
                return False, f"Ошибка Blender: выходной файл не создан. \nSTDOUT: {result.stdout}\nSTDERR: {result.stderr}", None
                
            return True, None, output_stl_path
            
        except Exception as e:
            logger.error(f"Ошибка при обработке: {str(e)}", exc_info=True)
            return False, str(e), None
        
        finally:
            # 8. Удаляем временный JSON-файл
            if temp_json_path and Path(temp_json_path).exists():
                try:
                    os.remove(temp_json_path)
                    logger.info(f"Удален временный JSON-конфиг: {temp_json_path}")
                except Exception as e:
                    logger.warning(f"Не удалось удалить временный файл {temp_json_path}: {e}")
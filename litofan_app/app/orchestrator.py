#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Orchestrator - основной модуль для запуска Blender и обработки задач
"""
import json
import subprocess
import tempfile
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
    
    def __init__(self, blender_exe_path: Path, file_manager: Optional[FileManager] = None):
        """
        Инициализация Orchestrator
        
        Args:
            blender_exe_path: Путь к исполняемому файлу Blender
            file_manager: Менеджер файлов. Если None, создается новый
        """
        self.blender_exe_path = Path(blender_exe_path)
        self.file_manager = file_manager or FileManager()
        # temp папка в корне проекта litofan_app
        project_root = Path(__file__).parent.parent
        self.temp_dir = project_root / "temp"
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        
        # Проверяем наличие Blender
        if not self.blender_exe_path.exists():
            raise FileNotFoundError(f"Blender executable not found: {blender_exe_path}")
    
    def validate_params(self, params: ProcessingParams) -> Tuple[bool, Optional[str]]:
        """
        Валидирует параметры обработки
        
        Args:
            params: Параметры для валидации
            
        Returns:
            Tuple (is_valid, error_message)
        """
        # Проверяем существование сцены
        if not Path(params.scene_path).exists():
            return False, f"Scene file not found: {params.scene_path}"
        
        # Проверяем существование текстуры
        if not Path(params.sphere_displace_texture_path).exists():
            return False, f"Texture file not found: {params.sphere_displace_texture_path}"
        
        # Проверяем диапазон толщины
        if not (0.1 <= params.inner_thickness <= 0.5):
            return False, f"inner_thickness must be between 0.1 and 0.5, got {params.inner_thickness}"
        
        # Проверяем диаметр нижнего выреза
        if params.bottom_cut_diameter < 0:
            return False, f"bottom_cut_diameter must be >= 0, got {params.bottom_cut_diameter}"
        
        # Проверяем верхний вырез
        if params.top_cut.get("enabled", False):
            top_diameter = params.top_cut.get("diameter", 0.3)
            if not (0.1 <= top_diameter <= 1.0):
                return False, f"top_cut diameter must be between 0.1 and 1.0, got {top_diameter}"
        
        # Проверяем возможность записи в папку экспорта
        if not self.file_manager.check_write_permission():
            return False, f"Cannot write to export directory: {self.file_manager.get_export_dir()}"
        
        return True, None
    
    def create_request_json(self, params: ProcessingParams) -> Path:
        """
        Создает временный JSON файл с параметрами запроса
        
        Args:
            params: Параметры обработки
            
        Returns:
            Path к созданному JSON файлу
        """
        json_path = self.temp_dir / f"request_{params.request_id}.json"
        
        # Конвертируем dataclass в dict
        params_dict = asdict(params)
        
        # Записываем JSON
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(params_dict, f, indent=2, ensure_ascii=False)
        
        logger.info(f"Created request JSON: {json_path}")
        return json_path
    
    def create_request_json_from_dict(self, params_dict: dict) -> Path:
        """
        Создает временный JSON файл из словаря параметров
        
        Args:
            params_dict: Словарь параметров
            
        Returns:
            Path к созданному JSON файлу
        """
        request_id = params_dict.get('request_id', str(uuid.uuid4()))
        json_path = self.temp_dir / f"request_{request_id}.json"
        
        # Записываем JSON
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(params_dict, f, indent=2, ensure_ascii=False)
        
        logger.info(f"Created request JSON: {json_path}")
        return json_path
    
    def process_litofan(self, params: ProcessingParams) -> Tuple[bool, Optional[str], Optional[Path]]:
        """
        Обрабатывает литофан: запускает Blender и выполняет экспорт
        
        Args:
            params: Параметры обработки
            
        Returns:
            Tuple (success, error_message, output_file_path)
        """
        # Валидация параметров
        is_valid, error_msg = self.validate_params(params)
        if not is_valid:
            return False, error_msg, None
        
        # Генерируем имя выходного файла
        output_filename = self.file_manager.get_safe_filename(params.base_name, "stl")
        params.output_dir = str(self.file_manager.get_export_dir())
        
        # Генерируем имя для .blend файла (если требуется сохранение)
        blend_output_file = None
        if params.save_blend_file:
            blend_output_file = self.file_manager.get_safe_filename(params.base_name, "blend")
        
        # Добавляем путь к выходному файлу в параметры
        params_dict = asdict(params)
        params_dict['output_file'] = str(output_filename)
        if blend_output_file:
            params_dict['blend_output_file'] = str(blend_output_file)
        else:
            params_dict['blend_output_file'] = None
        
        # Создаем JSON с параметрами
        json_path = self.create_request_json_from_dict(params_dict)
        
        # Путь к скрипту Blender
        blender_worker_script = Path(__file__).parent.parent / "blender_scripts" / "blender_worker.py"
        if not blender_worker_script.exists():
            return False, f"Blender worker script not found: {blender_worker_script}", None
        
        # Формируем команду для запуска Blender
        cmd = [
            str(self.blender_exe_path),
            "--background",
            "--python", str(blender_worker_script),
            "--",  # Аргументы после -- передаются в Python скрипт
            str(json_path)
        ]
        
        logger.info(f"Starting Blender process: {' '.join(cmd)}")
        
        try:
            # Запускаем Blender
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding='utf-8',
                errors='replace'
            )
            
            # Читаем вывод в реальном времени
            stdout_lines = []
            stderr_lines = []
            
            while True:
                output = process.stdout.readline()
                if output == '' and process.poll() is not None:
                    break
                if output:
                    stdout_lines.append(output.strip())
                    logger.info(f"Blender stdout: {output.strip()}")
            
            # Читаем ошибки
            stderr = process.stderr.read()
            if stderr:
                stderr_lines = stderr.split('\n')
                for line in stderr_lines:
                    if line.strip():
                        logger.error(f"Blender stderr: {line.strip()}")
            
            # Ждем завершения процесса
            return_code = process.poll()
            
            if return_code != 0:
                error_msg = f"Blender process failed with return code {return_code}"
                if stderr_lines:
                    error_msg += f"\nErrors: {' '.join(stderr_lines[:5])}"
                return False, error_msg, None
            
            # Проверяем, что файл создан
            if not output_filename.exists():
                return False, f"Output file was not created: {output_filename}", None
            
            # Проверяем размер файла
            if output_filename.stat().st_size == 0:
                return False, f"Output file is empty: {output_filename}", None
            
            logger.info(f"Successfully created STL file: {output_filename}")
            return True, None, output_filename
            
        except Exception as e:
            error_msg = f"Error running Blender: {str(e)}"
            logger.error(error_msg, exc_info=True)
            return False, error_msg, None
        finally:
            # Удаляем временный JSON файл (опционально, можно оставить для отладки)
            # json_path.unlink()
            pass
    
    def get_available_templates(self) -> list[Path]:
        """
        Получает список доступных шаблонов сцен
        
        Returns:
            Список путей к .blend файлам
        """
        templates_dir = Path(__file__).parent.parent / "blender_scripts" / "templates"
        if not templates_dir.exists():
            return []
        
        templates = list(templates_dir.glob("*.blend"))
        return templates


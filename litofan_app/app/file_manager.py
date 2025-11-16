#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
File Manager - управление путями и именами файлов экспорта
"""
import os
from pathlib import Path
from typing import Optional


class FileManager:
    """Управление файлами экспорта с автоматическим индексированием"""
    
    def __init__(self, base_export_dir: Optional[Path] = None):
        """
        Инициализация FileManager
        
        Args:
            base_export_dir: Базовая папка для экспорта. Если None, используется ./exports/
        """
        if base_export_dir is None:
            # Используем папку exports относительно корня проекта
            script_dir = Path(__file__).parent.parent
            base_export_dir = script_dir / "exports"
        
        self.base_export_dir = Path(base_export_dir)
        self.base_export_dir.mkdir(parents=True, exist_ok=True)
    
    def get_safe_filename(self, base_name: str, extension: str = "stl") -> Path:
        """
        Генерирует безопасное имя файла с автоматическим индексированием
        
        Args:
            base_name: Базовое имя файла (без расширения)
            extension: Расширение файла (по умолчанию 'stl')
            
        Returns:
            Path к файлу с уникальным именем
        """
        # Очищаем имя файла от недопустимых символов
        safe_base = self._sanitize_filename(base_name)
        
        # Пытаемся найти свободное имя с индексом
        index = 1
        while True:
            filename = f"{safe_base}_{index:03d}.{extension}"
            filepath = self.base_export_dir / filename
            
            if not filepath.exists():
                return filepath
            
            index += 1
            
            # Защита от бесконечного цикла (максимум 9999 файлов)
            if index > 9999:
                raise ValueError(f"Too many files with base name '{safe_base}'")
    
    def _sanitize_filename(self, filename: str) -> str:
        """
        Очищает имя файла от недопустимых символов
        
        Args:
            filename: Исходное имя файла
            
        Returns:
            Очищенное имя файла
        """
        # Удаляем недопустимые символы для Windows/Linux
        invalid_chars = '<>:"/\\|?*'
        for char in invalid_chars:
            filename = filename.replace(char, '_')
        
        # Удаляем ведущие и завершающие пробелы и точки
        filename = filename.strip(' .')
        
        # Если имя пустое, используем дефолтное
        if not filename:
            filename = "litofan_export"
        
        return filename
    
    def check_write_permission(self) -> bool:
        """
        Проверяет возможность записи в папку экспорта
        
        Returns:
            True если запись возможна, False иначе
        """
        try:
            test_file = self.base_export_dir / ".write_test"
            test_file.touch()
            test_file.unlink()
            return True
        except (OSError, PermissionError):
            return False
    
    def get_export_dir(self) -> Path:
        """
        Возвращает путь к папке экспорта
        
        Returns:
            Path к папке экспорта
        """
        return self.base_export_dir
    
    def set_export_dir(self, new_dir: Path) -> bool:
        """
        Устанавливает новую папку экспорта
        
        Args:
            new_dir: Новый путь к папке экспорта
            
        Returns:
            True если папка установлена успешно, False иначе
        """
        try:
            new_dir = Path(new_dir)
            new_dir.mkdir(parents=True, exist_ok=True)
            
            # Проверяем возможность записи
            test_file = new_dir / ".write_test"
            test_file.touch()
            test_file.unlink()
            
            self.base_export_dir = new_dir
            return True
        except (OSError, PermissionError):
            return False


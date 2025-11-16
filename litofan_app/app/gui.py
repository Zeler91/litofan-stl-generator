#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
GUI Application - главное окно приложения для создания литофанов
"""
import sys
from pathlib import Path
from typing import Optional
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QSlider, QDoubleSpinBox, QComboBox, QCheckBox,
    QLineEdit, QTextEdit, QProgressBar, QFileDialog, QMessageBox,
    QGroupBox, QSpinBox
)
from PySide6.QtCore import Qt, QThread, Signal, QSettings
from PySide6.QtGui import QPixmap, QImage

from app.orchestrator import Orchestrator, ProcessingParams
from app.file_manager import FileManager
from app.logger_config import get_logger


logger = get_logger("gui")


class ProcessingThread(QThread):
    """Поток для обработки литофана в фоне"""
    processing_finished = Signal(bool, str, object)  # success, error_msg, output_path (object вместо Optional[Path] для Qt)
    log_message = Signal(str)
    
    def __init__(self, orchestrator: Orchestrator, params: ProcessingParams):
        super().__init__()
        self.orchestrator = orchestrator
        self.params = params
    
    def run(self):
        """Запускает обработку"""
        try:
            self.log_message.emit("Starting processing...")
            success, error_msg, output_path = self.orchestrator.process_litofan(self.params)
            self.processing_finished.emit(success, error_msg or "", output_path)
        except Exception as e:
            self.log_message.emit(f"Error: {str(e)}")
            self.processing_finished.emit(False, str(e), None)


class LitofanMainWindow(QMainWindow):
    """Главное окно приложения"""
    
    def __init__(self):
        super().__init__()
        self.settings = QSettings("LitofanApp", "LitofanGenerator")
        self.orchestrator: Optional[Orchestrator] = None
        self.file_manager = FileManager()
        self.processing_thread: Optional[ProcessingThread] = None
        
        self.init_ui()
        self.load_settings()
        # ИЗМЕНЕНИЕ: check_blender_path() теперь вызывается из load_settings()
        # self.check_blender_path() 
    
    def init_ui(self):
        """Инициализация интерфейса"""
        self.setWindowTitle("Litofan Generator")
        self.setMinimumSize(800, 900)
        
        # Центральный виджет
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        
        # === Группа выбора сцены ===
        scene_group = QGroupBox("Сцена Blender")
        scene_layout = QVBoxLayout()
        
        # Выбор шаблона
        template_layout = QHBoxLayout()
        template_layout.addWidget(QLabel("Шаблон сцены:"))
        self.combo_template = QComboBox()
        self.combo_template.currentTextChanged.connect(self.on_template_changed)
        template_layout.addWidget(self.combo_template)
        
        # ИЗМЕНЕНИЕ: Кнопка "Выбрать .blend" заменена на "Задать источник..."
        self.btn_select_template_source = QPushButton("Задать источник...")
        self.btn_select_template_source.clicked.connect(self.select_template_source)
        template_layout.addWidget(self.btn_select_template_source)
        
        scene_layout.addLayout(template_layout)
        
        self.label_scene_path = QLabel("Не выбрано")
        scene_layout.addWidget(self.label_scene_path)
        
        scene_group.setLayout(scene_layout)
        main_layout.addWidget(scene_group)
        
        # === Группа текстуры ===
        texture_group = QGroupBox("Текстура Displacement")
        texture_layout = QVBoxLayout()
        
        texture_select_layout = QHBoxLayout()
        self.btn_select_texture = QPushButton("Выбрать текстуру")
        self.btn_select_texture.clicked.connect(self.select_texture_file)
        texture_select_layout.addWidget(self.btn_select_texture)
        
        self.label_texture_path = QLabel("Не выбрано")
        texture_select_layout.addWidget(self.label_texture_path)
        texture_layout.addLayout(texture_select_layout)
        
        texture_group.setLayout(texture_layout)
        main_layout.addWidget(texture_group)
        
        # === Группа параметров ===
        params_group = QGroupBox("Параметры")
        params_layout = QVBoxLayout()
        
        # Толщина стенки
        thickness_layout = QHBoxLayout()
        thickness_layout.addWidget(QLabel("Минимальная толщина стенки (см):"))
        self.slider_thickness = QSlider(Qt.Horizontal)
        self.slider_thickness.setMinimum(10)  # 0.1 * 100
        self.slider_thickness.setMaximum(50)  # 0.5 * 100
        self.slider_thickness.setValue(15)  # 0.15
        self.slider_thickness.valueChanged.connect(self.on_thickness_changed)
        thickness_layout.addWidget(self.slider_thickness)
        
        self.spinbox_thickness = QDoubleSpinBox()
        self.spinbox_thickness.setMinimum(0.1)
        self.spinbox_thickness.setMaximum(0.5)
        self.spinbox_thickness.setSingleStep(0.01)
        self.spinbox_thickness.setValue(0.15)
        self.spinbox_thickness.setDecimals(2)
        self.spinbox_thickness.valueChanged.connect(self.on_thickness_spinbox_changed)
        thickness_layout.addWidget(self.spinbox_thickness)
        params_layout.addLayout(thickness_layout)
        
        # Диаметр нижнего выреза
        bottom_cut_layout = QHBoxLayout()
        bottom_cut_layout.addWidget(QLabel("Диаметр Bottom_cut (см):"))
        self.spinbox_bottom_cut = QDoubleSpinBox()
        self.spinbox_bottom_cut.setMinimum(0.0)
        self.spinbox_bottom_cut.setMaximum(10.0)
        self.spinbox_bottom_cut.setSingleStep(0.01)
        self.spinbox_bottom_cut.setValue(3.0)
        self.spinbox_bottom_cut.setDecimals(2)
        bottom_cut_layout.addWidget(self.spinbox_bottom_cut)
        params_layout.addLayout(bottom_cut_layout)
        
        # Верхний вырез
        top_cut_layout = QHBoxLayout()
        self.checkbox_top_cut = QCheckBox("Использовать Top_cut")
        self.checkbox_top_cut.toggled.connect(self.on_top_cut_toggled)
        top_cut_layout.addWidget(self.checkbox_top_cut)
        params_layout.addLayout(top_cut_layout)
        
        top_cut_diameter_layout = QHBoxLayout()
        top_cut_diameter_layout.addWidget(QLabel("Диаметр Top_cut (см):"))
        self.spinbox_top_cut = QDoubleSpinBox()
        self.spinbox_top_cut.setMinimum(0.1)
        self.spinbox_top_cut.setMaximum(1.0)
        self.spinbox_top_cut.setSingleStep(0.01)
        self.spinbox_top_cut.setValue(0.3)
        self.spinbox_top_cut.setDecimals(2)
        self.spinbox_top_cut.setEnabled(False)
        top_cut_diameter_layout.addWidget(self.spinbox_top_cut)
        params_layout.addLayout(top_cut_diameter_layout)
        
        params_group.setLayout(params_layout)
        main_layout.addWidget(params_group)
        
        # === Группа экспорта ===
        export_group = QGroupBox("Экспорт")
        export_layout = QVBoxLayout()
        
        # Имя файла
        filename_layout = QHBoxLayout()
        filename_layout.addWidget(QLabel("Имя файла:"))
        self.lineedit_filename = QLineEdit()
        self.lineedit_filename.setPlaceholderText("Имя файла (без расширения)")
        filename_layout.addWidget(self.lineedit_filename)
        export_layout.addLayout(filename_layout)
        
        # Папка экспорта
        export_dir_layout = QHBoxLayout()
        export_dir_layout.addWidget(QLabel("Папка экспорта:"))
        self.label_export_dir = QLabel(str(self.file_manager.get_export_dir()))
        export_dir_layout.addWidget(self.label_export_dir)
        
        self.btn_select_export_dir = QPushButton("Выбрать папку")
        self.btn_select_export_dir.clicked.connect(self.select_export_dir)
        export_dir_layout.addWidget(self.btn_select_export_dir)
        export_layout.addLayout(export_dir_layout)
        
        # Опции экспорта
        export_options_layout = QHBoxLayout()
        self.checkbox_save_blend = QCheckBox("Сохранить итоговый .blend файл")
        self.checkbox_save_blend.setToolTip("Сохранить обработанную сцену в .blend файл для отладки")
        export_options_layout.addWidget(self.checkbox_save_blend)
        export_layout.addLayout(export_options_layout)
        
        export_group.setLayout(export_layout)
        main_layout.addWidget(export_group)
        
        # === Кнопка создания ===
        self.btn_create_stl = QPushButton("Создать STL")
        self.btn_create_stl.setStyleSheet("font-weight: bold; font-size: 14px; padding: 10px;")
        self.btn_create_stl.clicked.connect(self.create_stl)
        main_layout.addWidget(self.btn_create_stl)
        
        # === Прогресс и логи ===
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 0)  # Неопределенный прогресс
        self.progress_bar.setVisible(False)
        main_layout.addWidget(self.progress_bar)
        
        self.label_status = QLabel("Готов к работе")
        main_layout.addWidget(self.label_status)
        
        log_group = QGroupBox("Логи")
        log_layout = QVBoxLayout()
        self.textedit_logs = QTextEdit()
        self.textedit_logs.setReadOnly(True)
        self.textedit_logs.setMaximumHeight(200)
        log_layout.addWidget(self.textedit_logs)
        log_group.setLayout(log_layout)
        main_layout.addWidget(log_group)
        
        # ИЗМЕНЕНИЕ: Загрузка шаблонов теперь происходит в 'load_settings'
        # self.load_templates()
    
    # ИЗМЕНЕНИЕ: Метод полностью переписан
    def load_templates(self):
        """Загружает список доступных шаблонов из Orchestrator"""
        self.combo_template.clear()
        
        if self.orchestrator:
            templates = self.orchestrator.get_available_templates()
            
            if not templates:
                self.combo_template.addItem("Шаблоны не найдены", None)
                self.combo_template.setEnabled(False)
            else:
                for template in templates:
                    self.combo_template.addItem(Path(template).name, str(template))
                
                # Блокируем, если только один шаблон (т.е. выбран файл)
                if len(templates) == 1:
                    self.combo_template.setEnabled(False)
                else:
                    self.combo_template.setEnabled(True)
        else:
            self.combo_template.addItem("Источник не задан", None)
            self.combo_template.setEnabled(False)

    
    def on_template_changed(self, text):
        """Обработчик изменения шаблона"""
        if text:
            template_path = self.combo_template.currentData()
            if template_path:
                self.label_scene_path.setText(template_path)
                # Автоматически устанавливаем имя файла
                base_name = Path(template_path).stem
                self.lineedit_filename.setText(base_name)
            else:
                # ИЗМЕНЕНИЕ: Очистка, если данных нет
                self.label_scene_path.setText("Не выбрано")
    
    # ИЗМЕНЕНИЕ: Метод 'select_scene_file' удален
    
    # ИЗМЕНЕНИЕ: Добавлен новый метод для выбора источника
    def select_template_source(self):
        """Выбирает путь к директории с шаблонами или к одному .blend файлу"""
        choice = QMessageBox.question(
            self, 
            "Выбор источника шаблонов", 
            "Вы хотите выбрать один .blend файл?\n\n(Нажмите 'Нет' для выбора папки с шаблонами)",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        
        path_str = ""
        if choice == QMessageBox.StandardButton.Yes:
            path_str, _ = QFileDialog.getOpenFileName(self, "Выберите .blend файл шаблона", "", "Blender Files (*.blend)")
        else:
            path_str = QFileDialog.getExistingDirectory(self, "Выберите директорию с шаблонами")
        
        if path_str:
            self.settings.setValue("template_path", path_str) # Сохраняем
            self.log_message(f"Источник шаблонов установлен: {path_str}")
            self.setup_orchestrator_and_load_templates() # Перезагружаем

    def select_texture_file(self):
        """Выбор файла текстуры"""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Выберите текстуру displacement",
            "",
            "Image Files (*.png *.jpg *.jpeg *.exr);;All Files (*)"
        )
        if file_path:
            self.label_texture_path.setText(file_path)
    
    def select_export_dir(self):
        """Выбор папки экспорта"""
        dir_path = QFileDialog.getExistingDirectory(
            self,
            "Выберите папку экспорта",
            str(self.file_manager.get_export_dir())
        )
        if dir_path:
            if self.file_manager.set_export_dir(Path(dir_path)):
                self.label_export_dir.setText(dir_path)
            else:
                QMessageBox.warning(self, "Ошибка", "Не удалось установить папку экспорта")
    
    def on_thickness_changed(self, value):
        """Обработчик изменения слайдера толщины"""
        thickness = value / 100.0
        self.spinbox_thickness.setValue(thickness)
    
    def on_thickness_spinbox_changed(self, value):
        """Обработчик изменения спинбокса толщины"""
        self.slider_thickness.setValue(int(value * 100))
    
    def on_top_cut_toggled(self, checked):
        """Обработчик изменения чекбокса Top_cut"""
        self.spinbox_top_cut.setEnabled(checked)
    
    # ИЗМЕНЕНИЕ: Логика перенесена в 'setup_orchestrator_and_load_templates'
    def check_blender_path(self):
        """Проверяет и запрашивает путь к Blender"""
        blender_path = self.settings.value("blender_path", "")
        if not blender_path or not Path(blender_path).exists():
            self.request_blender_path()
        else:
            # Путь есть, просто настраиваемся
            self.setup_orchestrator_and_load_templates()
    
    def request_blender_path(self):
        """Запрашивает путь к Blender у пользователя"""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Укажите путь к исполняемому файлу Blender",
            "",
            "Executable Files (*.exe);;All Files (*)"
        )
        if file_path:
            # ИЗМЕНЕНИЕ: Сохраняем и вызываем общую настройку
            self.settings.setValue("blender_path", file_path)
            self.setup_orchestrator_and_load_templates()
        else:
            # ИЗМЕНЕНИЕ: Если пользователь отменил, все равно запускаем настройку
            # (она покажет, что Blender не настроен)
            self.setup_orchestrator_and_load_templates()

    # ИЗМЕНЕНИЕ: Добавлен новый метод для централизованной настройки
    def setup_orchestrator_and_load_templates(self):
        """Инициализирует Orchestrator и загружает шаблоны на основе сохраненных путей"""
        blender_path = self.settings.value("blender_path", "")
        template_path = self.settings.value("template_path", "")
        
        if not blender_path or not Path(blender_path).exists():
            self.log_message("Путь к Blender не задан или неверен.")
            self.orchestrator = None
            self.load_templates() # Обновит UI (покажет "Источник не задан")
            return

        if not template_path or not Path(template_path).exists():
            self.log_message("Путь к шаблонам не задан или неверен.")
            self.orchestrator = None # Оркестратор можно создать, но он не найдет шаблонов
            self.load_templates() # Обновит UI (покажет "Источник не задан")
            return
            
        try:
            self.orchestrator = Orchestrator(
                Path(blender_path), 
                self.file_manager, 
                template_path=Path(template_path)
            )
            self.log_message("Orchestrator успешно настроен.")
        except Exception as e:
            self.orchestrator = None
            self.log_message(f"Ошибка инициализации Orchestrator: {str(e)}")
            QMessageBox.critical(self, "Ошибка", f"Не удалось инициализировать Orchestrator: {str(e)}")
        
        self.load_templates() # Загружаем шаблоны в любом случае (даже если orchestrator=None)

    def create_stl(self):
        """Создает STL файл"""
        if self.orchestrator is None:
            QMessageBox.warning(self, "Ошибка", "Настройка не завершена. Проверьте путь к Blender и источник шаблонов.")
            # ИЗМЕНЕНИЕ: Проверяем оба пути
            self.check_blender_path() 
            if not self.settings.value("template_path"):
                self.select_template_source()
            return
        
        # Получаем параметры из UI
        # ИЗМЕНЕНИЕ: Получаем путь из 'currentData'
        scene_path = self.combo_template.currentData()
        if not scene_path or not Path(scene_path).exists():
            QMessageBox.warning(self, "Ошибка", "Выберите корректный файл сцены из списка.")
            return
        
        texture_path = self.label_texture_path.text()
        if texture_path == "Не выбрано" or not Path(texture_path).exists():
            QMessageBox.warning(self, "Ошибка", "Выберите текстуру displacement")
            return
        
        base_name = self.lineedit_filename.text().strip()
        if not base_name:
            base_name = Path(scene_path).stem
        
        # Создаем параметры
        params = ProcessingParams(
            scene_path=scene_path,
            output_dir=str(self.file_manager.get_export_dir()),
            base_name=base_name,
            sphere_displace_texture_path=texture_path,
            inner_thickness=self.spinbox_thickness.value(),
            bottom_cut_diameter=self.spinbox_bottom_cut.value(),
            top_cut={
                "enabled": self.checkbox_top_cut.isChecked(),
                "diameter": self.spinbox_top_cut.value()
            },
            export_scale=10.0,
            export_selection_only=True,
            save_blend_file=self.checkbox_save_blend.isChecked()
        )
        
        # Сохраняем параметры для использования в обработчике завершения
        self._last_params = params
        
        # Валидация
        is_valid, error_msg = self.orchestrator.validate_params(params)
        if not is_valid:
            QMessageBox.warning(self, "Ошибка валидации", error_msg)
            return
        
        # Запускаем обработку в отдельном потоке
        self.btn_create_stl.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.label_status.setText("Обработка...")
        self.log_message("Начало обработки...")
        
        self.processing_thread = ProcessingThread(self.orchestrator, params)
        self.processing_thread.processing_finished.connect(self.on_processing_finished)
        self.processing_thread.log_message.connect(self.log_message)
        self.processing_thread.start()
    
    def on_processing_finished(self, success: bool, error_msg: str, output_path):
        """Обработчик завершения обработки"""
        self.btn_create_stl.setEnabled(True)
        self.progress_bar.setVisible(False)
        
        if success:
            # Преобразуем output_path в Path объект, если это строка или уже Path
            if output_path:
                if isinstance(output_path, str):
                    output_path_obj = Path(output_path)
                elif isinstance(output_path, Path):
                    output_path_obj = output_path
                else:
                    output_path_obj = Path(str(output_path))
            else:
                output_path_obj = None
            
            if output_path_obj:
                status_text = f"Успешно! Файл создан: {output_path_obj.name}"
                message = f"STL файл успешно создан:\n{output_path_obj}"
                
                # Проверяем, был ли сохранен .blend файл
                if hasattr(self, '_last_params') and self._last_params.save_blend_file:
                    # Ищем .blend файл с тем же базовым именем
                    base_name = self._last_params.base_name
                    export_dir = output_path_obj.parent
                    blend_files = list(export_dir.glob(f"{base_name}*.blend"))
                    
                    if blend_files:
                        # Берем самый новый файл (скорее всего последний созданный)
                        blend_file = max(blend_files, key=lambda p: p.stat().st_mtime)
                        status_text += f"\n.blend файл: {blend_file.name}"
                        message += f"\n\n.blend файл создан:\n{blend_file}"
                        self.log_message(f".blend файл создан: {blend_file}")
                
                self.label_status.setText(status_text)
                self.log_message(f"STL файл создан: {output_path_obj}")
                message += "\n\nОткрыть папку?"
                
                reply = QMessageBox.question(
                    self,
                    "Успех",
                    message,
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
                )
                if reply == QMessageBox.StandardButton.Yes:
                    import platform
                    import subprocess
                    system = platform.system()
                    if system == "Windows":
                        import os
                        os.startfile(output_path_obj.parent)
                    elif system == "Darwin":  # macOS
                        subprocess.Popen(["open", str(output_path_obj.parent)])
                    else:  # Linux
                        subprocess.Popen(["xdg-open", str(output_path_obj.parent)])
            else:
                self.label_status.setText("Успешно, но путь к файлу не определен")
                self.log_message("Обработка завершена успешно")
        else:
            self.label_status.setText(f"Ошибка: {error_msg}")
            self.log_message(f"Ошибка: {error_msg}")
            QMessageBox.critical(self, "Ошибка", f"Не удалось создать STL:\n{error_msg}")
    
    def log_message(self, message: str):
        """Добавляет сообщение в лог"""
        self.textedit_logs.append(message)
        logger.info(message)
    
    # ИЗМЕНЕНИЕ: Метод 'load_settings' теперь выполняет настройку
    def load_settings(self):
        """Загружает настройки и инициализирует Orchestrator"""
        self.log_message("Загрузка настроек...")
        self.setup_orchestrator_and_load_templates()
        
        # Проверяем, что все настроено, если нет - запрашиваем
        if not self.settings.value("blender_path"):
            self.log_message("Путь к Blender не найден. Запрос...")
            self.request_blender_path()
        elif not self.settings.value("template_path"):
            self.log_message("Источник шаблонов не найден. Запрос...")
            self.select_template_source()
    
    def closeEvent(self, event):
        """Обработчик закрытия окна"""
        if self.processing_thread and self.processing_thread.isRunning():
            reply = QMessageBox.question(
                self,
                "Подтверждение",
                "Обработка еще выполняется. Завершить приложение?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if reply == QMessageBox.StandardButton.Yes:
                self.processing_thread.terminate()
                event.accept()
            else:
                event.ignore()
        else:
            event.accept()


def main():
    """Точка входа в приложение"""
    app = QApplication(sys.argv)
    app.setApplicationName("Litofan Generator")
    
    window = LitofanMainWindow()
    window.show()
    
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
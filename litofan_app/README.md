# Litofan App

Настольное приложение для генерации литофанов через Blender.

## Требования

- Python 3.10+
- Blender 3.x или 4.x
- PySide6
- appdirs

## Установка

1. Установите Python 3.10 или выше
2. Установите Blender и запомните путь к исполняемому файлу:
   - Windows: `C:\Program Files\Blender Foundation\Blender 4.x\blender.exe`
   - Linux: `/usr/bin/blender` или путь к установленному Blender
   - macOS: `/Applications/Blender.app/Contents/MacOS/Blender`

3. Установите зависимости Python:
```bash
pip install -r requirements.txt
```

## Настройка

При первом запуске приложение запросит путь к исполняемому файлу Blender.

## Использование

1. Переместите .blend файлы в папку `blender_scripts/templates/` (или используйте скрипт `setup_project.py`)

2. Запустите приложение:
```bash
cd litofan_app
python -m app.gui
```

Или:
```bash
python -m litofan_app
```

2. Выберите шаблон сцены (.blend файл) из папки `blender_scripts/templates/`
3. Выберите текстуру displacement (PNG/JPG/EXR)
4. Настройте параметры:
   - Минимальная толщина стенки (0.1 - 0.5 м)
   - Диаметр нижнего выреза
   - Использование верхнего выреза и его диаметр
5. Нажмите "Создать STL"

## Структура проекта

```
litofan_app/
├── app/                      # основной код GUI и orchestrator
│   ├── gui.py
│   ├── orchestrator.py
│   ├── file_manager.py
│   ├── logger_config.py
│   └── resources/
├── blender_scripts/
│   ├── blender_worker.py      # запускается внутри Blender (bpy)
│   └── templates/             # готовые .blend сцены (типы литофанов)
├── exports/                   # папка дефолтного экспорта
├── tests/
└── README.md
```

## Конвенции имен объектов в Blender сценах

Объекты в шаблон-сценах должны иметь следующие точные имена:
- `Sphere` - основная сфера
- `Sphere_cut` - внутренняя сфера для выреза
- `Holder_nightlamp` - держатель
- `Bottom_cut` - нижний вырез
- `Top_cut` - верхний вырез (опционально)

Модификатор Displace должен присутствовать на Sphere.

## Экспорт

Экспортированные STL файлы сохраняются в папке `exports/` с автоматическим индексированием имен (например, `litofan_sphere_001.stl`, `litofan_sphere_002.stl`).

Масштаб экспорта: 10 (перевод из метров в сантиметры для 3D печати).

## Лицензия

[Указать лицензию]


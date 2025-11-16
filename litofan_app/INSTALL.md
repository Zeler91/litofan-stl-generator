# Инструкция по установке

## Шаг 1: Установка Python

1. Скачайте и установите Python 3.10 или выше с [python.org](https://www.python.org/downloads/)
2. При установке убедитесь, что отмечена опция "Add Python to PATH"

## Шаг 2: Установка Blender

1. Скачайте и установите Blender 3.x или 4.x с [blender.org](https://www.blender.org/download/)
2. Запомните путь к исполняемому файлу:
   - Windows: `C:\Program Files\Blender Foundation\Blender 4.x\blender.exe`
   - Linux: `/usr/bin/blender` (или путь к установленному Blender)
   - macOS: `/Applications/Blender.app/Contents/MacOS/Blender`

## Шаг 3: Установка зависимостей

1. Откройте терминал/командную строку в папке проекта
2. Создайте виртуальное окружение (рекомендуется):
```bash
python -m venv venv
```

3. Активируйте виртуальное окружение:
   - Windows: `venv\Scripts\activate`
   - Linux/macOS: `source venv/bin/activate`

4. Установите зависимости:
```bash
pip install -r requirements.txt
```

## Шаг 4: Настройка проекта

1. Переместите .blend файлы шаблонов в папку `blender_scripts/templates/`
   - Можно использовать скрипт `setup_project.py` из корневой папки

2. При первом запуске приложение запросит путь к исполняемому файлу Blender

## Шаг 5: Запуск приложения

```bash
python -m app.gui
```

## Решение проблем

### Blender не найден
- Убедитесь, что путь к Blender указан правильно
- На Windows путь должен заканчиваться на `blender.exe`
- На Linux/macOS путь должен указывать на исполняемый файл `blender`

### Ошибки импорта модулей
- Убедитесь, что виртуальное окружение активировано
- Переустановите зависимости: `pip install -r requirements.txt --force-reinstall`

### Ошибки при обработке сцены
- Убедитесь, что в .blend файле есть все необходимые объекты с правильными именами:
  - Sphere
  - Sphere_cut
  - Holder_nightlamp
  - Bottom_cut
  - Top_cut (опционально)
- Проверьте, что на объекте Sphere есть модификатор Displace


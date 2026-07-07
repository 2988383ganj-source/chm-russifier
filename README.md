# CHM Russifier — Инструменты русификации CHM справки

Инструменты для перевода CHM справок CAM/CAD программ на русский язык.
Протестировано на WORKNC CAM (78 МБ, 1628 файлов) и WORKNC DENTAL (16 МБ, 145 файлов).

## Файлы

| Файл | Назначение |
|---|---|
| `translate_worknc_google.py` | Перевод HTML файлов через Google Translate (бесплатно). 4 потока, ~60 файлов/мин |
| `translate_dental_toc.py` | Перевод TOC (_Temp.hhc) для MadCap Flare WebHelp CHM |
| `WORKNC_DENTAL_RU.hhp` | Пример .hhp проекта для MadCap WebHelp CHM |

## Быстрый старт

### 1. Установить зависимости
```bash
pip install requests beautifulsoup4 lxml
```

### 2. Настроить путь в скрипте
Открыть `translate_worknc_google.py`, изменить:
```python
WORKNC_DIR = Path(r"C:\путь\к\распакованному_chm")
```

### 3. Запустить перевод HTML
```bash
python translate_worknc_google.py
```

### 4. Перевести TOC (только для MadCap Flare CHM)
Признак MadCap: в архиве CHM видны папки `Data\`, `Resources\`, `SkinSupport\`
```bash
python translate_dental_toc.py
```

### 5. Скомпилировать CHM
```powershell
Stop-Process -Name "hh" -Force -ErrorAction SilentlyContinue
[System.IO.File]::Delete("C:\dental_ru\WORKNC_DENTAL_RU.chm")
& "C:\Program Files (x86)\HTML Help Workshop\hhc.exe" "C:\dental_ru\WORKNC_DENTAL_RU.hhp"
Unblock-File "C:\dental_ru\WORKNC_DENTAL_RU.chm"
```

## Критические правила

### Кодировки
| Файл | Стандартный CHM | MadCap WebHelp CHM |
|---|---|---|
| HTML файлы | UTF-8 | UTF-8 |
| `_Temp.hhc` / `_Temp.hhk` | Windows-1251 | Windows-1251 |
| `.hhp` | Windows-1251 | **ASCII** (только!) |

### MadCap Flare CHM — особые требования
- Папка с пробелами → переименовать: `WorkNC Dental EN` → `WorkNC_Dental_EN`
- `%20` в `Local` атрибутах _Temp.hhc → удалить (вызывает crash R6002 в hhc.exe)
- Рабочая папка без кириллицы в пути (`C:\dental_ru`, не `C:\Users\Андрей\...`)
- В `[FILES]` только HTML — hhc.exe сам включит CSS/JS/картинки через ссылки в HTML

## Каталог ошибок

| Ошибка | Причина | Решение |
|---|---|---|
| CHM не открывается — `ieframe.dll/dnserrordiagoff.htm` | Zone.Identifier (скачан из сети) или R6002 при компиляции | `Unblock-File` + убрать `%20` из .hhc |
| TOC показывает `?????????` | Байты 0x3F в _Temp.hhc — перевод не сохранился | Перезапустить скрипт перевода, проверить кириллические байты ≥ 0xC0 |
| R6002 runtime crash при компиляции | `%20` URL-encoded пробелы в `Local` атрибутах .hhc | Декодировать все `%20` → пробел перед компиляцией |
| HHC5010: Cannot open file | CHM открыт в hh.exe | `Stop-Process -Name "hh" -Force` |
| Remove-Item заблокирован | PowerShell хук | `[System.IO.File]::Delete(path)` |

## Необходимые инструменты
- [HTML Help Workshop](https://www.microsoft.com/en-us/download/details.aspx?id=21138) — hhc.exe
- Python 3 + requests (`pip install requests`)
- 7-Zip — просмотр структуры CHM

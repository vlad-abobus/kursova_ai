# 📚 Генератор курсовой работы

<p align="center">
  <img src="https://img.shields.io/badge/python-3.10%2B-blue?logo=python&logoColor=white">
  <img src="https://img.shields.io/badge/GUI-customtkinter-teal?logo=qt&logoColor=white">
  <img src="https://img.shields.io/badge/API-OpenRouter-8A2BE2?logo=openai&logoColor=white">
  <img src="https://img.shields.io/badge/export-DOCX-green?logo=microsoftword&logoColor=white">
  <img src="https://img.shields.io/badge/license-MIT-lightgrey">
</p>

<p align="center">
  Сделал тут програмку типа ИИ-агента для написания курсовой/дипломной работы.
</p>

---

##  Возможности

| | |
|---|---|
|  **AI-генерация плана** | Структура работы с главами и подразделами |
|  **Пораздельная запись** | Введение, главы, заключение, список литературы |
|  **AI-вычитка** | Опциональная редактура текста нейросетью |
|  **Экспорт в DOCX** | Оформление по ГОСТ, титульная страница |
|  **3 языка** | Русский, украинский, казахский |
|  **Прогресс-бар** | Отслеживание генерации в реальном времени |
|  **Счётчик запусков** | Статистика использования приложения |

##  Быстрый старт

<p>Запусти сразу .exe файл и впиши свой API ключ из openrouter в .txt</p>


<p>Или попробуй сразу </p>
```bash
# 1. Установите зависимости
pip install -r requirements.txt

# 2. Добавьте API-ключ (файл apikey.txt в корне)
echo "sk-or-v1-..." > apikey.txt

# 3. Запустите
python main.py
```

## 🔧 Настройка

### 📁 API-ключ

Приоритет загрузки: `apikey.txt` → переменная окружения `OPENROUTER_API_KEY`

###  Переменные окружения

| Переменная | По умолч. | Описание |
|---|---|---|
| `COURSEWORK_LANG` | `ru` | Язык интерфейса (`ru` / `uk` / `kz`) |
| `COURSEWORK_WRITER_MAX_TOKENS` | `3000` | Макс. токенов на раздел |
| `COURSEWORK_EDITOR_MAX_TOKENS` | `1500` | Макс. токенов на вычитку |
| `COURSEWORK_REFERENCES_MAX_TOKENS` | `1500` | Макс. токенов на список литературы |
| `COURSEWORK_USE_AI_EDITOR` | `0` | AI-вычитка (`0` = выкл, `1` = вкл) |
| `COURSEWORK_MAX_TOKENS_CAP` | — | Жёсткий лимит токенов |

###  Данные для титульной страницы

| Переменная | По умолч. |
|---|---|
| `COURSEWORK_UNIVERSITY` | Национальный университет |
| `COURSEWORK_FACULTY` | Факультет |
| `COURSEWORK_DEPARTMENT` | Кафедра |
| `COURSEWORK_DISCIPLINE` | Дисциплина |
| `COURSEWORK_STUDENT` | ПИБ студента |
| `COURSEWORK_GROUP` | Группа |
| `COURSEWORK_SUPERVISOR` | ПИБ преподавателя |
| `COURSEWORK_CITY` | Город |
| `COURSEWORK_YEAR` | 2026 |

##  Использование

```
1️⃣  Выбери язык, введите тему и требования
    ↓
2️⃣  Нажми «Сгенерировать план» — AI создаст структуру
    ↓
3️⃣  Нажми «Запустить генерацию» — AI пишет текст по разделам
    ↓
4️⃣  Нажми «Экспорт в DOCX» — готовый документ
```

## 📂 Структура проекта

```
 KursovaAI
├──  main.py                  # Точка входа, GUI
├──  config.py                # Настройки, подгрузка API-ключа
├──  apikey.txt               # API-ключ OpenRouter
├──  requirements.txt          # Зависимости
├──  counter.json              # Счётчик запусков
├──  progress.json             # План и текст работы
│
├──  core/
│   ├──  planner.py            # Генерация плана
│   └──  writer.py             # Пораздельная генерация
│
├──  utils/
│   ├──  api_budget.py         # Контроль лимитов OpenRouter
│   ├──  counter.py            # Счётчик запусков
│   ├──  docx_exporter.py      # Экспорт в DOCX
│   ├──  state_manager.py      # Управление состоянием
│   ├──  text_cleaner.py       # Очистка текста
│   └──  academic_editor.py    # AI-вычитка
│
└── названия_курсовой.docx     # Сгенерированная работа
```

## 🛠️ Требования

- Python 3.10+
- openai>=1.0
- python-docx>=1.2
- customtkinter>=6.0


# Pulsea - API абонементов фитнес-клуба

Тестовое задание.

Стек: Python 3.13, FastAPI, Pydantic, SQLAlchemy, SQLite, pytest.

## Запуск приложения

Создание виртуального окружения:

```bash
python -m venv .venv
```

Активация окружения (Windows PowerShell):

```powershell
.\.venv\Scripts\Activate.ps1
```

Установка зависимостей:

```bash
pip install -r requirements.txt
```

Запуск приложения:

```bash
uvicorn main:app --reload
```

Документация Swagger: http://127.0.0.1:8000/docs

База данных и тарифы создаются автоматически при первом запуске.

## Запуск тестов

```bash
python -m pytest
```

## Примеры запросов

### Регистрация клиента

`POST /clients`

```json
{
    "name": "Иван",
    "phone": "+79991234567"
}
```

### Покупка абонемента

`POST /clients/1/memberships`

```json
{
    "plan_id": 2
}
```

### Отметка посещения

`POST /clients/1/visits`
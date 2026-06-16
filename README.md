# 2FA Service

Сервис двухфакторной аутентификации с поддержкой **TOTP** (RFC 6238) и **push-уведомлений** через Firebase Cloud Messaging.

**Стек:** Python 3.12 · FastAPI · Redis · Firebase Admin SDK · Docker

---

## Архитектура

```
[Клиент / Веб-приложение]
         │  HTTP REST
         ▼
    [FastAPI сервис]
     ├── /auth/register        ← регистрация, генерация TOTP-секрета
     ├── /auth/totp/verify     ← проверка 6-значного кода
     ├── /auth/push/send       ← отправка push-уведомления
     ├── /auth/push/verify     ← проверка кода из push
     ├── /auth/demo/...        ← только в демо-режиме
     └── /admin/devices/...    ← управление устройствами
         │                │
      [Redis]        [Firebase FCM]
   (секреты,         (push на телефон)
    сессии,
    rate-limit)
```

---

## Быстрый старт

### 1. Обычный запуск (с Firebase)

```bash
cp .env.example .env
# Заполните ENCRYPTION_KEY и FIREBASE_CREDENTIALS_PATH в .env
# Поместите firebase-credentials.json в корень проекта

docker compose up --build
```

### 2. Демо-режим (без интернета, без Firebase)

```bash
docker compose -f docker-compose.yml -f docker-compose.demo.yml up --build
```

В демо-режиме вместо реального push код сохраняется в Redis
и доступен через `GET /auth/demo/pending-push/{user_id}`.

---

## API

Swagger UI доступен по адресу: **http://localhost:8000/docs**

| Метод | Путь | Описание |
|-------|------|----------|
| POST | `/auth/register` | Регистрация, получение QR-кода |
| POST | `/auth/totp/verify` | Проверка TOTP-кода |
| POST | `/auth/push/send` | Отправить push на устройство |
| POST | `/auth/push/verify` | Проверить код из push |
| GET  | `/auth/demo/pending-push/{user_id}` | Посмотреть push-код (только демо) |
| GET  | `/admin/devices/{user_id}` | Список устройств |
| POST | `/admin/devices/add` | Добавить устройство |
| DELETE | `/admin/devices/remove` | Удалить устройство |
| DELETE | `/admin/users/{user_id}` | Удалить пользователя |
| GET  | `/health` | Статус сервиса |

---

## Переменные окружения

| Переменная | Описание | Пример |
|-----------|----------|--------|
| `REDIS_URL` | Адрес Redis | `redis://localhost:6379` |
| `ENCRYPTION_KEY` | 64-символьный hex (32 байта AES-256) | `python -c "import secrets; print(secrets.token_hex(32))"` |
| `FIREBASE_CREDENTIALS_PATH` | Путь к JSON сервисного аккаунта Firebase | `firebase-credentials.json` |
| `DEMO_MODE` | Демо-режим без Firebase | `true` / `false` |

---

## Безопасность

- **AES-256-GCM** — шифрование TOTP-секретов в Redis
- **Replay-защита** — использованный OTP-код блокируется на 30 секунд
- **Rate limiting** — не более 5 попыток в минуту на пользователя
- **Случайный nonce** — каждое шифрование уникально

---

## Тесты

```bash
pip install -r requirements.txt
pytest -v --cov=app --cov-report=term-missing
```

---

## Локальный запуск без Docker

```bash
pip install -r requirements.txt
export ENCRYPTION_KEY=$(python -c "import secrets; print(secrets.token_hex(32))")
export DEMO_MODE=true
uvicorn app.main:app --reload
```

Redis должен быть запущен отдельно: `docker run -p 6379:6379 redis:7-alpine`

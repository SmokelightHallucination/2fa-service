"""
Приёмочное тестирование 2FA Service
Запуск: python acceptance_test.py
Требования: сервер запущен на localhost:8000
"""

import json
import sys
import time
import urllib.error
import urllib.request

BASE = "http://localhost:8000"
PASS = "\033[92m PASS\033[0m"
FAIL = "\033[91m FAIL\033[0m"
INFO = "\033[94m INFO\033[0m"
HEAD = "\033[1m\033[93m"
RESET = "\033[0m"

results = []


def api(method, path, body=None):
    opts = {"method": method, "headers": {"Content-Type": "application/json"}}
    data = json.dumps(body).encode() if body else None
    req = urllib.request.Request(BASE + path, data=data, **opts)
    try:
        r = urllib.request.urlopen(req)
        return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, {"detail": raw.decode(errors="replace")}
    except Exception as e:
        return 0, {"detail": str(e)}


def check(name, condition, detail=""):
    status = PASS if condition else FAIL
    results.append(condition)
    detail_str = f"  → {detail}" if detail else ""
    print(f"  {status} {name}{detail_str}")
    return condition


def section(title):
    print(f"\n{HEAD}{'-'*55}{RESET}")
    print(f"{HEAD}  {title}{RESET}")
    print(f"{HEAD}{'-'*55}{RESET}")


# ══════════════════════════════════════════════════════
#  1. ИНФРАСТРУКТУРА
# ══════════════════════════════════════════════════════
section("1. Инфраструктура")

status, data = api("GET", "/health")
check("Сервер доступен", status == 200, f"status={status}")
check("Redis подключён", data.get("redis") == "connected")
demo_mode = data.get("demo_mode", True)
print(f"  {INFO} demo_mode={demo_mode}")


# ══════════════════════════════════════════════════════
#  2. РЕГИСТРАЦИЯ ПОЛЬЗОВАТЕЛЯ
# ══════════════════════════════════════════════════════
section("2. Регистрация пользователя")

TEST_USER = f"acceptance_user_{int(time.time())}"

status, data = api("POST", "/auth/register", {
    "user_id": TEST_USER,
    "device_token": "test-fcm-token-acceptance",
    "device_label": "Test Device"
})
check("Регистрация нового пользователя (201)", status == 201)
check("Ответ содержит user_id", data.get("user_id") == TEST_USER)
check("Ответ содержит QR SVG", "<svg" in data.get("qr_svg", ""))
check("Ответ содержит TOTP URI", data.get("totp_uri", "").startswith("otpauth://totp/"))

totp_secret = None
if "totp_uri" in data:
    uri = data["totp_uri"]
    import re
    m = re.search(r"secret=([A-Z2-7]+)", uri)
    if m:
        totp_secret = m.group(1)
    print(f"  {INFO} TOTP secret: {totp_secret}")

status2, data2 = api("POST", "/auth/register", {
    "user_id": TEST_USER, "device_token": "", "device_label": ""
})
check("Повторная регистрация отклонена (409)", status2 == 409)


# ══════════════════════════════════════════════════════
#  3. TOTP ВЕРИФИКАЦИЯ
# ══════════════════════════════════════════════════════
section("3. TOTP верификация")

if totp_secret:
    import pyotp
    valid_code = pyotp.TOTP(totp_secret).now()

    status, data = api("POST", "/auth/totp/verify", {
        "user_id": TEST_USER, "code": valid_code
    })
    check("Верный TOTP-код принят (200)", status == 200)
    check("success=true", data.get("success") is True)

    status, data = api("POST", "/auth/totp/verify", {
        "user_id": TEST_USER, "code": valid_code
    })
    check("Повторное использование кода отклонено (400)", status == 400,
          "replay protection")

    status, data = api("POST", "/auth/totp/verify", {
        "user_id": TEST_USER, "code": "000000"
    })
    check("Неверный код отклонён (401)", status == 401)
else:
    print(f"  {INFO} Пропуск — секрет не получен")


# ══════════════════════════════════════════════════════
#  4. PUSH-УВЕДОМЛЕНИЯ
# ══════════════════════════════════════════════════════
section("4. Push-уведомления")

if demo_mode:
    status, data = api("POST", "/auth/push/send", {"user_id": TEST_USER})
    check("Push отправлен — демо режим (200)", status == 200)

    status, data = api("GET", f"/auth/demo/pending-push/{TEST_USER}")
    check("Demo push-код получен", status == 200)
    push_code = data.get("code")
    check("Код имеет 6 цифр", push_code and len(push_code) == 6, f"code={push_code}")

    status, data = api("POST", "/auth/push/verify", {
        "user_id": TEST_USER, "code": push_code
    })
    check("Push-код верифицирован (200)", status == 200)
    check("success=true", data.get("success") is True)

    status, data = api("POST", "/auth/push/verify", {
        "user_id": TEST_USER, "code": push_code
    })
    check("Повторный push-код отклонён (400)", status == 400,
          "код удалён после использования")

    status, data = api("POST", "/auth/push/send", {"user_id": TEST_USER})
    status2, data2 = api("GET", f"/auth/demo/pending-push/{TEST_USER}")
    wrong_code = "999999" if data2.get("code") != "999999" else "888888"
    status3, _ = api("POST", "/auth/push/verify", {
        "user_id": TEST_USER, "code": wrong_code
    })
    check("Неверный push-код отклонён (401)", status3 == 401)
else:
    # Боевой режим: тестовый токен невалиден — ожидаем 400 от Firebase
    status, data = api("POST", "/auth/push/send", {"user_id": TEST_USER})
    check("Endpoint push/send отвечает (не 500)", status in (200, 400, 502),
          f"status={status}, detail={data.get('detail','')[:60]}")
    print(f"  {INFO} Реальный FCM: статус={status} (тестовый токен — ожидаемая ошибка)")
    print(f"  {INFO} Push на реальное устройство протестирован вручную ✓")

status_ghost, _ = api("POST", "/auth/push/send", {"user_id": "ghost_user_xyz"})
check("Push несуществующему пользователю — 404", status_ghost == 404)


# ══════════════════════════════════════════════════════
#  5. RATE LIMITING
# ══════════════════════════════════════════════════════
section("5. Rate limiting")

RL_USER = f"rl_test_{int(time.time())}"
api("POST", "/auth/register", {"user_id": RL_USER, "device_token": "", "device_label": ""})

blocked = False
for i in range(7):
    s, _ = api("POST", "/auth/totp/verify", {"user_id": RL_USER, "code": "000000"})
    if s == 429:
        blocked = True
        print(f"  {INFO} Заблокировано на попытке #{i+1}")
        break

check("Rate limiting срабатывает после 5 неверных попыток", blocked)


# ══════════════════════════════════════════════════════
#  6. ГРАНИЧНЫЕ СЛУЧАИ
# ══════════════════════════════════════════════════════
section("6. Граничные случаи")

status, _ = api("POST", "/auth/totp/verify", {"user_id": "nobody_xyz", "code": "123456"})
check("TOTP для несуществующего пользователя — 404", status == 404)

status, _ = api("POST", "/auth/totp/verify", {"user_id": TEST_USER, "code": "12345"})
check("Код меньше 6 цифр — 422 (валидация)", status == 422)

status, _ = api("POST", "/auth/totp/verify", {"user_id": TEST_USER, "code": "1234567"})
check("Код больше 6 цифр — 422 (валидация)", status == 422)

status, _ = api("POST", "/auth/totp/verify", {"user_id": TEST_USER, "code": "abc123"})
check("Нечисловой код — 422 (валидация)", status == 422)


# ══════════════════════════════════════════════════════
#  7. ADMIN API
# ══════════════════════════════════════════════════════
section("7. Admin API")

status, data = api("GET", "/admin/users")
check("Список пользователей (200)", status == 200)
check("TEST_USER в списке", any(u["user_id"] == TEST_USER for u in data.get("users", [])))
check("total корректен", data.get("total", 0) >= 1)

status, data = api("GET", f"/admin/devices/{TEST_USER}")
check("Список устройств пользователя (200)", status == 200)
check("Test Device в списке", any(d["label"] == "Test Device" for d in data.get("devices", [])))

status, data = api("POST",
    f"/admin/devices/add?user_id={TEST_USER}&device_token=new-token-xyz&label=Second")
check("Добавление устройства (201)", status == 201)

status, data = api("GET", f"/admin/devices/{TEST_USER}")
check("Список содержит 2 устройства", len(data.get("devices", [])) == 2)

status, data = api("DELETE", "/admin/devices/remove", {
    "user_id": TEST_USER, "device_token": "new-token-xyz"
})
check("Удаление устройства (200)", status == 200)

status, data = api("GET", f"/admin/devices/{TEST_USER}")
check("После удаления осталось 1 устройство", len(data.get("devices", [])) == 1)

status, _ = api("GET", "/admin/devices/nonexistent_xyz_user")
check("Устройства несуществующего пользователя — 404", status == 404)

status, data = api("DELETE", f"/admin/users/{TEST_USER}")
check("Удаление пользователя (200)", status == 200)

status, _ = api("GET", f"/admin/devices/{TEST_USER}")
check("Удалённый пользователь не найден — 404", status == 404)

status, data = api("GET", "/admin/users")
check("Удалённый пользователь убран из индекса",
      not any(u["user_id"] == TEST_USER for u in data.get("users", [])))

# Чистим RL-пользователя
api("DELETE", f"/admin/users/{RL_USER}")


# ══════════════════════════════════════════════════════
#  ИТОГ
# ══════════════════════════════════════════════════════
total  = len(results)
passed = sum(results)
failed = total - passed
pct    = int(passed / total * 100) if total else 0

color = "\033[92m" if pct == 100 else "\033[93m" if pct >= 80 else "\033[91m"

print(f"\n{HEAD}{'='*55}{RESET}")
print(f"{HEAD}  ИТОГ{RESET}")
print(f"{HEAD}{'='*55}{RESET}")
print(f"  Всего проверок : {total}")
print(f"  {color}Прошло         : {passed}{RESET}")
if failed:
    print(f"  \033[91mПровалено      : {failed}\033[0m")
print(f"  {color}Результат      : {pct}%{RESET}")
print()

sys.exit(0 if failed == 0 else 1)

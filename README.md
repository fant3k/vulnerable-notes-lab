# Vulnerable Notes Lab

[![tests](https://github.com/fant3k/vulnerable-notes-lab/actions/workflows/tests.yml/badge.svg)](https://github.com/fant3k/vulnerable-notes-lab/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/Python-3.9%2B-3776ab)
![Scope](https://img.shields.io/badge/scope-localhost_only-f59e0b)
[![License: MIT](https://img.shields.io/badge/License-MIT-22c55e.svg)](LICENSE)

[English version](README_EN.md)

Учебный сервис заметок на Python и SQLite с восемью сценариями для ревью кода.
Разборы доступны [на русском](docs/writeups/ru/README.md) и [на английском](docs/writeups/en/README.md).

> Веб-приложение намеренно уязвимо. Запускайте его только локально на `127.0.0.1`.

## Проверка прав владельца без запуска сервера

Список заметок и чтение отдельной записи должны давать согласованный результат.
В [эталонном запросе](vuln_notes/database.py) одновременно проверяются номер
заметки и идентификатор пользователя. Идентификатор пользователя должен
поступать из проверенного контекста аутентификации. В [тестах](tests/test_ownership.py)
его задаёт сам тест.

```bash
python3 -B -m unittest discover -s tests -p test_ownership.py -v
```

Команда использует стандартную библиотеку Python и временную базу SQLite.
Тест сравнивает список и отдельные записи с сохранёнными владельцами, поэтому
одинаковая ошибка в двух запросах не останется незамеченной.

| Ситуация | Ожидаемый результат |
|---|---|
| Владелец открывает заметку | Возвращается именно его запись |
| Заметку запрашивает другой пользователь | Запись недоступна |
| Заметки с таким номером нет | Тот же результат, что для чужой записи |
| Пользователь без заметок создаёт первую | Новую запись видит только создатель |

Исправление относится к функции `get_note_for_owner`. Учебный HTTP-маршрут
специально сохраняет исходное поведение для разбора IDOR.
[Объяснение и границы исправления](docs/writeups/ru/02_idor_broken_access_control.md).

![Рабочая область с демонстрационными данными](docs/assets/lab-workspace.png)

## Архитектура

```text
vulnerable-notes-lab/
  app.py                    # точка входа
  vuln_notes/
    config.py               # пути, host/port, demo secret
    database.py             # SQLite и intentionally vulnerable queries
    server.py               # HTTP routes и web endpoints
    sessions.py             # слабая client-side session model
    templates.py            # HTML rendering, включая Stored XSS sink
  docs/
    writeups/
      ru/                   # русские writeups
      en/                   # английские writeups
  scripts/
    run.sh                  # запуск приложения
    reset_db.sh             # сброс SQLite-базы
    test.sh                 # тесты и compile check
  tests/
    test_database.py
    test_ownership.py        # права владельцев и жизненный цикл соединений
    test_http.py
    test_sessions.py
  Dockerfile                # non-root образ для локального запуска
  docker-compose.yml        # публикация порта только на localhost
```

## Быстрый старт

```bash
cd vulnerable-notes-lab
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
scripts/reset_db.sh
scripts/run.sh
```

Откройте приложение:

```text
http://127.0.0.1:8090
```

Demo-пользователи:

```text
alice / password123
bob   / qwerty
admin / admin123
```

Порт можно изменить:

```bash
VNL_PORT=9090 scripts/run.sh
```

Или через Docker Compose:

```bash
docker compose up --build
```

Compose публикует порт только на `127.0.0.1`.

## Проверка проекта

```bash
scripts/test.sh
```

Или вручную:

```bash
python3 -B -m unittest discover -s tests
PYTHONPYCACHEPREFIX=/tmp/vulnerable_notes_pycache python3 -m compileall vuln_notes
```

Тесты проверяют фиксацию и откат транзакций, а также закрытие соединений
при нормальном завершении и после исключений. Полный набор дополнительно
запускает локальный HTTP-сервер для восьми учебных сценариев.

## Границы проверки

В эталонной функции идентификатор пользователя считается проверенным.
Отдельные тесты на уровне SQLite проверяют именно авторизацию.
Они не подтверждают надёжность учебных сессий или безопасность сервера.

[Устройство лаборатории и назначение каждого упражнения](docs/LAB_DESIGN.md).

## Ограничения

- Это учебная лаборатория, а не production-приложение.
- UI предназначен для воспроизведения security-сценариев, а не для production.
- Некоторые уязвимости упрощены, чтобы их было легче объяснить на собеседовании.
- Приложение не должно запускаться на публичном интерфейсе.

## Этика

Проект предназначен для локального обучения, портфолио и подготовки к собеседованиям. Не используйте его как основу для реального приложения без полного устранения уязвимостей.

## Лицензия

[MIT](LICENSE). Лицензия разрешает использовать код, но не отменяет требования
изолировать намеренно уязвимое приложение от публичных сетей.

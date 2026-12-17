# BNC Parser

[![Checks](https://github.com/delivery12335/bncparser/actions/workflows/checks.yml/badge.svg)](https://github.com/delivery12335/bncparser/actions/workflows/checks.yml)
![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![aiogram 3](https://img.shields.io/badge/aiogram-3-229ED9?logo=telegram&logoColor=white)

Telegram-бот для тех, кто продаёт USDT за молдавские леи на Binance P2P. Показывает покупателей с подходящими лимитами, сортирует предложения по убыванию цены и присылает ссылки на новые объявления.

[Команды](#команды) · [Запуск](#запуск) · [Настройки](#настройки) · [Разработка](#разработка)

## Команды

| Команда | Действие |
| --- | --- |
| `/start` | Показать личные настройки и справку |
| `/price 17.4 22.2` | Задать цену в MDL за 1 USDT |
| `/command 500 900` | Задать сумму сделки в MDL |
| `/scan` | Найти покупателей сейчас |
| `/run` | Включить проверку каждые 15 секунд |
| `/stop` | Остановить свои уведомления |

Без аргументов `/price` и `/command` показывают сохранённые границы. Одно число задаёт минимум, ноль снимает ограничение. Например, `/price 18` оставит предложения от 18 MDL, а `/price 0 0` сбросит фильтр цены.

### Как отбираются объявления

При фильтре **500–900 MDL** бот покажет покупателя с лимитами **600–2 100 MDL**. Общая сумма сделки может составить от 600 до 900 MDL. Если нужно продать ровно на 800 MDL, отправьте `/command 800 800`.

- Бот проверяет первую страницу публичной выдачи Binance P2P, до 20 объявлений. Кеш на 15 секунд общий для всех пользователей.
- Результаты содержат курс, лимиты с учётом доступного остатка, способы оплаты и ссылку **Open on Binance ↗**.
- Автопоиск запоминает ID отправленных объявлений отдельно для каждого пользователя. Изменение цены у того же объявления не вызывает повторной отправки. Ручной поиск показывает все совпадения.
- При сбое Binance ручной поиск сообщает о недоступности данных. Автопоиск ждёт следующей проверки. Публичный веб-интерфейс Binance может измениться.

Бот не заключает сделки и не требует ключей Binance. Условия оплаты и доступность объявления проверьте на площадке.

## Запуск

Создайте своего бота через [BotFather](https://t.me/BotFather). Скопируйте `.env.example` в `.env`, заполните `BOT_TOKEN` и выберите режим доступа. Не перезаписывайте существующий `.env`.

### Docker Compose

```sh
docker compose up -d --build
docker compose logs --tail 50 scanner
```

Команда `docker compose down` останавливает сервис. Именованный том `scanner-data` хранит SQLite между перезапусками. Флаг `-v` удаляет том вместе с данными.

### Python 3.12

**Windows · PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m scanner
```

**Linux / macOS**

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m scanner
```

На Python-хостинге можно указать `main.py` как стартовый файл. Используйте постоянное хранилище для каталога базы. Бот получает сообщения через long polling. Для одного токена запускайте только один экземпляр.

## Настройки

| Переменная | Назначение |
| --- | --- |
| `BOT_TOKEN` | Токен Telegram из BotFather. Обязателен |
| `PUBLIC_ACCESS` | `false` по умолчанию. При `true` доступ открыт всем в личных чатах |
| `ALLOWED_IDS` | Telegram ID через запятую. Обязательны в закрытом режиме |
| `DB_PATH` | Путь к SQLite. По умолчанию `data/scanner.db` |

Храните токен в переменных окружения хостинга или локальном `.env`. База содержит Telegram ID и настройки пользователей. Не публикуйте её вместе с логами и резервными копиями.

## Разработка

В активированной виртуальной среде выполните

```sh
python -m pip install -r requirements-dev.txt
ruff check .
ruff format --check .
python -m pytest -q
```

Тесты используют временные базы и имитацию Telegram и Binance. Реальный токен не нужен.

| Модуль | Задача |
| --- | --- |
| [p2p.py](scanner/p2p.py) | Получение объявлений, проверка ответа, кеш и паузы при лимитах |
| [filters.py](scanner/filters.py) | Разбор диапазонов и отбор покупателей |
| [ui.py](scanner/ui.py) · [messages.py](scanner/messages.py) | Команды Telegram и оформление ответов |
| [monitor.py](scanner/monitor.py) | Фоновые проверки и доставка уведомлений |
| [storage.py](scanner/storage.py) | Профили и история уведомлений в SQLite |

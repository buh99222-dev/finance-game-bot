# finance-game-bot

Отдельный репозиторий для Telegram-бота учебной игры "Финансовый штурвал".

## Что внутри

- `finance_game_bot/` — код бота, сценарий игры, тесты и файлы деплоя

## Быстрый старт

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r finance_game_bot/requirements.txt
```

Создайте файл `finance_game_bot/.env`:

```env
BOT_TOKEN=your_bot_token
TEACHER_IDS=123456789
```

Запуск:

```bash
.venv/bin/python finance_game_bot/bot.py
```

Подробная инструкция по VPS и Git лежит в `finance_game_bot/README.md`.

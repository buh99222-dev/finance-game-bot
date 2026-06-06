# Финансовый штурвал

MVP Telegram-бота учебной игры по ТЗ из вложенного документа.

## Что уже реализовано

- студенческие команды `/start`, `/help`, `/rules`, `/newgame`, `/continue`, `/result`, `/rating`;
- преподавательские команды `/teacher`, `/results`, `/groups`, `/addgroup`, `/export`, `/reset`, `/scenario`;
- SQLite-хранилище пользователей, игр и раундов;
- игровой движок на 6 месяцев с расчетом выручки, маржи, прибыли, денежного потока, риска и итогового балла;
- CSV-выгрузка результатов для преподавателя;
- сценарий и коэффициенты вынесены в JSON.

## Запуск

1. Установите зависимости:

```powershell
pip install -r finance_game_bot/requirements.txt
```

2. Скопируйте `finance_game_bot/.env.example` в `.env` рядом с `finance_game_bot/bot.py` или задайте переменные окружения:

```powershell
$env:BOT_TOKEN="..."
$env:TEACHER_IDS="123456789,987654321"
```

3. Запустите бота:

```powershell
python finance_game_bot/bot.py
```

## Деплой на VPS через Git

Пример для `Ubuntu` и проекта, который хранится в Git.

1. Установите системные пакеты:

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip git
```

2. Клонируйте проект:

```bash
git clone <REPO_URL> /home/ubuntu/finance-game-bot
cd /home/ubuntu/finance-game-bot
```

3. Создайте виртуальное окружение и поставьте зависимости:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r finance_game_bot/requirements.txt
```

4. Создайте `finance_game_bot/.env`:

```env
BOT_TOKEN=токен_бота
TEACHER_IDS=123456789
```

5. Проверьте ручной запуск:

```bash
.venv/bin/python finance_game_bot/bot.py
```

6. Установите `systemd`-сервис:

```bash
sudo cp finance_game_bot/deploy/finance-game-bot.service /etc/systemd/system/finance-game-bot.service
sudo nano /etc/systemd/system/finance-game-bot.service
```

В сервисе при необходимости поправьте `User`, `WorkingDirectory` и `ExecStart`.

7. Включите автозапуск:

```bash
sudo systemctl daemon-reload
sudo systemctl enable finance-game-bot
sudo systemctl start finance-game-bot
sudo systemctl status finance-game-bot
```

8. Смотрите логи:

```bash
journalctl -u finance-game-bot -f
```

## Обновление с Git

В проект добавлен скрипт `finance_game_bot/deploy/update.sh`.

Он делает:

- `git pull --ff-only`
- обновление Python-зависимостей
- перезапуск `systemd`-сервиса

Запуск:

```bash
bash finance_game_bot/deploy/update.sh
```

## Пошагово для новичка

Ниже инструкция в формате "делай по шагам". Она подходит, если бот должен работать на VPS `24/7`.

### Что нужно заранее

1. У вас уже должен быть создан бот через `@BotFather`.
2. У вас должен быть:
   - `BOT_TOKEN` от бота;
   - сервер `VPS` с `Ubuntu`;
   - репозиторий с этим проектом на GitHub или GitLab.
3. Нужен доступ к серверу по `SSH`.

### Что в итоге получится

После настройки:

- бот будет работать постоянно;
- сервер сам будет запускать его после перезагрузки;
- обновление будет делаться через `git pull`.

### Шаг 1. Подключиться к серверу

На Windows удобно использовать `Terminal`, `PowerShell` или `PuTTY`.

Команда для входа обычно выглядит так:

```bash
ssh ubuntu@IP_СЕРВЕРА
```

Пример:

```bash
ssh ubuntu@123.123.123.123
```

Если сервер спрашивает `yes/no`, введите:

```text
yes
```

### Шаг 2. Установить нужные программы на сервере

После входа в сервер по очереди вставьте:

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip git
```

Это установит:

- `python3` — чтобы запускать бота;
- `python3-venv` — чтобы создать изолированное окружение;
- `pip` — чтобы установить Python-библиотеки;
- `git` — чтобы скачать проект из репозитория.

### Шаг 3. Скачать проект с Git

Скопируйте ссылку на ваш репозиторий и выполните:

```bash
git clone ВАШ_РЕПОЗИТОРИЙ /home/ubuntu/finance-game-bot
cd /home/ubuntu/finance-game-bot
```

Пример:

```bash
git clone https://github.com/username/finance-game-bot.git /home/ubuntu/finance-game-bot
cd /home/ubuntu/finance-game-bot
```

### Шаг 4. Создать виртуальное окружение

Выполните:

```bash
python3 -m venv .venv
```

Это создаст папку `.venv`, внутри которой будет отдельный Python именно для бота.

### Шаг 5. Установить зависимости

Выполните:

```bash
.venv/bin/python -m pip install -r finance_game_bot/requirements.txt
```

### Шаг 6. Создать файл с секретами

Нужно создать файл:

```text
finance_game_bot/.env
```

Откройте редактор:

```bash
nano finance_game_bot/.env
```

Вставьте туда:

```env
BOT_TOKEN=сюда_вставьте_токен_от_BotFather
TEACHER_IDS=сюда_вставьте_свой_telegram_id
```

Пример:

```env
BOT_TOKEN=123456789:AAExampleTokenHere
TEACHER_IDS=123456789
```

Как сохранить файл в `nano`:

1. Нажмите `Ctrl+O`
2. Нажмите `Enter`
3. Нажмите `Ctrl+X`

### Шаг 7. Проверить, что бот запускается

Запустите:

```bash
.venv/bin/python finance_game_bot/bot.py
```

Если все хорошо, бот просто запустится и будет ждать сообщения из Telegram.

Теперь:

1. Откройте Telegram
2. Найдите своего бота
3. Нажмите `/start`

Если бот отвечает, значит все работает.

Чтобы остановить тестовый запуск, нажмите в терминале:

```text
Ctrl+C
```

### Шаг 8. Настроить автозапуск через systemd

Скопируйте готовый файл сервиса:

```bash
sudo cp finance_game_bot/deploy/finance-game-bot.service /etc/systemd/system/finance-game-bot.service
```

Откройте его на всякий случай:

```bash
sudo nano /etc/systemd/system/finance-game-bot.service
```

Проверьте, что там такие пути:

- `User=ubuntu`
- `WorkingDirectory=/home/ubuntu/finance-game-bot`
- `ExecStart=/home/ubuntu/finance-game-bot/.venv/bin/python /home/ubuntu/finance-game-bot/finance_game_bot/bot.py`

Если у вас другой пользователь или другая папка проекта, исправьте их.

### Шаг 9. Включить сервис

Выполните:

```bash
sudo systemctl daemon-reload
sudo systemctl enable finance-game-bot
sudo systemctl start finance-game-bot
```

Проверка статуса:

```bash
sudo systemctl status finance-game-bot
```

Если видите что-то вроде `active (running)`, значит бот уже работает постоянно.

### Шаг 10. Смотреть ошибки и логи

Если бот не запустился, смотрите логи:

```bash
journalctl -u finance-game-bot -f
```

Это самая важная команда для диагностики.

### Как обновлять бота после изменений в Git

Если вы изменили код у себя на компьютере и запушили изменения в Git, на сервере нужно выполнить:

```bash
cd /home/ubuntu/finance-game-bot
bash finance_game_bot/deploy/update.sh
```

Скрипт сам:

1. скачает свежий код;
2. обновит зависимости;
3. перезапустит бота.

### Самая частая схема работы

1. Меняете код локально.
2. Делаете `git push`.
3. Заходите на сервер по `ssh`.
4. Выполняете:

```bash
cd /home/ubuntu/finance-game-bot
bash finance_game_bot/deploy/update.sh
```

### Если что-то не работает

Проверьте по очереди:

1. Есть ли файл `finance_game_bot/.env`
2. Правильный ли там `BOT_TOKEN`
3. Установились ли зависимости
4. Запускается ли бот вручную командой:

```bash
.venv/bin/python finance_game_bot/bot.py
```

5. Что пишет лог:

```bash
journalctl -u finance-game-bot -f
```

## Важные допущения

- В ТЗ не хватает точных численных коэффициентов для части событий по месяцам и формулы итогового балла, поэтому они сделаны прозрачными и редактируемыми в `finance_game_bot/data/scenario.json`.
- События 2, 3, 5 и 6 получили управляемые численные эффекты, которые можно быстро скорректировать без изменения Python-кода.
- Итоговый балл считается по весам из ТЗ, а нормализация критериев оформлена как практичное MVP-правило внутри движка.

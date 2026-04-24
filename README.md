# Kwork Parser Bot

Telegram-бот который парсит заказы с Kwork и присылает подходящие. При желании откликается на заказ с твоим текстом.

## Установка

```bash
python3.12 -m venv venv
venv/bin/pip install -r requirements.txt
venv/bin/playwright install chromium
```

## Настройка

Заполни `.env`:

```env
KWORK_LOGIN=your@email.com
KWORK_PASSWORD=yourpassword

TG_BOT_TOKEN=токен от @BotFather
TG_CHAT_ID=твой ID (узнать у @userinfobot)

KEYWORDS=лендинг,landing,верстка,html,css,сайт,веб
EXCLUDE_KEYWORDS=wordpress,tilda,тильда,вордпресс,wp
MIN_BUDGET=0
CHECK_INTERVAL=600
```

## Запуск

```bash
venv/bin/python main.py
```

## Команды бота

- `/start` — запустить бота
- `/check` — проверить заказы прямо сейчас

## Как работает

1. Каждые 10 минут парсит страницу заказов Kwork (категория "Разработка и IT")
2. Фильтрует по ключевым словам из `.env`
3. Новые подходящие заказы присылает в Telegram
4. На каждый заказ можно нажать **Откликнуться** или **Пропустить**
5. При отклике — отправляешь текст и бот автоматически оставляет отклик на Kwork

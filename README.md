# PERSPECTIVA ANTI-SPAM

Персональная система автоматической защиты Telegram-чата «Екатеринбург — Перспективная».

## Что внутри
- `bot.py` — основной бот (фильтрация, наказания, ИИ)
- `database.py` — SQLite база правил и нарушений
- `filters.py` — алгоритмы антиспама
- `ai_moderation.py` — гибридный ИИ (бесплатная модель rubert-tiny2-toxicity)
- `miniapp/` — Telegram Mini App панель администратора (FastAPI)

## Быстрый старт в Google Colab
1. Загрузи папку в Colab
2. !pip install -r requirements.txt
3. !python bot.py

Бот работает в polling — идеально для Colab.

## Команды
/start — проверка
/addword казино — добавить слово
/delword казино — удалить
/rules — список правил
/stats — статистика

Токен и ID админа уже вшиты в config.py по вашему ТЗ.

# Модерація — Elyzium

[English](README.md) · **Українська**

Бан, мут, варн, кік, телепорт, заморозка, невидимість і система скарг та звітів про баги.

## Можливості
- Панель модератора
- Скарги з місцем, коментарями і сповіщеннями

## Встановлення
1. Відкрийте **Releases** праворуч і завантажте **`endstone_moderation-1.0.0-py3-none-any.whl`** з останнього релізу.
2. Скопіюйте файл `.whl` у папку `plugins/` вашого сервера [Endstone](https://github.com/EndstoneMC/endstone).
3. Перезапустіть сервер. У консолі має з’явитися `Enabling moderation`.

**Вимоги:** Endstone 0.11 або новіший, Bedrock Dedicated Server 1.26.60+, Python 3.10+.

### Інші плагіни Elyzium
- **elyzium-ranks** — необов’язково, дає додаткові можливості

## Команди
| Команда | Що робить | Використання |
|---|---|---|
| `/report` | Поскаржитись на гравця або повідомити про баг | `/report`<br>`/report <player: str> <reason: message>` |
| `/mod` | Панель модератора | `/mod`<br>`/mod ban <player: str> [duration: str] [reason: message]`<br>`/mod unban <player: str>`<br>`/mod kick <player: str> [reason: message]`<br>`/mod mute <player: str> [duration: str] [reason: message]`<br>`/mod unmute <player: str>`<br>`/mod warn <player: str> [reason: message]`<br>`/mod tp <player: str>`<br>`/mod tphere <player: str>`<br>`/mod freeze <player: str>`<br>`/mod vanish`<br>`/mod history <player: str>`<br>`/mod reports` |

## Дозволи
| Дозвіл | Що дає | За замовчуванням |
|---|---|---|
| `moderation.report` | Подавати скарги | усі |
| `moderation.use` | Відкривати панель модератора | ніхто (видати окремо) |
| `moderation.ban` | Бан і розбан | ніхто (видати окремо) |
| `moderation.kick` | Кік | ніхто (видати окремо) |
| `moderation.mute` | Мут і розмут | ніхто (видати окремо) |
| `moderation.warn` | Попередження | ніхто (видати окремо) |
| `moderation.tp` | Телепорт до гравців | ніхто (видати окремо) |
| `moderation.freeze` | Заморозка гравців | ніхто (видати окремо) |
| `moderation.vanish` | Невидимість | ніхто (видати окремо) |
| `moderation.reports` | Перегляд і обробка репортів | ніхто (видати окремо) |
| `moderation.admin` | Усі права модерації, включно з модерацією персоналу | ніхто (видати окремо) |

Дозволи видаються будь-яким плагіном дозволів (на Elyzium — [elyzium-ranks](https://github.com/Maxim6321ua/elyzium-ranks), `/rank`).

## Налаштування
Стандартний конфіг — `src/endstone_moderation/config.toml`; під час першого запуску він копіюється в `plugins/moderation/config.toml` у папці сервера (правити там, потім перезапуск). Розділи/опції верхнього рівня: `database`, `reports`, `messages`.

## Мови
Усі тексти — ключі `ely.*`: гравець з українською мовою гри бачить українську, решта — англійську. Серверні тексти беруться з `lang.json`, вшитого у wheel. Форми й перекладні повідомлення чату перекладає клієнт, тож встановіть пак ресурсів **Elyzium Texts** — файл **`elyzium-texts.mcpack`** додано до кожного релізу цього плагіна (розпакуйте в `resource_packs/`, додайте у `world_resource_packs.json` і поставте `texturepack-required=true`; без нього гравці бачитимуть сирі ключі на кшталт `ely.arena.title`).

## Збірка з вихідників
```bash
pip install build
python -m build --wheel   # wheel з’явиться в dist/
```

## Автор і ліцензія
Автор — **[Maxim6321ua](https://github.com/Maxim6321ua)**, **[Timoxa Craft Studio (TCS)](https://timoxacraft.com)**.

Ліцензія [MIT](LICENSE): плагін можна використовувати, змінювати й поширювати, зокрема на серверах з донатом, якщо зберігати повідомлення про авторські права з іменем автора. Якщо робите форк чи свій плагін на основі цього — вкажіть Timoxa Craft Studio і дайте посилання на цей репозиторій.

---

## 💬 Спільнота

Бета-збірки, баг-репорти та голосування за нові функції:

[![Discord](https://discord.com/api/guilds/1461404933600444530/widget.png?style=banner2)](https://discord.gg/xTBa3JYG8n) [![Telegram](https://timoxacraft.com/live/telegram.png)](https://t.me/addonsmaxim)

[![YouTube](https://timoxacraft.com/live/youtube.png)](https://www.youtube.com/@TimoxaCraftStudio) [![TikTok](https://timoxacraft.com/live/tiktok.png)](https://www.tiktok.com/@timoxacraftstudio)

[![Website](https://timoxacraft.com/live/site.png)](https://timoxacraft.com)

Знайшли баг або маєте ідею? Напишіть нам — оновлення виходять завдяки вашим відгукам.

Створено **Timoxa Craft Studio (TCS)** · частина набору плагінів Elyzium Network.

# Moderation — Elyzium

Ban, mute, warn, kick, teleport, freeze, vanish and a player report / bug report system.

> 🇺🇦 Модерація (бан, мут, варн, кік, телепорт, заморозка, невидимість) і система репортів

Part of the **Elyzium Network** plugin set by Timoxa Craft Studio (Minecraft Bedrock, [Endstone](https://github.com/EndstoneMC/endstone)).

## Features
- Moderator panel
- Reports with location, comments and notifications

## Install
1. Download `endstone_moderation-1.0.0-py3-none-any.whl` from the latest **Release** of this repo.
2. Put the `.whl` file into the `plugins/` folder of your Endstone server.
3. Restart the server. The config appears in `plugins/moderation/config.toml` (the plugin data folder) on first start.

Requirements: Endstone 0.11+, Bedrock Dedicated Server 1.26.60+, Python 3.10+.

### Works with
- elyzium-ranks (optional, extra features)

## Commands
- `/report`
- `/report <player: str> <reason: message>`
- `/mod`
- `/mod ban <player: str> [duration: str] [reason: message]`
- `/mod unban <player: str>`
- `/mod kick <player: str> [reason: message]`
- `/mod mute <player: str> [duration: str] [reason: message]`
- `/mod unmute <player: str>`
- `/mod warn <player: str> [reason: message]`
- `/mod tp <player: str>`
- `/mod tphere <player: str>`
- `/mod freeze <player: str>`
- `/mod vanish`
- `/mod history <player: str>`
- `/mod reports`

## Permissions
| Permission | Description | Default |
|---|---|---|
| `moderation.report` | Подавати скарги | True |
| `moderation.use` | Відкривати панель модератора | False |
| `moderation.ban` | Бан і розбан | False |
| `moderation.kick` | Кік | False |
| `moderation.mute` | Мут і розмут | False |
| `moderation.warn` | Попередження | False |
| `moderation.tp` | Телепорт до гравців | False |
| `moderation.freeze` | Заморозка гравців | False |
| `moderation.vanish` | Невидимість | False |
| `moderation.reports` | Перегляд і обробка репортів | False |
| `moderation.admin` | Усі права модерації, включно з модерацією персоналу | False |

## Languages
Texts are lang keys `ely.*`: Ukrainian for players whose game is in Ukrainian, English for everyone else. Server-side texts come from the bundled `lang.json`; forms and chat texts sent as translatable keys need the **Elyzium Texts** resource pack (repo `elyzium-i18n`, or the `elyzium-leaderboards-pack` RP).


## Build from source
```bash
pip install build
python -m build --wheel
```
The wheel is written to `dist/`.

---
Private repository of Timoxa Craft Studio. Version 1.0.0.

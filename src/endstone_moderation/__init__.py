import re
import time
from datetime import datetime
from pathlib import Path

from endstone import Player
from endstone.command import Command, CommandSender
from endstone.event import (
    BlockBreakEvent,
    BlockPlaceEvent,
    EventPriority,
    PlayerChatEvent,
    PlayerJoinEvent,
    PlayerLoginEvent,
    PlayerMoveEvent,
    PlayerQuitEvent,
    event_handler,
)
from endstone.plugin import Plugin

from . import ui
from .db import Storage
from .i18n import T, tr  # noqa: F401

__all__ = ["ModerationPlugin"]

DURATION_RE = re.compile(r"^(\d+)\s*([mhdwмгдт]?)$", re.IGNORECASE)
UNITS = {"": 60, "m": 60, "м": 60, "h": 3600, "г": 3600, "d": 86400, "д": 86400, "w": 604800, "т": 604800}


def pid(player: Player) -> str:
    return player.xuid or str(player.unique_id)


def fmt_ts(ts: int | None) -> str:
    return "назавжди" if not ts else datetime.fromtimestamp(ts).strftime("%d.%m.%Y %H:%M")


def parse_duration(text: str) -> int | None | bool:
    """Returns seconds, None for permanent (empty or 0), False for invalid input."""
    text = (text or "").strip()
    if text in ("", "0"):
        return None
    m = DURATION_RE.match(text)
    if not m:
        return False
    seconds = int(m.group(1)) * UNITS[m.group(2).lower()]
    return seconds or None


class ModerationPlugin(Plugin):
    prefix = "Moderation"
    api_version = "0.11"
    soft_depend = ["ranks"]

    commands = {
        "report": {
            "description": "ely.cmd.report",
            "usages": ["/report", "/report <player: str> <reason: message>"],
            "permissions": ["moderation.report"],
        },
        "mod": {
            "description": "ely.cmd.mod",
            "usages": [
                "/mod",
                "/mod ban <player: str> [duration: str] [reason: message]",
                "/mod unban <player: str>",
                "/mod kick <player: str> [reason: message]",
                "/mod mute <player: str> [duration: str] [reason: message]",
                "/mod unmute <player: str>",
                "/mod warn <player: str> [reason: message]",
                "/mod tp <player: str>",
                "/mod tphere <player: str>",
                "/mod freeze <player: str>",
                "/mod vanish",
                "/mod history <player: str>",
                "/mod reports",
            ],
            "permissions": ["moderation.use"],
        },
    }

    permissions = {
        "moderation.report": {"description": "Подавати скарги", "default": True},
        "moderation.use": {"description": "Відкривати панель модератора", "default": False},
        "moderation.ban": {"description": "Бан і розбан", "default": False},
        "moderation.kick": {"description": "Кік", "default": False},
        "moderation.mute": {"description": "Мут і розмут", "default": False},
        "moderation.warn": {"description": "Попередження", "default": False},
        "moderation.tp": {"description": "Телепорт до гравців", "default": False},
        "moderation.freeze": {"description": "Заморозка гравців", "default": False},
        "moderation.vanish": {"description": "Невидимість", "default": False},
        "moderation.reports": {"description": "Перегляд і обробка репортів", "default": False},
        "moderation.admin": {
            "description": "Усі права модерації, включно з модерацією персоналу",
            "default": False,
            "children": {
                "moderation.report": True,
                "moderation.use": True,
                "moderation.ban": True,
                "moderation.kick": True,
                "moderation.mute": True,
                "moderation.warn": True,
                "moderation.tp": True,
                "moderation.freeze": True,
                "moderation.vanish": True,
                "moderation.reports": True,
            },
        },
    }

    # ---- lifecycle ----

    def on_enable(self) -> None:
        self.save_default_config()
        cfg = self.config
        database = dict(cfg.get("database") or {})
        self.storage = Storage(Path(self.data_folder) / str(database.get("file", "moderation.db")))
        reports = dict(cfg.get("reports") or {})
        self.categories = [str(c) for c in (reports.get("categories") or ["Інше"])]
        self.max_text = int(reports.get("max_text_length", 300))
        self.bug_categories = [str(c) for c in (reports.get("bug_categories") or [
            "Магазин / економіка", "Арена", "Шахта / фабрики", "Платформи / приват", "Аксесуари / пети",
            "Меню / інтерфейс", "Лаги / вилітає", "Інше",
        ])]
        self.messages = dict(cfg.get("messages") or {})
        self.frozen: set[str] = set()
        self._freeze_at: dict[str, object] = {}
        self.vanished: set[str] = set()
        self.register_events(self)
        self.get_command("report").executor = self
        self.get_command("mod").executor = self
        for player in self.server.online_players:
            self.storage.touch(pid(player), player.name)

    def on_disable(self) -> None:
        storage = getattr(self, "storage", None)
        if storage is not None:
            storage.close()

    def msg(self, key: str, **kw) -> str:
        return str(self.messages.get(key, "")).format(**kw)

    # ---- lookup helpers ----

    def resolve(self, name: str) -> tuple[str, str] | None:
        """(xuid, name) of an online or previously seen player."""
        online = self.server.get_player(name)
        if online is not None:
            return pid(online), online.name
        row = self.storage.find_player(name)
        return (row["xuid"], row["name"]) if row else None

    def online_by_xuid(self, xuid: str) -> Player | None:
        for p in self.server.online_players:
            if pid(p) == xuid:
                return p
        return None

    def notify_staff(self, text: str, permission: str = "moderation.reports") -> None:
        for p in self.server.online_players:
            if p.has_permission(permission):
                p.send_message(text)

    def check_target(self, actor: CommandSender, xuid: str, name: str) -> str | None:
        """Staff must not moderate each other unless the actor is a moderation admin."""
        target = self.online_by_xuid(xuid)
        if isinstance(actor, Player) and pid(actor) == xuid:
            return tr(actor, 'ely.moderation.__init__.check_target.1')
        if target is not None and target.has_permission("moderation.use") and not actor.has_permission("moderation.admin"):
            return tr(actor, 'ely.moderation.__init__.check_target.2')
        return None

    def need(self, actor: CommandSender, permission: str) -> bool:
        if actor.has_permission(permission):
            return True
        actor.send_message(tr(actor, 'ely.moderation.__init__.need.1'))
        return False

    # ---- actions (return a message for the actor) ----

    def do_ban(self, actor: CommandSender, xuid: str, name: str, seconds: int | None, reason: str) -> str:
        if not self.need(actor, "moderation.ban"):
            return ""
        err = self.check_target(actor, xuid, name)
        if err:
            return err
        expires = int(time.time()) + seconds if seconds else None
        self.storage.add_ban(xuid, name, reason, actor.name, expires)
        target = self.online_by_xuid(xuid)
        if target is not None:
            target.kick(self.msg("ban_kick", reason=reason, until=fmt_ts(expires)))
        self.notify_staff(tr(actor, 'ely.moderation.__init__.do_ban.2', actor.name, name, fmt_ts(expires), reason), "moderation.use")
        self.logger.info(f"{actor.name} забанив {name} до {fmt_ts(expires)}: {reason}")
        return tr(actor, 'ely.moderation.__init__.do_ban.1', name, fmt_ts(expires))

    def do_unban(self, actor: CommandSender, xuid: str, name: str) -> str:
        if not self.need(actor, "moderation.ban"):
            return ""
        if self.storage.lift_ban(xuid, actor.name):
            self.logger.info(f"{actor.name} розбанив {name}")
            return tr(actor, 'ely.moderation.__init__.do_unban.2', name)
        return tr(actor, 'ely.moderation.__init__.do_unban.1', name)

    def do_kick(self, actor: CommandSender, xuid: str, name: str, reason: str) -> str:
        if not self.need(actor, "moderation.kick"):
            return ""
        err = self.check_target(actor, xuid, name)
        if err:
            return err
        target = self.online_by_xuid(xuid)
        if target is None:
            return tr(actor, 'ely.moderation.__init__.do_kick.2')
        target.kick(self.msg("kick", reason=reason))
        self.logger.info(f"{actor.name} кікнув {name}: {reason}")
        return tr(actor, 'ely.moderation.__init__.do_kick.1', name)

    def do_mute(self, actor: CommandSender, xuid: str, name: str, seconds: int | None, reason: str) -> str:
        if not self.need(actor, "moderation.mute"):
            return ""
        err = self.check_target(actor, xuid, name)
        if err:
            return err
        expires = int(time.time()) + seconds if seconds else None
        self.storage.add_mute(xuid, name, reason, actor.name, expires)
        target = self.online_by_xuid(xuid)
        if target is not None:
            target.send_message(tr(target, 'ely.moderation.__init__.do_mute.1', fmt_ts(expires), reason))
        self.logger.info(f"{actor.name} замутив {name} до {fmt_ts(expires)}: {reason}")
        return tr(actor, 'ely.moderation.__init__.do_mute.2', name, fmt_ts(expires))

    def do_unmute(self, actor: CommandSender, xuid: str, name: str) -> str:
        if not self.need(actor, "moderation.mute"):
            return ""
        if self.storage.remove_mute(xuid):
            target = self.online_by_xuid(xuid)
            if target is not None:
                target.send_message(tr(target, 'ely.moderation.__init__.do_unmute.1'))
            return tr(actor, 'ely.moderation.__init__.do_unmute.3', name)
        return tr(actor, 'ely.moderation.__init__.do_unmute.2', name)

    def do_warn(self, actor: CommandSender, xuid: str, name: str, reason: str) -> str:
        if not self.need(actor, "moderation.warn"):
            return ""
        err = self.check_target(actor, xuid, name)
        if err:
            return err
        total = self.storage.add_warn(xuid, name, reason, actor.name)
        target = self.online_by_xuid(xuid)
        if target is not None:
            target.send_message(tr(target, 'ely.moderation.__init__.do_warn.1', total, reason))
        else:
            self.storage.add_notice(xuid, tr(actor, 'ely.moderation.__init__.do_warn.1', total, reason))
        self.logger.info(f"{actor.name} попередив {name} (№{total}): {reason}")
        return tr(actor, 'ely.moderation.__init__.do_warn.2', name, total)

    def do_tp(self, actor: Player, xuid: str, name: str, bring: bool = False) -> str:
        if not self.need(actor, "moderation.tp"):
            return ""
        target = self.online_by_xuid(xuid)
        if target is None:
            return tr(actor, 'ely.moderation.__init__.do_kick.2')
        if bring:
            target.teleport(actor)
            return tr(actor, 'ely.moderation.__init__.do_tp.2', name)
        actor.teleport(target)
        return tr(actor, 'ely.moderation.__init__.do_tp.1', name)

    def do_freeze(self, actor: CommandSender, xuid: str, name: str) -> str:
        if not self.need(actor, "moderation.freeze"):
            return ""
        target = self.online_by_xuid(xuid)
        if target is None:
            return tr(actor, 'ely.moderation.__init__.do_kick.2')
        if xuid in self.frozen:
            self._unfreeze(target)
            target.send_message(tr(target, 'ely.moderation.__init__.do_freeze.1'))
            return tr(actor, 'ely.moderation.__init__.do_freeze.3', name)
        err = self.check_target(actor, xuid, name)
        if err:
            return err
        self.frozen.add(xuid)
        self._freeze_at[xuid] = target.location
        self._movement(target, False)
        target.send_message(self.msg("frozen"))
        return tr(actor, 'ely.moderation.__init__.do_freeze.2', name)

    def _movement(self, player: Player, enabled: bool) -> None:
        """Client-side movement lock (the move event alone only rubber-bands and lets the player creep)."""
        name = player.name.replace('"', "")
        state = "enabled" if enabled else "disabled"
        try:
            self.server.dispatch_command(self.server.command_sender, f'inputpermission set "{name}" movement {state}')
        except Exception:
            self.logger.exception("Не вдалося змінити рух гравця")

    def _unfreeze(self, player: Player) -> None:
        xuid = pid(player)
        self.frozen.discard(xuid)
        self._freeze_at.pop(xuid, None)
        self._movement(player, True)

    def do_vanish(self, actor: Player) -> str:
        if not self.need(actor, "moderation.vanish"):
            return ""
        xuid = pid(actor)
        console = self.server.command_sender
        if xuid in self.vanished:
            self.vanished.discard(xuid)
            self.server.dispatch_command(console, f'effect "{actor.name}" clear')
            self._hide_cosmetics(actor, False)
            return tr(actor, 'ely.moderation.__init__.do_vanish.2')
        self.vanished.add(xuid)
        self.server.dispatch_command(console, f'effect "{actor.name}" invisibility 999999 0 true')
        self._hide_cosmetics(actor, True)
        return tr(actor, 'ely.moderation.__init__.do_vanish.1')

    def _hide_cosmetics(self, actor: Player, hidden: bool) -> None:
        try:
            plugin = self.server.plugin_manager.get_plugin("accessories")
        except Exception:
            return
        if plugin is None or not getattr(plugin, "is_enabled", False):
            return
        try:
            plugin.set_hidden(actor, hidden)
        except Exception:
            self.logger.exception("Не вдалося сховати аксесуари")

    # ---- reports ----

    def create_report(self, reporter: Player, target: tuple[str, str], category: str, text: str) -> str:
        xuid, name = target
        if xuid == pid(reporter):
            return tr(target, 'ely.moderation.__init__.create_report.2')
        if not text.strip():
            return tr(target, 'ely.moderation.__init__.create_report.3')
        loc = reporter.location
        report_id = self.storage.add_report(
            reporter_xuid=pid(reporter),
            reporter_name=reporter.name,
            target_xuid=xuid,
            target_name=name,
            category=category,
            text=text.strip()[: self.max_text],
            created_at=int(time.time()),
            dim=loc.dimension.name,
            x=loc.x,
            y=loc.y,
            z=loc.z,
        )
        self.notify_staff(tr(target, 'ely.moderation.__init__.create_report.4', report_id, reporter.name, name, category))
        self.logger.info(f"Репорт #{report_id}: {reporter.name} -> {name} ({category})")
        return tr(target, 'ely.moderation.__init__.create_report.1', report_id)

    def create_bug(self, reporter: Player, kind: str, text: str) -> str:
        if not text.strip():
            return tr(reporter, 'ely.moderation.__init__.create_report.3')
        loc = reporter.location
        report_id = self.storage.add_report(
            reporter_xuid=pid(reporter),
            reporter_name=reporter.name,
            target_xuid="",
            target_name=ui.BUG_TARGET,
            category=kind,
            text=text.strip()[: self.max_text],
            created_at=int(time.time()),
            dim=loc.dimension.name,
            x=loc.x,
            y=loc.y,
            z=loc.z,
        )
        self.notify_staff(tr(reporter, 'ely.moderation.__init__.create_bug.2', report_id, reporter.name, kind))
        self.logger.info(f"Баг #{report_id}: {reporter.name} ({kind}): {text.strip()[:120]}")
        return tr(reporter, 'ely.moderation.__init__.create_bug.1', report_id)

    # ---- events ----

    @event_handler(priority=EventPriority.LOWEST)
    def on_login(self, event: PlayerLoginEvent) -> None:
        player = event.player
        ban = self.storage.active_ban(pid(player), player.name)
        if ban is not None:
            event.kick_message = self.msg("ban_kick", reason=ban["reason"], until=fmt_ts(ban["expires_at"]))
            event.cancel()

    @event_handler(priority=EventPriority.LOWEST)
    def on_join(self, event: PlayerJoinEvent) -> None:
        player = event.player
        xuid = pid(player)
        ban = self.storage.active_ban(xuid, player.name)
        if ban is not None:  # fallback if the login event did not carry the xuid
            player.kick(self.msg("ban_kick", reason=ban["reason"], until=fmt_ts(ban["expires_at"])))
            return
        # The lock is saved with the player: if they left while frozen, give movement back.
        self.server.scheduler.run_task(self, lambda: self._movement(player, True) if player.is_valid else None, delay=40)
        self.storage.touch(xuid, player.name)
        for text in self.storage.pop_notices(xuid):
            player.send_message(text)
        if player.has_permission("moderation.reports"):
            count = self.storage.count_open_reports()
            if count:
                player.send_message(tr(player, 'ely.moderation.__init__.on_join.1', count))

    @event_handler
    def on_quit(self, event: PlayerQuitEvent) -> None:
        xuid = pid(event.player)
        if xuid in self.frozen:
            self._unfreeze(event.player)
        self.vanished.discard(xuid)

    @event_handler(priority=EventPriority.LOWEST)
    def on_chat(self, event: PlayerChatEvent) -> None:
        mute = self.storage.active_mute(pid(event.player))
        if mute is not None:
            event.cancel()
            event.player.send_message(self.msg("mute_chat", until=fmt_ts(mute["expires_at"]), reason=mute["reason"]))

    @event_handler(priority=EventPriority.HIGH, ignore_cancelled=True)
    def on_move(self, event: PlayerMoveEvent) -> None:
        xuid = pid(event.player)
        if xuid not in self.frozen:
            return
        anchor = self._freeze_at.get(xuid)
        b = event.to_location
        if anchor is None:
            a = event.from_location
            if abs(a.x - b.x) > 0.01 or abs(a.z - b.z) > 0.01 or abs(a.y - b.y) > 0.5:
                event.cancel()
            return
        # Measure from where the player was frozen, so small steps can not add up.
        if (anchor.x - b.x) ** 2 + (anchor.z - b.z) ** 2 > 0.04 or abs(anchor.y - b.y) > 0.6:
            event.cancel()
            player = event.player
            self.server.scheduler.run_task(self, lambda: player.teleport(anchor) if player.is_valid else None, delay=1)

    @event_handler(priority=EventPriority.HIGH, ignore_cancelled=True)
    def on_break(self, event: BlockBreakEvent) -> None:
        if pid(event.player) in self.frozen:
            event.cancel()

    @event_handler(priority=EventPriority.HIGH, ignore_cancelled=True)
    def on_place(self, event: BlockPlaceEvent) -> None:
        if pid(event.player) in self.frozen:
            event.cancel()

    # ---- commands ----

    def on_command(self, sender: CommandSender, command: Command, args: list[str]) -> bool:
        if command.name == "report":
            return self._cmd_report(sender, args)
        return self._cmd_mod(sender, args)

    def _cmd_report(self, sender: CommandSender, args: list[str]) -> bool:
        if not isinstance(sender, Player):
            sender.send_message(tr(sender, 'ely.moderation.__init__.cmd_report.1'))
            return True
        if not args:
            ui.open_report_menu(self, sender)
            return True
        target = self.resolve(args[0])
        if target is None:
            sender.send_message(tr(sender, 'ely.moderation.__init__.cmd_report.2'))
            return True
        text = " ".join(args[1:])
        sender.send_message(self.create_report(sender, target, self.categories[-1], text))
        return True

    def _cmd_mod(self, sender: CommandSender, args: list[str]) -> bool:
        if not self.need(sender, "moderation.use"):
            return True
        sub = args[0].lower() if args else ""
        if sub == "":
            if isinstance(sender, Player):
                ui.open_panel(self, sender)
            else:
                sender.send_message(tr(sender, 'ely.moderation.__init__.cmd_mod.2'))
            return True
        if sub == "reports":
            if isinstance(sender, Player):
                ui.open_reports(self, sender)
            else:
                for r in self.storage.list_reports():
                    sender.send_message(f"#{r['id']} {r['reporter_name']} -> {r['target_name']} [{r['status']}] {r['category']}")
            return True
        if sub == "vanish":
            if isinstance(sender, Player):
                sender.send_message(self.do_vanish(sender))
            return True
        if len(args) < 2:
            return False
        target = self.resolve(args[1])
        if target is None:
            sender.send_message(tr(sender, 'ely.moderation.__init__.cmd_mod.1'))
            return True
        xuid, name = target
        rest = args[2:]
        if sub in ("ban", "mute"):
            seconds = parse_duration(rest[0]) if rest else None
            if seconds is False:
                sender.send_message(tr(sender, 'ely.moderation.__init__.cmd_mod.3'))
                return True
            reason = " ".join(rest[1:]) or tr(sender, 'ely.moderation.__init__.cmd_mod.4')
            fn = self.do_ban if sub == "ban" else self.do_mute
            sender.send_message(fn(sender, xuid, name, seconds, reason))
        elif sub == "unban":
            sender.send_message(self.do_unban(sender, xuid, name))
        elif sub == "unmute":
            sender.send_message(self.do_unmute(sender, xuid, name))
        elif sub == "kick":
            sender.send_message(self.do_kick(sender, xuid, name, " ".join(rest) or tr(sender, 'ely.moderation.__init__.cmd_mod.4')))
        elif sub == "warn":
            sender.send_message(self.do_warn(sender, xuid, name, " ".join(rest) or tr(sender, 'ely.moderation.__init__.cmd_mod.4')))
        elif sub in ("tp", "tphere", "freeze"):
            if sub == "freeze":
                sender.send_message(self.do_freeze(sender, xuid, name))
            elif isinstance(sender, Player):
                sender.send_message(self.do_tp(sender, xuid, name, bring=sub == "tphere"))
        elif sub == "history":
            sender.send_message(ui.history_text(self, xuid, name))
        else:
            return False
        return True

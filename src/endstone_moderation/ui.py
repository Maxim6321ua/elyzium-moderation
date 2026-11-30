import json
import time

from endstone import Player
from endstone.form import ActionForm, Dropdown, ModalForm, TextInput
from .i18n import T, lang_of, tr  # noqa: F401

ICON_BACK = "textures/items/arrow"
BUG_TARGET = "[Баг сервера]"
STATUS = {"new": "§c● новий", "progress": "§e● в роботі", "closed": "§a● закритий"}


def _values(data: str) -> list:
    try:
        v = json.loads(data)
    except (TypeError, ValueError):
        return []
    return v if isinstance(v, list) else []


def _fmt(ts) -> str:
    return time.strftime("%d.%m.%Y %H:%M", time.localtime(ts)) if ts else "-"


def _pid(player: Player) -> str:
    return player.xuid or str(player.unique_id)


# ---------------- player: report ----------------

def open_report_menu(plugin, player: Player) -> None:
    form = ActionForm(title=T('ely.moderation.ui.open_report_menu.1'), content=T('ely.moderation.ui.open_report_menu.2'))
    form.add_button(T('ely.moderation.ui.open_report_menu.3'), icon="textures/ui/elyzium/icon_report",
                    on_click=lambda p: open_report(plugin, p))
    form.add_button(T('ely.moderation.ui.open_report_menu.4'), icon="textures/items/redstone_dust",
                    on_click=lambda p: open_bug(plugin, p))
    player.send_form(form)


# Report categories stay Ukrainian in the database (staff reads them); the dropdown shows them in the reader's language.
CATEGORY_EN = {
    "Чити / нечесна гра": "Cheats / unfair play", "Гріфінг": "Griefing", "Образи / токсичність": "Insults / toxicity",
    "Спам / реклама": "Spam / advertising", "Баг / експлойт": "Bug / exploit", "Інше": "Other",
    "Магазин / економіка": "Shop / economy", "Арена": "Arena", "Шахта / фабрики": "Mine / factories",
    "Платформи / приват": "Platforms / claims", "Аксесуари / пети": "Accessories / pets",
    "Меню / інтерфейс": "Menu / interface", "Лаги / вилітає": "Lag / crashes",
}


def _cat_labels(player, categories: list) -> list:
    if lang_of(player) == "uk":
        return list(categories)
    return [CATEGORY_EN.get(c, c) for c in categories]


def open_bug(plugin, player: Player) -> None:
    def submit(p: Player, data: str) -> None:
        v = _values(data)
        if len(v) < 2:
            return
        try:
            kind = plugin.bug_categories[int(v[0] or 0)]
        except (IndexError, ValueError):
            kind = plugin.bug_categories[-1]
        p.send_message(plugin.create_bug(p, kind, str(v[1] or "")))

    player.send_form(
        ModalForm(
            title=T('ely.moderation.ui.open_bug.1'),
            controls=[
                Dropdown(T('ely.moderation.ui.open_bug.3'), _cat_labels(player, plugin.bug_categories), 0),
                TextInput(T('ely.moderation.ui.open_bug.4'), T('ely.moderation.ui.open_bug.5')),
            ],
            submit_button=T('ely.moderation.ui.open_bug.2'),
            on_submit=submit,
        )
    )


def open_report(plugin, player: Player) -> None:
    others = [p.name for p in plugin.server.online_players if p is not player]
    options = others or [tr(player, 'ely.moderation.ui.open_report.7')]

    def submit(p: Player, data: str) -> None:
        v = _values(data)
        if len(v) < 4:
            return
        manual = str(v[1] or "").strip()
        if manual:
            name = manual
        elif others:
            name = others[int(v[0] or 0)]
        else:
            p.send_message(tr(p, 'ely.moderation.ui.submit.4'))
            return
        target = plugin.resolve(name)
        if target is None:
            p.send_message(tr(p, 'ely.moderation.__init__.cmd_report.2'))
            return
        category = plugin.categories[int(v[2] or 0)]
        p.send_message(plugin.create_report(p, target, category, str(v[3] or "")))

    player.send_form(
        ModalForm(
            title=T('ely.moderation.ui.open_report.1'),
            controls=[
                Dropdown(T('ely.moderation.ui.open_report.2'), options, 0),
                TextInput(T('ely.moderation.ui.open_report.3'), T('ely.moderation.ui.open_report.4')),
                Dropdown(T('ely.moderation.ui.open.1'), _cat_labels(player, plugin.categories), 0),
                TextInput(T('ely.moderation.ui.open_report.5'), T('ely.moderation.ui.open_report.6')),
            ],
            submit_button=T('ely.moderation.ui.open_bug.2'),
            on_submit=submit,
        )
    )


# ---------------- staff: main panel ----------------

def open_panel(plugin, player: Player) -> None:
    s = plugin.storage
    form = ActionForm(title=T('ely.moderation.ui.open_panel.1'), content=T('ely.moderation.ui.open_panel.2', s.count_open_reports()))
    if player.has_permission("moderation.reports"):
        form.add_button(T('ely.moderation.ui.open_panel.6', s.count_open_reports()), icon="textures/items/book_writable",
                        on_click=lambda p: open_reports(plugin, p))
    form.add_button(T('ely.moderation.ui.open_panel.3'), icon="textures/ui/FriendsIcon", on_click=lambda p: open_online(plugin, p))
    form.add_button(T('ely.moderation.ui.open_panel.4'), icon="textures/items/spyglass", on_click=lambda p: open_search(plugin, p))
    if player.has_permission("moderation.ban"):
        form.add_button(T('ely.moderation.ui.open_panel.7'), icon="textures/blocks/barrier", on_click=lambda p: open_bans(plugin, p))
    if player.has_permission("moderation.vanish"):
        on = _pid(player) in plugin.vanished
        form.add_button(tr(player, 'ely.moderation.ui.open_panel.8') + (tr(player, 'ely.moderation.ui.open_panel.9') if on else tr(player, 'ely.moderation.ui.open_panel.10')),
                        icon="textures/items/ender_eye", on_click=lambda p: _vanish(plugin, p))
    form.add_button(T('ely.moderation.ui.open_panel.5'), icon="textures/ui/cancel")
    player.send_form(form)


def _vanish(plugin, player: Player) -> None:
    player.send_message(plugin.do_vanish(player))
    open_panel(plugin, player)


def open_online(plugin, player: Player) -> None:
    form = ActionForm(title=T('ely.moderation.ui.open_online.1'))
    for p in plugin.server.online_players:
        tag = tr(player, 'ely.moderation.ui.open_online.3') if _pid(p) in plugin.frozen else ""
        form.add_button(f"§0{p.name}{tag}", on_click=lambda viewer, t=(_pid(p), p.name): open_target(plugin, viewer, t))
    form.add_button(T('ely.moderation.ui.open_online.2'), icon=ICON_BACK, on_click=lambda p: open_panel(plugin, p))
    player.send_form(form)


def open_search(plugin, player: Player) -> None:
    def submit(p: Player, data: str) -> None:
        v = _values(data)
        query = str(v[0] if v else "").strip()
        if not query:
            open_panel(plugin, p)
            return
        rows = plugin.storage.search_players(query)
        if not rows:
            p.send_message(tr(p, 'ely.moderation.ui.submit.2'))
            open_panel(plugin, p)
            return
        form = ActionForm(title=T('ely.moderation.ui.submit.1', query))
        for r in rows:
            form.add_button(f"§0{r['name']}", on_click=lambda viewer, t=(r["xuid"], r["name"]): open_target(plugin, viewer, t))
        form.add_button(T('ely.moderation.ui.open_online.2'), icon=ICON_BACK, on_click=lambda x: open_panel(plugin, x))
        p.send_form(form)

    player.send_form(ModalForm(title=T('ely.moderation.ui.open_search.1'), controls=[TextInput(T('ely.moderation.ui.open_search.3'), "Steve")],
                               submit_button=T('ely.moderation.ui.open_search.2'), on_submit=submit))


# ---------------- staff: player actions ----------------

def history_text(plugin, xuid: str, name: str) -> str:
    s = plugin.storage
    lines = [f"§l{name}§r"]
    ban = s.active_ban(xuid, name)
    lines.append("§cЗаблокований до: §f" + (_fmt(ban["expires_at"]) if ban and ban["expires_at"] else "назавжди")
                 + f" §7({ban['reason']})" if ban else "§aНе заблокований")
    mute = s.active_mute(xuid)
    lines.append(f"§cУ муті до: §f{_fmt(mute['expires_at']) if mute['expires_at'] else 'назавжди'}" if mute else "§aНе в муті")
    lines.append(f"§7Скарг на гравця: §f{s.reports_against(xuid, name)}")
    warns = s.warns_of(xuid)
    lines.append(f"\n§eПопередження ({len(warns)}):")
    lines += [f"§7{_fmt(w['at'])} §f{w['by_name']}§7: {w['reason']}" for w in warns] or ["§8немає"]
    bans = s.bans_of(xuid)
    lines.append("\n§cБани:")
    lines += [f"§7{_fmt(b['at'])} §f{b['by_name']}§7: {b['reason']}" + ("" if b["active"] else " §8(знято/сплив)")
              for b in bans] or ["§8немає"]
    return "\n".join(lines)


def open_target(plugin, player: Player, target: tuple[str, str]) -> None:
    xuid, name = target
    online = plugin.online_by_xuid(xuid) is not None
    form = ActionForm(title=name, content=history_text(plugin, xuid, name) + (tr(player, 'ely.moderation.ui.open_target.10') if online else tr(player, 'ely.moderation.ui.open_target.11')))

    def has(perm: str) -> bool:
        return player.has_permission(perm)

    def reason_form(title: str, action, with_duration: bool):
        def open_(p: Player) -> None:
            controls = []
            if with_duration:
                controls.append(TextInput(T('ely.moderation.ui.open.3'), "7d", "0"))
            controls.append(TextInput(T('ely.moderation.ui.open.1'), T('ely.moderation.ui.open.1'), ""))

            def submit(p2: Player, data: str) -> None:
                v = [str(x or "").strip() for x in _values(data)]
                if with_duration:
                    from . import parse_duration
                    seconds = parse_duration(v[0] if v else "")
                    if seconds is False:
                        p2.send_message(tr(p2, 'ely.moderation.__init__.cmd_mod.3'))
                        return
                    reason = (v[1] if len(v) > 1 else "") or tr(p, 'ely.moderation.__init__.cmd_mod.4')
                    p2.send_message(action(p2, xuid, name, seconds, reason))
                else:
                    reason = (v[0] if v else "") or tr(p, 'ely.moderation.__init__.cmd_mod.4')
                    p2.send_message(action(p2, xuid, name, reason))
                open_target(plugin, p2, target)

            p.send_form(ModalForm(title=title, controls=controls, submit_button=T('ely.moderation.ui.open.2'), on_submit=submit))
        return open_

    def simple(action, *extra):
        def run(p: Player) -> None:
            p.send_message(action(p, xuid, name, *extra))
            open_target(plugin, p, target)
        return run

    if has("moderation.warn"):
        form.add_button(T('ely.moderation.ui.open_target.1'), on_click=reason_form(tr(player, 'ely.moderation.ui.open_target.12'), plugin.do_warn, False))
    if has("moderation.mute"):
        if plugin.storage.active_mute(xuid):
            form.add_button(T('ely.moderation.ui.open_target.6'), on_click=simple(plugin.do_unmute))
        else:
            form.add_button(T('ely.moderation.ui.open_target.7'), on_click=reason_form(tr(player, 'ely.moderation.ui.open_target.14'), plugin.do_mute, True))
    if online and has("moderation.kick"):
        form.add_button(T('ely.moderation.ui.open_target.2'), on_click=reason_form(tr(player, 'ely.moderation.ui.open_target.13'), plugin.do_kick, False))
    if has("moderation.ban"):
        if plugin.storage.active_ban(xuid, name):
            form.add_button(T('ely.moderation.ui.open_target.8'), on_click=simple(plugin.do_unban))
        else:
            form.add_button(T('ely.moderation.ui.open_target.9'), on_click=reason_form(tr(player, 'ely.moderation.ui.open_target.15'), plugin.do_ban, True))
    if online and has("moderation.tp"):
        form.add_button(T('ely.moderation.ui.open_target.3'), on_click=simple(plugin.do_tp, False))
        form.add_button(T('ely.moderation.ui.open_target.4'), on_click=simple(plugin.do_tp, True))
    if online and has("moderation.freeze"):
        form.add_button(T('ely.moderation.ui.open_target.5'), on_click=simple(plugin.do_freeze))
    form.add_button(T('ely.moderation.ui.open_online.2'), icon=ICON_BACK, on_click=lambda p: open_panel(plugin, p))
    player.send_form(form)


def open_bans(plugin, player: Player) -> None:
    form = ActionForm(title=T('ely.moderation.ui.open_bans.1'))
    for b in plugin.storage.active_bans():
        form.add_button(T('ely.moderation.ui.open_bans.2', b['name'], _fmt(b['expires_at']) if b['expires_at'] else 'назавжди'),
                        on_click=lambda p, t=(b["xuid"], b["name"]): open_target(plugin, p, t))
    form.add_button(T('ely.moderation.ui.open_online.2'), icon=ICON_BACK, on_click=lambda p: open_panel(plugin, p))
    player.send_form(form)


# ---------------- staff: reports ----------------

def open_reports(plugin, player: Player) -> None:
    if not player.has_permission("moderation.reports"):
        player.send_message(tr(player, 'ely.moderation.__init__.need.1'))
        return
    form = ActionForm(title=T('ely.moderation.ui.open_reports.1'))
    rows = plugin.storage.list_reports(only_open=True)
    if not rows:
        form.content = T('ely.moderation.ui.open_reports.2')
    for r in rows:
        form.add_button(f"§2#{r['id']} {_who(r)}\n{STATUS.get(r['status'], r['status'])} §8{r['category']}",
                        on_click=lambda p, rid=r["id"]: open_report_detail(plugin, p, rid))
    form.add_button(T('ely.moderation.ui.open_online.2'), icon=ICON_BACK, on_click=lambda p: open_panel(plugin, p))
    player.send_form(form)


def _is_bug(r) -> bool:
    return r["target_name"] == BUG_TARGET


def _who(r) -> str:
    return "§2Баг сервера" if _is_bug(r) else r["target_name"]


def open_report_detail(plugin, player: Player, report_id: int) -> None:
    r = plugin.storage.get_report(report_id)
    if r is None:
        open_reports(plugin, player)
        return
    bug = _is_bug(r)
    text = (
        tr(player, 'ely.moderation.ui.open_report_detail.9', 'Баг' if bug else 'Скарга', r['id'], STATUS.get(r['status'], r['status']), r['reporter_name'])
        + ("" if bug else tr(player, 'ely.moderation.ui.open_report_detail.10', r['target_name']))
        + tr(player, 'ely.moderation.ui.open_report_detail.5', 'Де' if bug else 'Причина', r['category'], r['text'], _fmt(r['created_at']), r['dim'], f"{r['x']:.0f}", f"{r['y']:.0f}", f"{r['z']:.0f}")
    )
    if not bug:
        text += tr(player, 'ely.moderation.ui.open_report_detail.6', plugin.storage.reports_against(r['target_xuid'] or '', r['target_name']))
    if r["handled_by"]:
        text += tr(player, 'ely.moderation.ui.open_report_detail.7', r['handled_by'], _fmt(r['handled_at']))
    if r["comment"]:
        text += tr(player, 'ely.moderation.ui.open_report_detail.8', r['comment'])

    target = None if bug else plugin.resolve(r["target_name"])
    form = ActionForm(title=f"{tr(player, 'ely.moderation.ui.open_report_detail.12') if bug else tr(player, 'ely.moderation.ui.open_report_detail.13')} #{r['id']}", content=text)

    def take(p: Player) -> None:
        plugin.storage.set_report(report_id, "progress", p.name)
        open_report_detail(plugin, p, report_id)

    def close(p: Player) -> None:
        def submit(p2: Player, data: str) -> None:
            v = _values(data)
            comment = str(v[0] if v else "").strip() or (tr(p, 'ely.moderation.ui.submit.7') if bug else tr(p, 'ely.moderation.ui.submit.8'))
            plugin.storage.set_report(report_id, "closed", p2.name, comment)
            if bug:
                note = tr(p, 'ely.moderation.ui.submit.5', report_id, comment)
            else:
                note = tr(p, 'ely.moderation.ui.submit.6', report_id, r['target_name'], comment)
            reporter = plugin.online_by_xuid(r["reporter_xuid"])
            if reporter is not None:
                reporter.send_message(note)
            else:
                plugin.storage.add_notice(r["reporter_xuid"], note)
            p2.send_message(tr(p2, 'ely.moderation.ui.submit.3', report_id))
            open_reports(plugin, p2)

        p.send_form(ModalForm(title=T('ely.moderation.ui.close.1', report_id),
                              controls=[TextInput(T('ely.moderation.ui.close.3'), tr(p, 'ely.moderation.ui.close.4') if bug else tr(p, 'ely.moderation.ui.close.5'))],
                              submit_button=T('ely.moderation.ui.close.2'), on_submit=submit))

    def to_place(p: Player) -> None:
        if not p.has_permission("moderation.tp"):
            p.send_message(tr(p, 'ely.moderation.__init__.need.1'))
            return
        dim = p.dimension
        if dim.name != r["dim"]:
            p.send_message(tr(p, 'ely.moderation.ui.to_place.2'))
            return
        from endstone.level import Location
        p.teleport(Location(dim, r["x"], r["y"], r["z"]))
        p.send_message(tr(p, 'ely.moderation.ui.to_place.1'))

    if r["status"] == "new":
        form.add_button(T('ely.moderation.ui.open_report_detail.2'), on_click=take)
    if r["status"] != "closed":
        form.add_button(T('ely.moderation.ui.open_report_detail.3'), on_click=close)
    if target is not None:
        form.add_button(T('ely.moderation.ui.open_report_detail.4'), on_click=lambda p: open_target(plugin, p, target))
    form.add_button(T('ely.moderation.ui.open_report_detail.1'), on_click=to_place)
    form.add_button(T('ely.moderation.ui.open_online.2'), icon=ICON_BACK, on_click=lambda p: open_reports(plugin, p))
    player.send_form(form)

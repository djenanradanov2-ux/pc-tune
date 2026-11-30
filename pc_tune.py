#!/usr/bin/env python3
"""PC Tune: a few reversible performance settings for CachyOS."""
import json
import os
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

STATE = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "pc-tune/undo.json"
SCHED = Path("/sys/kernel/sched_ext")
NET = Path("/sys/class/net")
BOOST = Path("/sys/devices/system/cpu/intel_pstate/hwp_dynamic_boost")
UNAVAILABLE = "unavailable"
USES_MORE_POWER = {"power", "wifi", "boost"}


@dataclass
class Tweak:
    key: str
    title: str
    description: str
    target: str
    changeable: tuple[str, ...]  # starting values we know how to restore
    read: Callable[[], str]
    command: Callable[[str], list[str]]


def output(*command):
    # `systemctl is-enabled` exits non-zero for "disabled", so only stdout matters.
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return UNAVAILABLE
    return result.stdout.strip() or UNAVAILABLE


def read_scheduler():
    try:
        if (SCHED / "state").read_text().strip() == "disabled":
            return "off"
        name = (SCHED / "root/ops").read_text().strip()
    except OSError:
        return UNAVAILABLE
    return "bpfland" if name.startswith("bpfland") else name


def scheduler_command(value):
    if value == "bpfland":
        return ["pkexec", "scxctl", "start", "--sched", "bpfland", "--mode", "auto"]
    return ["pkexec", "scxctl", "stop"]


def timer_command(value):
    action = "enable" if value == "enabled" else "disable"
    return ["pkexec", "systemctl", action, "--now", "paccache.timer"]


def wifi_device():
    # shortcut: only the first Wi-Fi adapter, extend if someone uses several
    return next((path.parent.name for path in sorted(NET.glob("*/wireless"))), "")


def read_wifi():
    device = wifi_device()
    text = output("iw", "dev", device, "get", "power_save") if device else ""
    return {"Power save: on": "power saving on",
            "Power save: off": "power saving off"}.get(text, UNAVAILABLE)


def wifi_command(value):
    return ["pkexec", "iw", "dev", wifi_device(), "set", "power_save",
            "off" if value == "power saving off" else "on"]


def read_boost():
    try:
        return {"0": "off", "1": "on"}.get(BOOST.read_text().strip(), UNAVAILABLE)
    except OSError:
        return UNAVAILABLE


def boost_command(value):
    return ["pkexec", "sh", "-c", 'echo "$1" > "$2"', "sh", "1" if value == "on" else "0", str(BOOST)]


TWEAKS = [
    Tweak("power", "Performance power profile",
          "Lets the processor favor speed. Uses more power and makes more heat and fan noise, "
          "so it is best when plugged in. KDE power settings may change it again.",
          "performance", ("balanced", "power-saver"),
          lambda: output("powerprofilesctl", "get"),
          lambda value: ["powerprofilesctl", "set", value]),
    Tweak("scheduler", "Responsive CPU scheduler (bpfland)",
          "Favors the apps you are using when the processor is busy. Results vary. "
          "Lasts until you restart. Needs your password.",
          "bpfland", ("off",), read_scheduler, scheduler_command),
    Tweak("boost", "Faster CPU boost after waiting (Intel)",
          "Briefly raises the processor's minimum speed for tasks that were waiting on the disk "
          "or other input/output. Gains vary, and it uses more power. Lasts until you restart. "
          "Needs your password.",
          "on", ("off",), read_boost, boost_command),
    Tweak("wifi", "Lower Wi-Fi delay",
          "Turns off Wi-Fi power saving, which can reduce lag in online games and calls. It won't "
          "make your internet plan faster, and uses more battery. May reset when you reconnect "
          "or restart. Needs your password.",
          "power saving off", ("power saving on",), read_wifi, wifi_command),
    Tweak("cleanup", "Weekly package cache cleanup",
          "Saves disk space, not speed. Uses your paccache settings to remove old downloaded "
          "packages. Undo turns this off but can't bring back removed files. Needs your password.",
          "enabled", ("disabled",),
          lambda: output("systemctl", "is-enabled", "paccache.timer"), timer_command),
]


def load_undo():
    try:
        saved = json.loads(STATE.read_text())
    except FileNotFoundError:
        return {}
    if not isinstance(saved, dict):
        raise ValueError(f"Undo file is damaged: {STATE}")
    return {t.key: saved[t.key] for t in TWEAKS if saved.get(t.key) in t.changeable}


def save_undo(saved):
    STATE.parent.mkdir(parents=True, exist_ok=True)
    temporary = STATE.with_suffix(".tmp")
    temporary.write_text(json.dumps(saved))
    temporary.replace(STATE)


def change(tweak, value):
    """Return an error message, or an empty string once the change is verified."""
    try:
        result = subprocess.run(tweak.command(value), capture_output=True, text=True)
    except OSError as error:
        return str(error)
    if result.returncode:
        return (result.stderr or result.stdout).strip() or "Cancelled or failed."
    for _ in range(20):  # schedulers take a moment to load and unload
        if tweak.read() == value:
            return ""
        time.sleep(0.25)
    return "The command finished, but the setting did not change."


def optimize(keys):
    saved, messages = load_undo(), []
    for tweak in (t for t in TWEAKS if t.key in keys):
        before = tweak.read()
        if before not in tweak.changeable:
            messages.append(f"{tweak.title}: left alone (now {before}).")
            continue
        # Saved first, so a crash mid-change can still be undone.
        saved[tweak.key] = before
        save_undo(saved)
        error = change(tweak, tweak.target)
        if error and tweak.read() == before:
            del saved[tweak.key]
            save_undo(saved)
        messages.append(f"{tweak.title}: {error or 'done.'}")
    return messages


def undo():
    saved, messages = load_undo(), []
    for tweak in (t for t in TWEAKS if t.key in saved):
        now, error = tweak.read(), ""
        if now == UNAVAILABLE:
            error = "can't read the current setting. Try again later."
            message = error
        elif now == tweak.target:
            error = change(tweak, saved[tweak.key])
            message = error or "restored."
        else:
            message = f"already changed, left alone (now {now})."
        messages.append(f"{tweak.title}: {message}")
        if not error:
            del saved[tweak.key]
            save_undo(saved)
    return messages


def on_battery():
    online = []
    for supply in Path("/sys/class/power_supply").glob("*"):
        try:
            if (supply / "type").read_text().strip() == "Mains":
                online.append((supply / "online").read_text().strip() == "1")
        except OSError:
            pass
    return bool(online) and not any(online)


def build_window(app):
    import gi
    gi.require_version("Gtk", "4.0")
    from gi.repository import GLib, Gtk, Pango

    def label(text="", *classes):
        widget = Gtk.Label(label=text, xalign=0, wrap=True, max_width_chars=58)
        widget.set_wrap_mode(Pango.WrapMode.WORD_CHAR)
        for name in classes:
            widget.add_css_class(name)
        return widget

    page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18, margin_top=24,
                   margin_bottom=24, margin_start=24, margin_end=24)
    page.append(label("Optimize this PC", "title-1"))
    page.append(label("CachyOS already tunes memory and disk access. These are optional extras."))

    rows = {}
    for tweak in TWEAKS:
        row = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        check, status = Gtk.CheckButton(label=tweak.title), label("", "caption")
        for widget in (check, label(tweak.description), status):
            row.append(widget)
        page.append(row)
        rows[tweak.key] = check, status

    # Outside the scrolling list, so buttons and errors are always visible.
    footer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_top=12,
                     margin_bottom=18, margin_start=24, margin_end=24)
    buttons = Gtk.Box(spacing=12, halign=Gtk.Align.END)
    undo_button = Gtk.Button(label="Undo changes")
    optimize_button = Gtk.Button(label="Optimize selected")
    optimize_button.add_css_class("suggested-action")
    buttons.append(undo_button)
    buttons.append(optimize_button)
    footer.append(buttons)
    result = label()
    result.set_selectable(True)
    footer.append(result)

    def selected():
        return {key for key, (check, _) in rows.items() if check.get_active()}

    def show(values, can_undo, messages, first):
        for tweak in TWEAKS:
            check, status = rows[tweak.key]
            value = values[tweak.key]
            available = value in tweak.changeable
            check.set_sensitive(available)
            # Later refreshes never re-tick something the user left out.
            if first:
                check.set_active(available and not (tweak.key in USES_MORE_POWER and on_battery()))
            elif not available:
                check.set_active(False)
            status.set_label(f"Now: {value}" + (" (already set)" if value == tweak.target else ""))
        undo_button.set_sensitive(can_undo)
        optimize_button.set_sensitive(bool(selected()))
        result.set_label("\n".join(messages))

    def run(action=None, first=False):
        undo_button.set_sensitive(False)
        optimize_button.set_sensitive(False)
        for check, _ in rows.values():
            check.set_sensitive(False)
        result.set_label("Working…" if action else "Checking…")

        def work():
            can_undo = False
            try:
                messages = action() if action else []
                can_undo = bool(load_undo())
            except (OSError, ValueError) as error:
                messages = [f"Couldn't finish: {error}"]
            values = {t.key: t.read() for t in TWEAKS}
            GLib.idle_add(show, values, can_undo, messages, first)

        threading.Thread(target=work).start()

    def on_optimize(_button):
        keys = selected()
        run(lambda: optimize(keys))

    optimize_button.connect("clicked", on_optimize)
    undo_button.connect("clicked", lambda _button: run(undo))
    for check, _ in rows.values():
        check.connect("toggled", lambda c: c.get_sensitive()
                      and optimize_button.set_sensitive(bool(selected())))

    scroll = Gtk.ScrolledWindow(child=page, hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True)
    content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    content.append(scroll)
    content.append(footer)
    window = Gtk.ApplicationWindow(application=app, title="PC Tune", default_width=560,
                                   default_height=820, child=content)
    run(first=True)
    return window


def main():
    import gi
    gi.require_version("Gtk", "4.0")
    from gi.repository import Gtk

    app = Gtk.Application(application_id="local.pctune.App")
    app.connect("activate", lambda a: (a.get_active_window() or build_window(a)).present())
    return app.run()


if __name__ == "__main__":
    raise SystemExit(main())

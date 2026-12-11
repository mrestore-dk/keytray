"""Tekster på dansk og engelsk."""
from __future__ import annotations

import locale

STRINGS = {
    "da": {
        "not_connected": "Musen er ikke forbundet",
        "battery": "Batteri: {level}%",
        "battery_unknown": "Batteri: ukendt",
        "charging": "lader",
        "remaining": "ca. {time} tilbage",
        "active_profile": "Aktiv profil: {p}",
        "switch_profile": "Skift profil",
        "profile": "Profil {n}",
        "next_profile": "Næste profil",
        "auto_profile": "Automatisk profil til spil",
        "game_rules": "Spilregler",
        "no_rules": "Ingen regler endnu",
        "remove_rule": "Fjern {exe}",
        "assign_active": "Tilknyt aktivt program til profil {n} (om 5 sek.)",
        "assign_started": "Skift til spillet nu. Det aktive program bliver tilknyttet profil {n} om 5 sek.",
        "assigned": "{exe} → profil {n}",
        "refresh": "Opdater nu",
        "info": "Musinfo",
        "info_dpi": "DPI: {v}",
        "info_poll": "Polling-rate: {v} Hz",
        "info_conn": "Forbindelse: {v}",
        "info_fw": "Firmware: {v}",
        "conn_wired": "Kabel",
        "conn_2.4g": "2.4G-modtager",
        "copy_info": "Kopiér info",
        "copied": "Musinfo kopieret",
        "settings": "Indstillinger",
        "icon_bars": "Ikon: batteri-trin",
        "icon_number": "Ikon: procenttal",
        "update_every": "Opdater hvert {label}",
        "u30": "30. sek.", "u60": "minut", "u300": "5. minut",
        "hotkeys": "Genvejstaster (Ctrl+Alt+1-5, Ctrl+Alt+0 = næste)",
        "notify_profile": "Vis besked ved profilskift",
        "notify_full": "Besked når batteriet er fuldt opladet",
        "autostart": "Start med Windows",
        "language": "Sprog",
        "edit_settings": "Redigér settings.json",
        "reload": "Genindlæs indstillinger",
        "diagnostics": "Diagnostik",
        "list_devices": "Vis Keychron-enheder",
        "listen": "Lyt på rapporter i 30 sek.",
        "open_log": "Åbn log",
        "open_battery_log": "Åbn batterilog (CSV)",
        "battery_report": "Batterirapport med grafer",
        "open_folder": "Åbn programmappe",
        "open_launcher": "Åbn Keychron Launcher",
        "about": "Om KeyTray {v} · mrestore",
        "quit": "Afslut",
        "low_battery": "Lavt batteri: {level}%. Tid til at skifte batteri.",
        "full_battery": "Batteriet er fuldt opladet.",
        "profile_set": "Profil {n}",
        "profile_failed": "Kunne ikke skifte profil: {e}",
        "reloaded": "Indstillinger genindlæst",
        "config_error": "Fejl i konfiguration: {e}",
        "listening": "Lytter på {n} interface(s) i 30 sek.",
        "manual": "manuelt", "default": "standard", "hotkey": "genvej",
        "tooltip_off": "{name}: ikke forbundet",
    },
    "en": {
        "not_connected": "Mouse not connected",
        "battery": "Battery: {level}%",
        "battery_unknown": "Battery: unknown",
        "charging": "charging",
        "remaining": "about {time} left",
        "active_profile": "Active profile: {p}",
        "switch_profile": "Switch profile",
        "profile": "Profile {n}",
        "next_profile": "Next profile",
        "auto_profile": "Automatic profile for games",
        "game_rules": "Game rules",
        "no_rules": "No rules yet",
        "remove_rule": "Remove {exe}",
        "assign_active": "Assign active app to profile {n} (in 5 s)",
        "assign_started": "Switch to the game now. The active app will be assigned to profile {n} in 5 seconds.",
        "assigned": "{exe} → profile {n}",
        "refresh": "Refresh now",
        "info": "Mouse info",
        "info_dpi": "DPI: {v}",
        "info_poll": "Polling rate: {v} Hz",
        "info_conn": "Connection: {v}",
        "info_fw": "Firmware: {v}",
        "conn_wired": "Wired",
        "conn_2.4g": "2.4G receiver",
        "copy_info": "Copy info",
        "copied": "Mouse info copied",
        "settings": "Settings",
        "icon_bars": "Icon: battery bars",
        "icon_number": "Icon: percentage",
        "update_every": "Update every {label}",
        "u30": "30 s", "u60": "minute", "u300": "5 minutes",
        "hotkeys": "Hotkeys (Ctrl+Alt+1-5, Ctrl+Alt+0 = next)",
        "notify_profile": "Notify on profile change",
        "notify_full": "Notify when fully charged",
        "autostart": "Start with Windows",
        "language": "Language",
        "edit_settings": "Edit settings.json",
        "reload": "Reload settings",
        "diagnostics": "Diagnostics",
        "list_devices": "List Keychron devices",
        "listen": "Listen to reports for 30 s",
        "open_log": "Open log",
        "open_battery_log": "Open battery log (CSV)",
        "battery_report": "Battery report with charts",
        "open_folder": "Open app folder",
        "open_launcher": "Open Keychron Launcher",
        "about": "About KeyTray {v} · mrestore",
        "quit": "Quit",
        "low_battery": "Low battery: {level}%. Time to swap the battery.",
        "full_battery": "Battery fully charged.",
        "profile_set": "Profile {n}",
        "profile_failed": "Could not switch profile: {e}",
        "reloaded": "Settings reloaded",
        "config_error": "Configuration error: {e}",
        "listening": "Listening on {n} interface(s) for 30 s",
        "manual": "manual", "default": "default", "hotkey": "hotkey",
        "tooltip_off": "{name}: not connected",
    },
}


def system_language() -> str:
    try:
        lang = (locale.getlocale()[0] or "").lower()
    except Exception:
        lang = ""
    return "da" if lang.startswith(("da", "danish")) else "en"


class T:
    def __init__(self, lang: str = "auto"):
        self.set(lang)

    def set(self, lang: str):
        self.lang = system_language() if lang == "auto" else (lang if lang in STRINGS else "en")

    def __call__(self, key: str, **kw) -> str:
        s = STRINGS[self.lang].get(key) or STRINGS["en"].get(key, key)
        return s.format(**kw) if kw else s

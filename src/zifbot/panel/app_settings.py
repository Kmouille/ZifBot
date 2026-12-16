"""Dialog for the panel's own preferences: theme, size, always on top. Saved at once, with a reset."""

import dataclasses
from collections.abc import Callable

import customtkinter as ctk

from zifbot.panel import strings
from zifbot.panel import tokens as tk
from zifbot.panel import widgets as w
from zifbot.settings import UI_SCALINGS, Settings, load_settings, save_settings


def apply_panel_settings(window: ctk.CTk, settings: Settings) -> None:
    ctk.set_appearance_mode(settings.appearance)
    ctk.set_widget_scaling(settings.ui_scaling / 100)
    window.attributes("-topmost", settings.always_on_top)


class AppSettingsDialog(ctk.CTkToplevel):
    def __init__(self, window: ctk.CTk, on_close: Callable[[], None]):
        super().__init__(window, fg_color=tk.SURFACE)
        self.window = window
        self.on_close = on_close
        self.title(strings.APP_SETTINGS_TITLE)
        self.resizable(False, False)
        self.transient(window)

        w.label(self, strings.APP_SETTINGS_TITLE, tk.SIZE_TITLE, weight="bold", anchor="w").pack(
            fill="x", padx=tk.SPACE_6, pady=(tk.SPACE_6, tk.SPACE_3)
        )
        panel = w.card(self)
        panel.pack(fill="both", expand=True, padx=tk.SPACE_6)
        body = ctk.CTkFrame(panel, fg_color="transparent")
        body.pack(fill="both", padx=tk.SPACE_6, pady=tk.SPACE_4)

        appearance_names = list(strings.APPEARANCE_CHOICES.values())
        w.label(body, strings.APPEARANCE_LABEL, tk.SIZE_SMALL, tk.MUTED, anchor="w").pack(fill="x")
        self.appearance_menu = w.keyboard_option_menu(
            ctk.CTkOptionMenu(
                body,
                values=appearance_names,
                font=tk.font(),
                fg_color=tk.ACCENT,
                button_color=tk.ACCENT,
                button_hover_color=tk.ACCENT_HOVER,
                text_color=tk.ON_FILL,
                command=lambda _value: self._save(),
            )
        )
        self.appearance_menu.pack(anchor="w", pady=(tk.SPACE_1, tk.SPACE_4))

        w.label(body, strings.SCALING_LABEL, tk.SIZE_SMALL, tk.MUTED, anchor="w").pack(fill="x")
        self.scaling_menu = w.keyboard_option_menu(
            ctk.CTkOptionMenu(
                body,
                values=[f"{value} %" for value in UI_SCALINGS],
                font=tk.font(),
                fg_color=tk.ACCENT,
                button_color=tk.ACCENT,
                button_hover_color=tk.ACCENT_HOVER,
                text_color=tk.ON_FILL,
                command=lambda _value: self._save(),
            )
        )
        self.scaling_menu.pack(anchor="w", pady=(tk.SPACE_1, tk.SPACE_4))

        self.topmost_switch = w.switch(body, strings.ALWAYS_ON_TOP, command=self._save)
        self.topmost_switch.pack(anchor="w", pady=(0, tk.SPACE_2))

        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", padx=tk.SPACE_6, pady=tk.SPACE_6)
        w.secondary_button(row, strings.RESET_APP_SETTINGS, self._reset).pack(side="left")
        w.secondary_button(row, strings.CLOSE, self.close).pack(side="right")

        self.bind("<Escape>", lambda _event: self.close())
        self.protocol("WM_DELETE_WINDOW", self.close)
        self._fill(load_settings())
        self.after(100, self.focus_force)

    def _fill(self, settings: Settings) -> None:
        self.appearance_menu.set(strings.APPEARANCE_CHOICES[settings.appearance])
        self.scaling_menu.set(f"{settings.ui_scaling} %")
        (self.topmost_switch.select if settings.always_on_top else self.topmost_switch.deselect)()

    def _save(self) -> None:
        appearance = next(key for key, name in strings.APPEARANCE_CHOICES.items() if name == self.appearance_menu.get())
        settings = dataclasses.replace(
            load_settings(),
            appearance=appearance,
            ui_scaling=int(self.scaling_menu.get().removesuffix(" %")),
            always_on_top=bool(self.topmost_switch.get()),
        )
        save_settings(settings)
        apply_panel_settings(self.window, settings)

    def _reset(self) -> None:
        defaults = Settings()
        self._fill(defaults)
        self._save()

    def close(self) -> None:
        self.destroy()
        self.on_close()

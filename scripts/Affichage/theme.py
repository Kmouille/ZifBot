import sys
import customtkinter as ctk

# ── Palette ────────────────────────────────────────────────────────────
BG = "#12121c"          # fond de la zone principale
SIDEBAR = "#0a0a11"     # barre latérale
CARD = "#1b1b2a"        # cartes / panneaux
CARD_HOVER = "#242438"
BORDER = "#2a2a40"
ACCENT = "#2f3df0"      # bleu de la marque (dérivé de l'ancien #0207ab)
ACCENT_HOVER = "#4755ff"
TEXT = "#e8e8f2"
MUTED = "#8b8ba6"
OK = "#3ddc97"
DANGER = "#ff5c6c"
WARN = "#ffb84d"

# ── Polices ────────────────────────────────────────────────────────────
if sys.platform.startswith("win"):
    FONT, MONO = "Segoe UI", "Consolas"
elif sys.platform == "darwin":
    FONT, MONO = "Helvetica Neue", "Menlo"
else:
    FONT, MONO = "DejaVu Sans", "DejaVu Sans Mono"


def font(size=14, weight="normal"):
    return ctk.CTkFont(family=FONT, size=size, weight=weight)


def mono(size=12, weight="normal"):
    return ctk.CTkFont(family=MONO, size=size, weight=weight)


class BasePage(ctk.CTkFrame):
    """Page de contenu : titre + sous-titre, placée dans la colonne 1."""

    def __init__(self, master, title, subtitle="", **kwargs):
        super().__init__(master, corner_radius=0, fg_color=BG, **kwargs)
        self.app = master
        self.grid(row=0, column=1, sticky="nsew")

        self.header = ctk.CTkFrame(self, fg_color="transparent")
        self.header.pack(fill="x", padx=32, pady=(28, 8))

        self.title_label = ctk.CTkLabel(
            self.header, text=title, font=font(26, "bold"), text_color=TEXT, anchor="w"
        )
        self.title_label.pack(anchor="w")

        if subtitle:
            ctk.CTkLabel(
                self.header, text=subtitle, font=font(13), text_color=MUTED, anchor="w"
            ).pack(anchor="w", pady=(2, 0))


def card(master, **kwargs):
    return ctk.CTkFrame(
        master, fg_color=CARD, corner_radius=12, border_width=1, border_color=BORDER, **kwargs
    )


def primary_button(master, text, command, **kwargs):
    opts = dict(
        font=font(14, "bold"), fg_color=ACCENT, hover_color=ACCENT_HOVER,
        corner_radius=8, height=38,
    )
    opts.update(kwargs)  # les valeurs passées par l'appelant l'emportent
    return ctk.CTkButton(master, text=text, command=command, **opts)


def secondary_button(master, text, command, **kwargs):
    opts = dict(
        font=font(14), fg_color=CARD_HOVER, hover_color=BORDER, text_color=TEXT,
        corner_radius=8, height=38,
    )
    opts.update(kwargs)
    return ctk.CTkButton(master, text=text, command=command, **opts)
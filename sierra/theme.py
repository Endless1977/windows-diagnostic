"""Neon-blauw thema, in dezelfde stijl als TempRGB: donkerblauw, gloeiende blauwe randen, afgeronde panelen."""
import json
import os
import tempfile

import customtkinter as ctk

ACCENT, ACCENT_LIGHT = "#1E9BFF", "#5CC4FF"
BG, PANEL, PANEL2 = "#050B18", "#081429", "#0B1A33"
BORDER, GLOW, GLOW_DIM = "#1A4F8F", "#2C8BFF", "#0B2E5C"
TEXT, MUTED = "#E8F2FF", "#8FA9C9"
ORANGE, GREEN, RED = "#FF8A1E", "#22D36B", "#FF4D6D"
BTN, BTN_HOVER, FIELD = "#0E2A55", "#15407C", "#07142A"


def _pair(c):
    return [c, c]


def apply():
    """Laad het thema (moet vóór het maken van het hoofdvenster)."""
    base = os.path.join(os.path.dirname(ctk.__file__), "assets", "themes", "blue.json")
    with open(base, encoding="utf-8") as f:
        t = json.load(f)
    t["CTk"]["fg_color"] = _pair(BG)
    t["CTkToplevel"] = {"fg_color": _pair(BG)}
    t["CTkFrame"].update(corner_radius=12, fg_color=_pair(PANEL), top_fg_color=_pair(PANEL2), border_color=_pair(GLOW))
    t["CTkButton"].update(corner_radius=8, border_width=1, fg_color=_pair(BTN), hover_color=_pair(BTN_HOVER),
                          border_color=_pair(ACCENT), text_color=_pair(TEXT))
    t["CTkCheckBox"].update(corner_radius=5, border_width=2, fg_color=_pair(ACCENT), border_color=_pair(ACCENT),
                            hover_color=_pair(ACCENT_LIGHT), checkmark_color=_pair("#FFFFFF"), text_color=_pair(TEXT))
    t["CTkEntry"].update(corner_radius=7, border_width=1, fg_color=_pair(FIELD), border_color=_pair("#24508A"),
                         text_color=_pair(TEXT), placeholder_text_color=_pair(MUTED))
    t["CTkTextbox"].update(corner_radius=10, border_width=1, fg_color=_pair(PANEL), border_color=_pair(BORDER),
                           text_color=_pair("#D5E6FA"), scrollbar_button_color=_pair(BORDER),
                           scrollbar_button_hover_color=_pair(ACCENT))
    t["CTkSegmentedButton"].update(corner_radius=8, border_width=1, fg_color=_pair(FIELD), selected_color=_pair("#1673D6"),
                                   selected_hover_color=_pair("#1E8CF0"), unselected_color=_pair("#0E2346"),
                                   unselected_hover_color=_pair("#12305E"), text_color=_pair(TEXT))
    t["CTkScrollbar"].update(button_color=_pair(BORDER), button_hover_color=_pair(ACCENT))
    t["CTkLabel"]["text_color"] = _pair(TEXT)
    t["CTkProgressBar"].update(fg_color=_pair("#1A2B45"), progress_color=_pair(ACCENT))
    path = os.path.join(tempfile.gettempdir(), "sierra_neon_theme.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(t, f)
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme(path)

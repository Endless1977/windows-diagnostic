"""Hoofdvenster van Sierra Diagnostics (tabbladen)."""
import sys

import customtkinter as ctk

from . import __version__
from .common import IS_WINDOWS, asset_path, is_admin, relaunch_as_admin
from . import theme
from .widgets import BG, CARD, CYAN, EDGE, GOLD, GREY, GREEN, RED, button

TABS = ["Diagnose", "Processen", "Netwerk", "Beveiliging", "Restanten", "Onderdelen", "Drivers"]


class SierraApp(ctk.CTk):
    def __init__(self, start_tab=None):
        theme.apply()
        super().__init__()
        self.title(f"Sierra Diagnostics {__version__}")
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        w, h = min(1280, sw - 60), min(860, sh - 160)   # ruimte laten voor de taakbalk
        self.geometry(f"{w}x{h}+{max(0, (sw - w) // 2)}+{max(0, (sh - h - 60) // 2)}")
        self.minsize(820, 520)
        self.configure(fg_color=BG)
        self.admin = is_admin()
        try:
            from PIL import Image
            img = Image.open(asset_path("wapen.png"))
            self._wapen = ctk.CTkImage(light_image=img, dark_image=img, size=(int(40 * img.width / img.height), 40))
        except Exception:
            self._wapen = None
        self._build_header()
        self._build_statusbar()      # eerst onderaan vastzetten, dan vult het tabblad de rest
        self.tabview = ctk.CTkTabview(self, fg_color=theme.BG, border_width=0, corner_radius=12,
                                      segmented_button_fg_color=theme.BG, segmented_button_selected_color="#1673D6",
                                      segmented_button_selected_hover_color="#1E8CF0", segmented_button_unselected_color="#0E2346",
                                      segmented_button_unselected_hover_color="#12305E", text_color=theme.TEXT, command=self._on_tab)
        self.tabview._segmented_button.configure(font=("Segoe UI", 13, "bold"), height=36, corner_radius=10, border_width=2)
        self.tabview.pack(fill="both", expand=True, padx=10, pady=(0, 4))
        self.tabs = {}
        from .tabs.beveiliging import BeveiligingTab
        from .tabs.diagnose import DiagnoseTab
        from .tabs.drivers import DriversTab
        from .tabs.netwerk import NetwerkTab
        from .tabs.onderdelen import OnderdelenTab
        from .tabs.processen import ProcessenTab
        from .tabs.restanten import RestantenTab
        classes = {"Diagnose": DiagnoseTab, "Processen": ProcessenTab, "Netwerk": NetwerkTab, "Beveiliging": BeveiligingTab,
                   "Restanten": RestantenTab, "Onderdelen": OnderdelenTab, "Drivers": DriversTab}
        for name in TABS:
            frame = self.tabview.add(name)
            cls = classes[name]
            tab = cls(frame) if name == "Diagnose" else cls(frame, self)
            tab.pack(fill="both", expand=True)
            self.tabs[name] = tab
        if start_tab in TABS:
            self.tabview.set(start_tab)
        self.after(200, self._on_tab)

    def _on_tab(self):
        tab = self.tabs.get(self.tabview.get())
        if hasattr(tab, "on_show"):
            tab.on_show()

    def _build_header(self):
        ring = ctk.CTkFrame(self, fg_color=BG, border_width=3, border_color=theme.GLOW_DIM, corner_radius=16)   # zachte gloed
        ring.pack(fill="x", padx=12, pady=(10, 8))
        head = ctk.CTkFrame(ring, fg_color=theme.PANEL, border_width=2, border_color=theme.GLOW, corner_radius=12)
        head.pack(fill="x", padx=2, pady=2)
        if self._wapen:
            ctk.CTkLabel(head, image=self._wapen, text="").pack(side="left", padx=(14, 12), pady=8)
        box = ctk.CTkFrame(head, fg_color="transparent")
        box.pack(side="left", pady=6)
        ctk.CTkLabel(box, text="SIERRA DIAGNOSTICS", font=("Bahnschrift", 22, "bold"), text_color=theme.ACCENT_LIGHT, anchor="w").pack(anchor="w")
        ctk.CTkLabel(box, text="Windows-diagnose, opschonen, netwerk, beveiliging en drivers", font=("Segoe UI", 11),
                     text_color=GREY, anchor="w").pack(anchor="w")
        self._stripes(head).pack(side="right", padx=(8, 14))
        right = ctk.CTkFrame(head, fg_color="transparent")
        right.pack(side="right", padx=8)
        if not IS_WINDOWS:
            ctk.CTkLabel(right, text="Demo-modus (geen Windows): Windows-functies zijn uitgeschakeld", text_color=GREY,
                         font=("Segoe UI", 11)).pack()
        elif self.admin:
            ctk.CTkLabel(right, text="● Administrator", text_color=GREEN, font=("Segoe UI", 12, "bold")).pack()
        else:
            button(right, "Herstart als administrator", self._elevate, "gold").pack(side="right", padx=(8, 0))
            ctk.CTkLabel(right, text="Beperkte rechten: alleen-lezen werkt,\nwijzigingen vragen admin", text_color=GOLD,
                         font=("Segoe UI", 11), justify="right").pack(side="right")

    def _stripes(self, master):
        """Schuine blauwe streepjes, zoals rechtsboven in TempRGB."""
        import tkinter as tk
        c = tk.Canvas(master, width=132, height=44, bg=theme.PANEL, highlightthickness=0)
        cols = ["#0A4A9E", "#0E64C8", "#1673D6", "#1E8CF0", "#5CC4FF"]
        for i, col in enumerate(cols):
            x = 8 + i * 24
            c.create_polygon(x + 12, 4, x + 26, 4, x + 14, 40, x, 40, fill=col, outline="")
        return c

    def _build_statusbar(self):
        bar = ctk.CTkFrame(self, fg_color=theme.PANEL, corner_radius=0, border_width=0, height=30)
        bar.pack(side="bottom", fill="x")
        line = ctk.CTkFrame(bar, fg_color=theme.GLOW_DIM, height=2, corner_radius=0)
        line.pack(side="top", fill="x")
        items = [("Windows" if IS_WINDOWS else "Demo-modus", GREEN if IS_WINDOWS else GOLD),
                 (f"administrator: {'ja' if self.admin else 'nee'}", GREEN if self.admin else GOLD),
                 ("alleen-lezen tot je iets bevestigt", GREY), (f"versie {__version__}", GREY)]
        for text, color in items:
            ctk.CTkLabel(bar, text="●  " + text, text_color=color, font=("Segoe UI", 11)).pack(side="left", padx=14, pady=3)

    def _elevate(self):
        if relaunch_as_admin():
            self.destroy()
            sys.exit(0)


def main(start_tab=None):
    SierraApp(start_tab).mainloop()

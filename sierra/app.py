"""Hoofdvenster van Sierra Diagnostics (tabbladen)."""
import sys

import customtkinter as ctk

from . import __version__
from .common import IS_WINDOWS, asset_path, is_admin, relaunch_as_admin
from .widgets import BG, CARD, CYAN, EDGE, GOLD, GREY, RED, button

TABS = ["Diagnose", "Processen", "Netwerk", "Beveiliging", "Restanten", "Onderdelen", "Drivers"]


class SierraApp(ctk.CTk):
    def __init__(self, start_tab=None):
        super().__init__()
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")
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
        self.tabview = ctk.CTkTabview(self, fg_color=BG, segmented_button_selected_color=CYAN,
                                      segmented_button_selected_hover_color="#7dd3fc", segmented_button_unselected_color=CARD,
                                      segmented_button_unselected_hover_color=EDGE, text_color="#e2e8f0",
                                      command=self._on_tab)
        self.tabview.pack(fill="both", expand=True, padx=8, pady=(0, 8))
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
        head = ctk.CTkFrame(self, fg_color="transparent")
        head.pack(fill="x", padx=16, pady=(10, 6))
        if self._wapen:
            ctk.CTkLabel(head, image=self._wapen, text="").pack(side="left", padx=(0, 12))
        box = ctk.CTkFrame(head, fg_color="transparent")
        box.pack(side="left")
        ctk.CTkLabel(box, text="SIERRA DIAGNOSTICS", font=("Orbitron", 18, "bold"), text_color=CYAN, anchor="w").pack(anchor="w")
        ctk.CTkLabel(box, text=f"Windows-diagnose, opschonen, netwerk, beveiliging en drivers  ·  v{__version__}", font=("Segoe UI", 11),
                     text_color=GREY, anchor="w").pack(anchor="w")
        right = ctk.CTkFrame(head, fg_color="transparent")
        right.pack(side="right")
        if not IS_WINDOWS:
            ctk.CTkLabel(right, text="Demo-modus (geen Windows): Windows-functies zijn uitgeschakeld", text_color=GREY,
                         font=("Segoe UI", 11)).pack(side="right")
        elif self.admin:
            ctk.CTkLabel(right, text="● Administrator", text_color="#34d399", font=("Segoe UI", 12, "bold")).pack(side="right")
        else:
            button(right, "Herstart als administrator", self._elevate, "gold").pack(side="right", padx=(8, 0))
            ctk.CTkLabel(right, text="Beperkte rechten: alleen-lezen werkt, wijzigingen vragen admin", text_color=GOLD,
                         font=("Segoe UI", 11)).pack(side="right")

    def _elevate(self):
        if relaunch_as_admin():
            self.destroy()
            sys.exit(0)


def main(start_tab=None):
    SierraApp(start_tab).mainloop()

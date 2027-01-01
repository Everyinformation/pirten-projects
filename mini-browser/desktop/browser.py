"""Minimal Tkinter desktop shell. Importing this module never creates a window."""
from __future__ import annotations
import tkinter as tk
from tkinter import ttk
from minibrowser.tabs import TabManager
from minibrowser.urltools import URLSecurityError, normalize_input

class BrowserWindow:
    def __init__(self, root: tk.Misc | None = None, manager: TabManager | None = None):
        self.root = root or tk.Tk(); self.manager = manager or TabManager(); self.root.title("MiniBrowser"); self.root.geometry("960x640")
        self.address = tk.StringVar(value=self.manager.active.url)
        toolbar = ttk.Frame(self.root); toolbar.pack(fill="x")
        for label, command in (("Back", self.back), ("Forward", self.forward), ("Reload", self.reload), ("New", self.new_tab)):
            ttk.Button(toolbar, text=label, command=command).pack(side="left")
        entry = ttk.Entry(toolbar, textvariable=self.address); entry.pack(side="left", fill="x", expand=True); entry.bind("<Return>", lambda _: self.navigate())
        ttk.Button(toolbar, text="Go", command=self.navigate).pack(side="left")
        self.tabs = ttk.Notebook(self.root); self.tabs.pack(fill="both", expand=True)
        self.content = ttk.Label(self.tabs, text="Ready", anchor="center"); self.tabs.add(self.content, text="New Tab")
        self.tabs.bind("<<NotebookTabChanged>>", lambda _: self._sync_address())
    def _sync_address(self): self.address.set(self.manager.active.url)
    def navigate(self):
        try: result=normalize_input(self.address.get())
        except (ValueError, TypeError) as exc: self.content.configure(text=f"Address rejected: {exc}"); return
        self.manager.active.navigate(result.value); self.address.set(result.value); self.content.configure(text=result.value)
    def back(self):
        if self.manager.active.back(): self._sync_address(); self.content.configure(text=self.manager.active.url)
    def forward(self):
        if self.manager.active.forward(): self._sync_address(); self.content.configure(text=self.manager.active.url)
    def reload(self): self.content.configure(text=f"Reloaded {self.manager.active.url}")
    def new_tab(self):
        self.manager.add(); frame=ttk.Frame(self.tabs); self.tabs.add(frame, text="New Tab"); self.tabs.select(frame); self._sync_address()
    def show_bookmarks(self): return None
    def show_settings(self): return None

def main() -> None:
    app=BrowserWindow(); app.root.mainloop()

if __name__ == "__main__": main()

import tkinter as tk
from tkinter import ttk
from typing import Callable, Optional
import datetime

class ChatPanel(ttk.Frame):
    """Sidebar widget for team chat inside the room."""
    
    def __init__(self, parent: tk.Widget, bg_color: str, fg_color: str, panel_bg: str, *args, **kwargs) -> None:
        super().__init__(parent, style="Panel.TFrame", *args, **kwargs)
        self.panel_bg = panel_bg
        self.on_send_callback: Optional[Callable[[str], None]] = None
        
        # Configure layout
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)
        
        # 1. Header Label
        header_lbl = ttk.Label(
            self,
            text="Team Chat",
            style="Heading.TLabel",
            background=panel_bg
        )
        header_lbl.grid(row=0, column=0, sticky="w", padx=15, pady=(10, 5))
        
        # 2. Messages Display Area
        self.display_frame = ttk.Frame(self, style="Panel.TFrame")
        self.display_frame.grid(row=1, column=0, sticky="nsew", padx=10, pady=5)
        
        self.scrollbar = ttk.Scrollbar(self.display_frame)
        self.scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.display = tk.Text(
            self.display_frame,
            bg="#1a1a1a",
            fg=fg_color,
            font=("Segoe UI", 9),
            relief=tk.FLAT,
            state=tk.DISABLED,
            wrap=tk.WORD,
            yscrollcommand=self.scrollbar.set
        )
        self.display.pack(fill=tk.BOTH, expand=True)
        self.scrollbar.config(command=self.display.yview)
        
        # Configure tags for colorful message formatting
        self.display.tag_config("system", foreground="#858585", font=("Segoe UI", 9, "italic"))
        self.display.tag_config("time", foreground="#555555", font=("Segoe UI", 8))
        
        # 3. Input Controls Subpanel
        self.input_frame = ttk.Frame(self, style="Panel.TFrame")
        self.input_frame.grid(row=2, column=0, sticky="ew", padx=10, pady=(5, 10))
        
        self.entry = tk.Entry(
            self.input_frame,
            bg="#1e2026",
            fg=fg_color,
            insertbackground="#00d2ff",
            relief=tk.FLAT,
            font=("Segoe UI", 10),
            highlightbackground="#2b2d37",
            highlightcolor="#00d2ff",
            highlightthickness=1
        )
        self.entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=3)
        self.entry.bind("<Return>", lambda e: self.on_send_click())
        
        self.send_btn = ttk.Button(
            self.input_frame,
            text="Send",
            width=6,
            command=self.on_send_click
        )
        self.send_btn.pack(side=tk.RIGHT, padx=(5, 0))

    def bind_on_send(self, callback: Callable[[str], None]) -> None:
        """Binds callback for when local user enters a message."""
        self.on_send_callback = callback

    def add_message(self, username: str, msg: str, is_system: bool = False) -> None:
        """Appends a formatted message to the chat display."""
        self.display.config(state=tk.NORMAL)
        
        # Format timestamp
        timestamp = datetime.datetime.now().strftime("%H:%M")
        
        if is_system:
            self.display.insert(tk.END, f"[{timestamp}] {msg}\n", "system")
        else:
            self.display.insert(tk.END, f"[{timestamp}] ", "time")
            # Stable color selection for username (same mapping as user list!)
            from client.user_list import get_user_color
            user_color = get_user_color(username)
            
            tag_name = f"user_{username}"
            self.display.tag_config(tag_name, foreground=user_color, font=("Segoe UI", 9, "bold"))
            
            self.display.insert(tk.END, f"{username}: ", tag_name)
            self.display.insert(tk.END, f"{msg}\n")
            
        self.display.see(tk.END)
        self.display.config(state=tk.DISABLED)

    def on_send_click(self) -> None:
        text = self.entry.get().strip()
        if text and self.on_send_callback:
            self.on_send_callback(text)
            self.entry.delete(0, tk.END)

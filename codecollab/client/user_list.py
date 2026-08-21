import tkinter as tk
from tkinter import ttk
from typing import Dict, List

COLORS = ["#ff5722", "#4caf50", "#e91e63", "#9c27b0", "#00bcd4", "#ffc107", "#03a9f4", "#9e9e9e"]

def get_user_color(username: str) -> str:
    """Returns a stable color based on a hash of the username."""
    h = sum(ord(c) for c in username)
    return COLORS[h % len(COLORS)]

class UserListPanel(ttk.Frame):
    """Sidebar widget showing list of connected users and their cursor locations."""
    
    def __init__(self, parent: tk.Widget, bg_color: str, fg_color: str, panel_bg: str, *args, **kwargs) -> None:
        super().__init__(parent, style="Panel.TFrame", *args, **kwargs)
        self.bg_color = bg_color
        self.fg_color = fg_color
        self.panel_bg = panel_bg
        
        # Configure layout
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)
        
        # Header Label
        header_lbl = ttk.Label(
            self,
            text="Active Collaborators",
            style="Heading.TLabel",
            background=panel_bg
        )
        header_lbl.grid(row=0, column=0, sticky="w", padx=15, pady=(15, 10))
        
        # Scrollable user list container
        self.users_container = ttk.Frame(self, style="Panel.TFrame")
        self.users_container.grid(row=1, column=0, sticky="nsew", padx=10, pady=5)
        
        # Map: username -> (row_frame, status_label)
        self.user_rows: Dict[str, tuple[ttk.Frame, ttk.Label]] = {}

    def update_users(self, users: List[str], local_username: str) -> None:
        """Updates the active user list panel, adding new joiners and purging departures."""
        # 1. Purge disconnected users
        for username in list(self.user_rows.keys()):
            if username not in users:
                row_frame, _ = self.user_rows[username]
                row_frame.destroy()
                del self.user_rows[username]
                
        # 2. Add or update current users
        for username in users:
            if username not in self.user_rows:
                # User row container frame
                row = ttk.Frame(self.users_container, style="Panel.TFrame")
                row.pack(fill=tk.X, pady=4, padx=5)
                
                # Header subframe
                header = ttk.Frame(row, style="Panel.TFrame")
                header.pack(fill=tk.X)
                
                # Dot Canvas
                dot_color = get_user_color(username)
                canvas = tk.Canvas(
                    header,
                    width=12,
                    height=12,
                    bg=self.panel_bg,
                    highlightthickness=0
                )
                canvas.pack(side=tk.LEFT, padx=(5, 5))
                canvas.create_oval(2, 2, 10, 10, fill=dot_color, outline="")
                
                # Display Name
                display_name = f"{username} (You)" if username == local_username else username
                font_weight = "bold" if username == local_username else "normal"
                
                name_lbl = ttk.Label(
                    header,
                    text=display_name,
                    font=("Segoe UI", 10, font_weight),
                    background=self.panel_bg
                )
                name_lbl.pack(side=tk.LEFT)
                
                # Cursor Status Label
                status_lbl = ttk.Label(
                    row,
                    text="Viewing",
                    font=("Segoe UI", 8, "italic"),
                    foreground="#858585",
                    background=self.panel_bg
                )
                status_lbl.pack(fill=tk.X, padx=(22, 5))
                
                self.user_rows[username] = (row, status_lbl)

    def update_user_cursor(self, username: str, index: str) -> None:
        """Updates the line/col label of a user based on their editor cursor location."""
        if username in self.user_rows:
            _, status_lbl = self.user_rows[username]
            try:
                line, col = index.split(".")
                status_lbl.config(text=f"Line {line}, Column {col}")
            except ValueError:
                status_lbl.config(text=f"Editing ({index})")

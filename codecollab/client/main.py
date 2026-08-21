import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import sys
import os
import uuid
from typing import Optional, Dict, List

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from client.config import SERVER_URL, DEFAULT_ROOM, DEFAULT_USERNAME
from client.ws_client import WebSocketClient
from client.editor import CollaborativeEditor
from client.user_list import UserListPanel, get_user_color
from client.chat_panel import ChatPanel


class ShareInviteModal(tk.Toplevel):
    
    
    def __init__(self, parent: tk.Widget, controller: tk.Tk, room_id: str) -> None:
        super().__init__(parent)
        self.controller = controller
        self.room_id = room_id
        
        self.title("Share code session")
        self.geometry("460x250")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()
        
        # Center the window on parent
        self.update_idletasks()
        px = parent.winfo_rootx() + (parent.winfo_width() - 460) // 2
        py = parent.winfo_rooty() + (parent.winfo_height() - 250) // 2
        self.geometry(f"+{px}+{py}")
        
        # Applying theme background
        self.configure(bg=controller.bg_panel)
        
        # Styles
        style = ttk.Style(self)
        style.configure("Modal.TFrame", background=controller.bg_panel)
        style.configure("Modal.TLabel", background=controller.bg_panel, foreground=controller.fg_white)
        
        container = ttk.Frame(self, style="Modal.TFrame", padding=20)
        container.pack(fill=tk.BOTH, expand=True)
        
        # Title Header
        title_lbl = ttk.Label(
            container,
            text="Share with collaborators",
            font=("Segoe UI", 14, "bold"),
            style="Modal.TLabel"
        )
        title_lbl.pack(anchor=tk.W, pady=(0, 10))
        
        # General Access Description
        access_frame = ttk.Frame(container, style="Modal.TFrame")
        access_frame.pack(fill=tk.X, pady=5)
        
        access_lbl = ttk.Label(
            access_frame,
            text="General Access",
            font=("Segoe UI", 10, "bold"),
            style="Modal.TLabel"
        )
        access_lbl.pack(anchor=tk.W)
        
        desc_lbl = ttk.Label(
            access_frame,
            text="Anyone with this invite code can edit this document in real time.",
            font=("Segoe UI", 9),
            foreground="#858585",
            style="Modal.TLabel"
        )
        desc_lbl.pack(anchor=tk.W, pady=(2, 8))
        
        # Link Input Row
        code_frame = ttk.Frame(container, style="Modal.TFrame")
        code_frame.pack(fill=tk.X, pady=5)
        
        self.code_entry = tk.Entry(
            code_frame,
            bg=controller.bg_input,
            fg=controller.fg_white,
            insertbackground=controller.accent,
            relief=tk.FLAT,
            font=("Consolas", 10),
            highlightbackground="#2b2d37",
            highlightcolor=controller.accent,
            highlightthickness=1
        )
        self.code_entry.insert(0, room_id)
        self.code_entry.config(state="readonly")
        self.code_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=4, padx=(0, 8))
        
        self.copy_btn = ttk.Button(
            code_frame,
            text="Copy Code",
            command=self.on_copy_click,
            width=12
        )
        self.copy_btn.pack(side=tk.RIGHT)
        
        sep = ttk.Separator(container, orient=tk.HORIZONTAL)
        sep.pack(fill=tk.X, pady=15)
        
        done_btn = ttk.Button(
            container,
            text="Done",
            command=self.destroy,
            width=10
        )
        done_btn.pack(side=tk.RIGHT)
        
    def on_copy_click(self) -> None:
        self.clipboard_clear()
        self.clipboard_append(self.room_id)
        self.copy_btn.config(text="Copied!")
        self.after(1500, lambda: self.copy_btn.config(text="Copy Code"))


class ExplorerPanel(ttk.Frame):
    """File explorer sidebar representing the project workspace structure."""
    
    def __init__(self, parent: tk.Widget, controller: tk.Tk, on_file_selected, *args, **kwargs) -> None:
        super().__init__(parent, style="Panel.TFrame", *args, **kwargs)
        self.controller = controller
        self.on_file_selected = on_file_selected
        self.panel_bg = controller.bg_panel
        
        # Configure layout
        self.grid_rowconfigure(2, weight=1)
        self.grid_columnconfigure(0, weight=1)
        
        # Header Label
        header_lbl = ttk.Label(
            self,
            text="Explorer",
            style="Heading.TLabel",
            background=self.panel_bg
        )
        header_lbl.grid(row=0, column=0, sticky="w", padx=15, pady=(15, 5))
        
        # Workspace title
        self.workspace_lbl = ttk.Label(
            self,
            text="WORKSPACE: CODECOLLAB",
            font=("Segoe UI", 8, "bold"),
            foreground="#858585",
            background=self.panel_bg
        )
        self.workspace_lbl.grid(row=1, column=0, sticky="w", padx=15, pady=(0, 10))
        
        # Tree container
        tree_frame = ttk.Frame(self, style="Panel.TFrame")
        tree_frame.grid(row=2, column=0, sticky="nsew", padx=5, pady=5)
        
        tree_frame.grid_rowconfigure(0, weight=1)
        tree_frame.grid_columnconfigure(0, weight=1)
        
        # Scrollbar
        self.scrollbar = ttk.Scrollbar(tree_frame)
        self.scrollbar.grid(row=0, column=1, sticky="ns")
        
        # Custom Treeview styles
        style = ttk.Style()
        style.configure(
            "Custom.Treeview",
            background=self.panel_bg,
            foreground=controller.fg_white,
            fieldbackground=self.panel_bg,
            borderwidth=0,
            highlightthickness=0,
            font=("Segoe UI", 10)
        )
        style.map("Custom.Treeview",
            background=[("selected", "#264f78")],
            foreground=[("selected", controller.fg_white)]
        )
        
        self.tree = ttk.Treeview(
            tree_frame,
            show="tree",
            selectmode="browse",
            style="Custom.Treeview",
            yscrollcommand=self.scrollbar.set
        )
        self.tree.grid(row=0, column=0, sticky="nsew")
        self.scrollbar.config(command=self.tree.yview)
        
        # Bind double-click selection changes
        self.tree.bind("<Double-1>", self.on_double_click)
        
        # Map: relative_filepath -> node_id
        self.nodes: Dict[str, str] = {}

    def populate(self, files: Dict[str, str]) -> None:
        """Populates the Treeview structure with cached workspace files."""
        # 1. Clear existing items
        for item in self.tree.get_children():
            self.tree.delete(item)
        self.nodes.clear()
        
        # 2. Sort and walk file paths
        sorted_filepaths = sorted(files.keys())
        
        for fp in sorted_filepaths:
            parts = fp.split("/")
            # Walk parts to create folders
            for i in range(len(parts)):
                current_path = "/".join(parts[:i+1])
                is_file = (i == len(parts) - 1)
                
                if current_path not in self.nodes:
                    parent_node = self.nodes.get("/".join(parts[:i])) if i > 0 else ""
                    text_label = f"📄 {parts[i]}" if is_file else f"📁 {parts[i]}"
                    
                    node_id = self.tree.insert(
                        parent_node,
                        "end",
                        text=text_label,
                        open=True
                    )
                    self.nodes[current_path] = node_id
                    
                    if is_file:
                        self.tree.item(node_id, values=(current_path,))

    def on_double_click(self, event: tk.Event) -> None:
        selected_item = self.tree.selection()
        if selected_item:
            node_id = selected_item[0]
            values = self.tree.item(node_id, "values")
            if values:
                filepath = values[0]
                self.on_file_selected(filepath)


class CodeCollabClient(tk.Tk):
    """Main tkinter application controller for CodeCollab client."""
    
    def __init__(self) -> None:
        super().__init__()
        self.title("CodeCollab - Collaborative Editor")
        self.geometry("1100x700")
        self.minsize(800, 500)
        
        # Configure theme styling
        self.configure_styles()
        
        # Client states
        self.client: Optional[WebSocketClient] = None
        self.username: str = ""
        self.room_id: str = ""
        
        # Container frame
        self.container = ttk.Frame(self)
        self.container.pack(fill=tk.BOTH, expand=True)
        
        # Create subframes
        self.join_frame = JoinFrame(self.container, self)
        self.workspace_frame = WorkspaceFrame(self.container, self)
        
        # Start at Join screen
        self.show_join_frame()
        
        # Clean shutdown on window close
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        
    def configure_styles(self) -> None:
        style = ttk.Style(self)
        style.theme_use("clam")
        
        # Palette (Antigravity Space Dark theme)
        self.bg_dark = "#0b0c0e"
        self.bg_panel = "#121318"
        self.bg_input = "#1e2026"
        self.fg_white = "#d8d9de"
        self.accent = "#00d2ff"
        self.accent_hover = "#33dbff"
        self.danger = "#ff4757"
        
        self.configure(bg=self.bg_dark)
        
        # Configure basic Ttk elements
        style.configure("TFrame", background=self.bg_dark)
        style.configure("TLabel", background=self.bg_dark, foreground=self.fg_white, font=("Segoe UI", 10))
        
        style.configure("TButton", background=self.accent, foreground=self.bg_dark, borderwidth=0, font=("Segoe UI", 10, "bold"))
        style.map("TButton",
            background=[("active", self.accent_hover), ("pressed", self.accent)],
            foreground=[("active", self.bg_dark)]
        )
        
        style.configure("Status.TLabel", background=self.bg_panel, font=("Segoe UI", 9, "italic"))
        style.configure("Title.TLabel", font=("Segoe UI", 20, "bold"), foreground=self.accent)
        style.configure("Heading.TLabel", font=("Segoe UI", 12, "bold"))
        style.configure("Panel.TFrame", background=self.bg_panel)

    def show_join_frame(self) -> None:
        self.workspace_frame.pack_forget()
        self.join_frame.pack(fill=tk.BOTH, expand=True)

    def show_workspace_frame(self) -> None:
        self.join_frame.pack_forget()
        self.workspace_frame.pack(fill=tk.BOTH, expand=True)

    def safe_gui_update(self, func, *args) -> None:
        """Schedules a function call on the Tkinter main thread."""
        self.after(0, func, *args)

    def on_status_update(self, status: str) -> None:
        """Receives status updates from WebSocket background thread."""
        self.safe_gui_update(self._apply_status_update, status)

    def _apply_status_update(self, status: str) -> None:
        self.join_frame.update_status(status)
        self.workspace_frame.update_status(status)
        
        if status.startswith("Disconnected") or status.startswith("Connection failed") or status.startswith("Error"):
            if self.workspace_frame.winfo_viewable():
                messagebox.showerror("Connection Alert", f"Disconnected from server:\n{status}")
                self.show_join_frame()

    def on_message_received(self, data: dict) -> None:
        """Receives incoming messages from WebSocket background thread."""
        self.safe_gui_update(self._apply_message_received, data)

    def _apply_message_received(self, data: dict) -> None:
        msg_type = data.get("type")
        if msg_type == "join-success":
            self.show_workspace_frame()
            self.workspace_frame.on_joined(data)
        else:
            self.workspace_frame.handle_message(data)

    def connect_to_server(self, username: str, room_id: str) -> None:
        self.username = username
        self.room_id = room_id
        
        self.client = WebSocketClient(
            url=SERVER_URL,
            on_message=self.on_message_received,
            on_status=self.on_status_update
        )
        self.client.connect(username, room_id)

    def disconnect_from_server(self) -> None:
        if self.client:
            self.client.disconnect()
            self.client = None
        self.show_join_frame()

    def on_close(self) -> None:
        if self.client:
            self.client.disconnect()
        self.destroy()


class JoinFrame(ttk.Frame):
    """View representation for joining/registering room."""
    
    def __init__(self, parent: ttk.Frame, controller: CodeCollabClient) -> None:
        super().__init__(parent)
        self.controller = controller
        
        self.form_frame = ttk.Frame(self)
        self.form_frame.place(relx=0.5, rely=0.5, anchor=tk.CENTER)
        
        title_label = ttk.Label(self.form_frame, text="CodeCollab Desktop", style="Title.TLabel")
        title_label.pack(pady=(0, 20))
        
        ttk.Label(self.form_frame, text="Username:").pack(anchor=tk.W, pady=(5, 2))
        self.username_entry = tk.Entry(
            self.form_frame,
            bg=self.controller.bg_input,
            fg=self.controller.fg_white,
            insertbackground=self.controller.accent,
            relief=tk.FLAT,
            font=("Segoe UI", 11),
            highlightbackground="#2b2d37",
            highlightcolor=self.controller.accent,
            highlightthickness=1
        )
        self.username_entry.insert(0, DEFAULT_USERNAME)
        self.username_entry.pack(fill=tk.X, pady=(0, 10), ipady=4)
        
        ttk.Label(self.form_frame, text="Invite Code / Room ID:").pack(anchor=tk.W, pady=(5, 2))
        room_subframe = ttk.Frame(self.form_frame)
        room_subframe.pack(fill=tk.X, pady=(0, 15))
        
        self.room_entry = tk.Entry(
            room_subframe,
            bg=self.controller.bg_input,
            fg=self.controller.fg_white,
            insertbackground=self.controller.accent,
            relief=tk.FLAT,
            font=("Segoe UI", 11),
            highlightbackground="#2b2d37",
            highlightcolor=self.controller.accent,
            highlightthickness=1
        )
        self.room_entry.insert(0, DEFAULT_ROOM)
        self.room_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=4)
        
        self.gen_btn = ttk.Button(
            room_subframe,
            text="Generate",
            width=10,
            command=self.generate_invite_code
        )
        self.gen_btn.pack(side=tk.RIGHT, padx=(5, 0))
        
        self.connect_btn = ttk.Button(self.form_frame, text="Connect", command=self.on_connect_click)
        self.connect_btn.pack(fill=tk.X, pady=(5, 10), ipady=4)
        
        self.status_label = ttk.Label(self.form_frame, text="Status: Ready", style="Status.TLabel")
        self.status_label.pack(fill=tk.X, pady=(5, 0))

    def on_connect_click(self) -> None:
        username = self.username_entry.get().strip()
        room_id = self.room_entry.get().strip()
        
        if not username or not room_id:
            messagebox.showwarning("Input Missing", "Please fill in Username and Room ID.")
            return
            
        self.connect_btn.state(["disabled"])
        self.controller.connect_to_server(username, room_id)

    def update_status(self, status: str) -> None:
        self.status_label.config(text=f"Status: {status}")
        if status.startswith("Disconnected") or status.startswith("Connection failed") or status.startswith("Error"):
            self.connect_btn.state(["!disabled"])

    def generate_invite_code(self) -> None:
        """Generates a secure, readable invite room key."""
        code = f"collab-{uuid.uuid4().hex[:8]}"
        self.room_entry.delete(0, tk.END)
        self.room_entry.insert(0, code)


class WorkspaceFrame(ttk.Frame):
    """View representation of the main code editor workspace once joined."""
    
    def __init__(self, parent: ttk.Frame, controller: CodeCollabClient) -> None:
        super().__init__(parent)
        self.controller = controller
        
        # Local workspace data structures
        self.files: Dict[str, str] = {}
        self.current_filepath: str = ""
        
        # 1. Workspace Header Info Bar
        self.header = ttk.Frame(self, style="Panel.TFrame")
        self.header.pack(fill=tk.X, ipady=5)
        
        self.room_info_label = ttk.Label(
            self.header,
            text="Room: -",
            font=("Segoe UI", 11, "bold"),
            background=self.controller.bg_panel
        )
        self.room_info_label.pack(side=tk.LEFT, padx=(15, 2), pady=5)

        self.share_btn = ttk.Button(
            self.header,
            text="Share",
            command=self.on_share_click,
            width=8
        )
        self.share_btn.pack(side=tk.LEFT, padx=(0, 15), pady=5)
        
        self.user_info_label = ttk.Label(
            self.header,
            text="Connected as: -",
            background=self.controller.bg_panel
        )
        self.user_info_label.pack(side=tk.LEFT, padx=15, pady=5)
        
        self.status_label = ttk.Label(
            self.header,
            text="Status: Connected",
            style="Status.TLabel"
        )
        self.status_label.pack(side=tk.RIGHT, padx=15, pady=5)
        
        self.disconnect_btn = ttk.Button(
            self.header,
            text="Leave Room",
            command=self.on_leave_click
        )
        self.disconnect_btn.pack(side=tk.RIGHT, padx=10, pady=5)

        self.run_btn = ttk.Button(
            self.header,
            text="Run Code",
            command=self.on_run_click
        )
        self.run_btn.pack(side=tk.RIGHT, padx=5, pady=5)

        self.save_btn = ttk.Button(
            self.header,
            text="Save Code",
            command=self.on_save_click
        )
        self.save_btn.pack(side=tk.RIGHT, padx=5, pady=5)

        self.load_btn = ttk.Button(
            self.header,
            text="Load Code",
            command=self.on_load_click
        )
        self.load_btn.pack(side=tk.RIGHT, padx=5, pady=5)
        
        # 2. Main content container split vertically
        self.workspace_body = ttk.Frame(self)
        self.workspace_body.pack(fill=tk.BOTH, expand=True)
        
        # Far Left - VS Code style Activity Bar
        self.activity_bar = ttk.Frame(self.workspace_body, style="Panel.TFrame")
        self.activity_bar.pack(side=tk.LEFT, fill=tk.Y)
        
        self.explorer_toggle = tk.Button(
            self.activity_bar,
            text="📁",
            font=("Segoe UI", 14),
            bg="#07080a",
            fg=self.controller.accent,
            activebackground=self.controller.bg_panel,
            activeforeground=self.controller.accent,
            relief=tk.FLAT,
            bd=0,
            command=self.toggle_explorer_panel
        )
        self.explorer_toggle.pack(fill=tk.X, ipady=10, ipadx=10)
        
        # Left Sidebar Panel (ExplorerTree)
        self.left_sidebar = ttk.Frame(self.workspace_body, style="Panel.TFrame", width=220)
        self.left_sidebar.pack(side=tk.LEFT, fill=tk.Y)
        self.left_sidebar.pack_propagate(False)
        
        self.explorer = ExplorerPanel(
            self.left_sidebar,
            controller=self.controller,
            on_file_selected=self.on_file_selected
        )
        self.explorer.pack(fill=tk.BOTH, expand=True)

        # Right Sidebar Panel (Chat + Active Users)
        self.right_sidebar = ttk.Frame(self.workspace_body, style="Panel.TFrame")
        self.right_sidebar.pack(side=tk.RIGHT, fill=tk.Y, padx=(10, 0))

        # User List
        self.user_list = UserListPanel(
            self.right_sidebar,
            bg_color=self.controller.bg_dark,
            fg_color=self.controller.fg_white,
            panel_bg=self.controller.bg_panel
        )
        self.user_list.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        # Chat Panel
        self.chat_panel = ChatPanel(
            self.right_sidebar,
            bg_color=self.controller.bg_dark,
            fg_color=self.controller.fg_white,
            panel_bg=self.controller.bg_panel
        )
        self.chat_panel.pack(side=tk.BOTTOM, fill=tk.BOTH, expand=True, pady=(10, 0))
        self.chat_panel.bind_on_send(self.on_chat_send)
        
        # Center Pane - Text Editor and Console
        self.center_pane = ttk.Frame(self.workspace_body)
        self.center_pane.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=10)
        
        # Active file tab indicators
        self.tab_header = ttk.Frame(self.center_pane, style="Panel.TFrame")
        self.tab_header.pack(fill=tk.X)
        
        self.active_file_label = ttk.Label(
            self.tab_header,
            text="No file open",
            font=("Consolas", 10, "bold"),
            background=self.controller.bg_panel
        )
        self.active_file_label.pack(side=tk.LEFT, padx=10, pady=5)
        
        # Code Editor
        self.editor = CollaborativeEditor(
            self.center_pane,
            bg_color=self.controller.bg_dark,
            fg_color=self.controller.fg_white,
            accent_color="#264f78"
        )
        self.editor.pack(fill=tk.BOTH, expand=True)
        self.editor.bind_on_change(self.on_code_change)
        self.editor.bind_on_cursor_change(self.on_cursor_change)
        
        # Console output
        self.console_frame = ttk.Frame(self.center_pane, style="Panel.TFrame")
        self.console_frame.pack(side=tk.BOTTOM, fill=tk.X, pady=(10, 0))

        self.console_header = ttk.Frame(self.console_frame, style="Panel.TFrame")
        self.console_header.pack(fill=tk.X)

        self.console_title = ttk.Label(
            self.console_header,
            text="Execution Console",
            font=("Segoe UI", 9, "bold"),
            background=self.controller.bg_panel
        )
        self.console_title.pack(side=tk.LEFT, padx=10, pady=4)

        self.clear_btn = ttk.Button(
            self.console_header,
            text="Clear",
            command=self.clear_console
        )
        self.clear_btn.pack(side=tk.RIGHT, padx=10, pady=2)

        self.console_scrollbar = ttk.Scrollbar(self.console_frame)
        self.console_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.console_output = tk.Text(
            self.console_frame,
            height=6,
            bg="#0d0e11",
            fg="#d8d9de",
            insertbackground="#00d2ff",
            font=("Consolas", 9),
            relief=tk.FLAT,
            state=tk.DISABLED,
            yscrollcommand=self.console_scrollbar.set
        )
        self.console_output.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        self.console_scrollbar.config(command=self.console_output.yview)

    def toggle_explorer_panel(self) -> None:
        """Toggles the visibility of the Explorer tree view sidebar."""
        if self.left_sidebar.winfo_viewable():
            self.left_sidebar.pack_forget()
        else:
            self.left_sidebar.pack(side=tk.LEFT, fill=tk.Y, after=self.activity_bar)

    def scan_local_workspace(self) -> Dict[str, str]:
        """Walks the local folder structure and loads readable files into a cache."""
        local_files = {}
        workspace_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        for root, dirs, files in os.walk(workspace_root):
            # Exclude virtual environments, caches, git configuration files
            if any(part.startswith(".") or part in ("__pycache__", ".venv") for part in root.split(os.sep)):
                continue
            for file in files:
                full_path = os.path.join(root, file)
                rel_path = os.path.relpath(full_path, workspace_root).replace("\\", "/")
                
                # Exclude non-project configuration binary logs and test harness files
                if (rel_path.startswith("verify_") or rel_path.endswith(".log") or 
                    rel_path.endswith(".pyc") or rel_path.endswith(".png") or 
                    rel_path.endswith(".jpg")):
                    continue
                    
                try:
                    with open(full_path, "r", encoding="utf-8") as f:
                        local_files[rel_path] = f.read()
                except Exception:
                    pass
        return local_files

    def on_joined(self, data: dict) -> None:
        self.room_info_label.config(text=f"Room: {self.controller.room_id}")
        self.user_info_label.config(text=f"Connected as: {self.controller.username}")
        self.disconnect_btn.state(["!disabled"])
        
        # Load files cache from server
        self.files = data.get("files", {})
        
        # If server files is empty, local client uploads local folder structure
        if not self.files:
            self.files = self.scan_local_workspace()
            if self.controller.client:
                self.controller.client.send({
                    "type": "initialize-room",
                    "files": self.files
                })
        
        # Populate Explorer panel
        self.explorer.populate(self.files)
        
        # Open first file in list automatically
        if self.files:
            first_file = sorted(self.files.keys())[0]
            self.on_file_selected(first_file)
            
        # Load active users list
        users = data.get("users", [])
        self.user_list.update_users(users, self.controller.username)
        self.run_btn.state(["!disabled"])

    def on_file_selected(self, filepath: str) -> None:
        """Loads selected file from cache into the text workspace editor."""
        self.current_filepath = filepath
        self.active_file_label.config(text=f"📄 {filepath}")
        content = self.files.get(filepath, "")
        self.editor.set_file(filepath, content)

    def update_status(self, status: str) -> None:
        self.status_label.config(text=f"Status: {status}")

    def on_leave_click(self) -> None:
        self.controller.disconnect_from_server()

    def on_share_click(self) -> None:
        """Opens the Google Docs-style sharing and invite code modal."""
        ShareInviteModal(self, self.controller, self.controller.room_id)

    def on_save_click(self) -> None:
        """Saves current code block to a local file."""
        filename = filedialog.asksaveasfilename(
            defaultextension=".py",
            filetypes=[("Python Files", "*.py"), ("Text Files", "*.txt"), ("All Files", "*.*")]
        )
        if filename:
            try:
                code = self.editor.get_text()
                with open(filename, "w", encoding="utf-8") as f:
                    f.write(code)
            except Exception as e:
                messagebox.showerror("Save Error", f"Failed to save file:\n{e}")

    def on_load_click(self) -> None:
        """Loads a file from disc and pushes it to remote clients."""
        filename = filedialog.askopenfilename(
            filetypes=[("Python Files", "*.py"), ("Text Files", "*.txt"), ("All Files", "*.*")]
        )
        if filename:
            try:
                with open(filename, "r", encoding="utf-8") as f:
                    code = f.read()
                
                # Check if we should save it under a new filename in cache
                basename = os.path.basename(filename)
                self.files[basename] = code
                self.explorer.populate(self.files)
                self.on_file_selected(basename)
                
                # Propagate local load change to room members
                self.on_code_change(basename, code)
            except Exception as e:
                messagebox.showerror("Load Error", f"Failed to load file:\n{e}")

    def on_run_click(self) -> None:
        """Sends run request to the server."""
        if self.controller.client and self.current_filepath:
            self.controller.client.send({
                "type": "run-code",
                "filepath": self.current_filepath
            })

    def on_chat_send(self, message: str) -> None:
        """Sends a team chat message to the server."""
        if self.controller.client:
            self.controller.client.send({
                "type": "chat-message",
                "message": message
            })

    def clear_console(self) -> None:
        """Clears the console output area."""
        self.console_output.config(state=tk.NORMAL)
        self.console_output.delete("1.0", tk.END)
        self.console_output.config(state=tk.DISABLED)

    def write_console(self, text: str) -> None:
        """Appends text to the console output."""
        self.console_output.config(state=tk.NORMAL)
        self.console_output.insert(tk.END, text + "\n")
        self.console_output.see(tk.END)
        self.console_output.config(state=tk.DISABLED)

    def on_code_change(self, filepath: str, code: str) -> None:
        """Called when local editor text changes. Sends updates to server."""
        self.files[filepath] = code
        if self.controller.client:
            self.controller.client.send({
                "type": "code-change",
                "filepath": filepath,
                "code": code
            })

    def on_cursor_change(self, filepath: str, index: str) -> None:
        """Called when local editor cursor moves. Sends position update to server."""
        if self.controller.client:
            self.controller.client.send({
                "type": "cursor-change",
                "filepath": filepath,
                "index": index
            })

    def handle_message(self, data: dict) -> None:
        msg_type = data.get("type")
        if msg_type == "workspace-initialized":
            files = data.get("files", {})
            self.files.update(files)
            self.explorer.populate(self.files)
            if self.files and not self.current_filepath:
                first_file = sorted(self.files.keys())[0]
                self.on_file_selected(first_file)
                
        elif msg_type == "code-broadcast":
            filepath = data.get("filepath")
            code = data.get("code", "")
            self.files[filepath] = code
            if filepath == self.current_filepath:
                self.editor.set_text(code)
                
        elif msg_type == "run-status":
            status = data.get("status")
            username = data.get("username")
            filepath = data.get("filepath")
            if status == "running":
                self.run_btn.state(["disabled"])
                self.clear_console()
                self.write_console(f"[System: {username} initiated code execution on {filepath}...]")
            else:
                self.run_btn.state(["!disabled"])
                self.write_console(f"[System: Execution complete ({status})]")
                self.write_console(data.get("output", ""))
                
        elif msg_type == "chat-broadcast":
            username = data.get("username")
            msg = data.get("message")
            self.chat_panel.add_message(username, msg)
            
        elif msg_type == "cursor-broadcast":
            username = data.get("username")
            filepath = data.get("filepath")
            index = data.get("index", "1.0")
            
            # Draw cursor in editor if viewing the same file
            if filepath == self.current_filepath:
                color = get_user_color(username)
                self.editor.update_remote_cursor(username, index, color)
            else:
                # Remove remote cursor if user moved to another file
                self.editor.remove_remote_cursor(username)
            # Update position in user list
            self.user_list.update_user_cursor(username, f"{filepath}:{index}")
            
        elif msg_type == "user-joined":
            users = data.get("users", [])
            username = data.get("username")
            self.user_list.update_users(users, self.controller.username)
            self.chat_panel.add_message(None, f"{username} joined the room.", is_system=True)
            
        elif msg_type == "user-left":
            username = data.get("username")
            users = data.get("users", [])
            self.user_list.update_users(users, self.controller.username)
            self.editor.remove_remote_cursor(username)
            self.chat_panel.add_message(None, f"{username} left the room.", is_system=True)


if __name__ == "__main__":
    app = CodeCollabClient()
    app.mainloop()

import tkinter as tk
from tkinter import ttk
from typing import Callable, Optional

class CustomText(tk.Text):
    """A tk.Text widget that generates events on scrolling and content modification."""
    
    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        
        # Redirect Tcl/Tk commands to intercept scroll/edit operations
        self._orig = self._w + "_orig"
        self.tk.call("rename", self._w, self._orig)
        self.tk.createcommand(self._w, self._proxy)

    def _proxy(self, *args) -> any:
        # Call the original tk widget command
        cmd = (self._orig,) + args
        try:
            result = self.tk.call(*cmd)
        except Exception:
            result = ""
        
        # Generate virtual events for modification/view changes
        if (args[0] in ("insert", "delete", "replace") or 
            args[0] in ("yview", "xview", "mark", "scan")):
            self.event_generate("<<TextModified>>", when="tail")
            
        return result


class LineNumbers(tk.Canvas):
    """Canvas that renders line numbers aligned with the CustomText widget."""
    
    def __init__(self, parent: tk.Widget, text_widget: CustomText, bg_color: str, fg_color: str, *args, **kwargs) -> None:
        super().__init__(parent, bg=bg_color, highlightthickness=0, width=40, *args, **kwargs)
        self.text_widget = text_widget
        self.fg_color = fg_color
        
    def redraw(self) -> None:
        """Redraws the line numbers based on the text widget's viewport."""
        self.delete("all")
        
        # Query first visible line index
        i = self.text_widget.index("@0,0")
        while True:
            dline = self.text_widget.dlineinfo(i)
            if dline is None:
                # No more visible lines
                break
            y = dline[1]
            line_num = i.split(".")[0]
            
            # Render line number aligned with Consolas text
            self.create_text(
                35, y + 2,
                anchor=tk.NE,
                text=line_num,
                fill=self.fg_color,
                font=("Consolas", 10)
            )
            i = self.text_widget.index(f"{i}+1line")


class CollaborativeEditor(ttk.Frame):
    """Composite editor widget containing line numbers, custom text box, and scrollbar."""
    
    def __init__(self, parent: tk.Widget, bg_color: str, fg_color: str, accent_color: str, *args, **kwargs) -> None:
        super().__init__(parent, *args, **kwargs)
        self.bg_color = bg_color
        self.fg_color = fg_color
        
        self.filepath: str = ""
        self.is_syncing: bool = False
        self.on_change_callback: Optional[Callable[[str, str], None]] = None
        self.on_cursor_callback: Optional[Callable[[str, str], None]] = None
        
        # Layout structure
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)
        
        # 1. Custom Text Widget
        self.text = CustomText(
            self,
            bg=bg_color,
            fg=fg_color,
            insertbackground=fg_color,  # caret color
            selectbackground=accent_color,
            selectforeground=fg_color,
            undo=True,
            maxundo=100,
            relief=tk.FLAT,
            font=("Consolas", 10),
            wrap=tk.NONE
        )
        
        # 2. Line Numbers Canvas
        self.line_numbers = LineNumbers(
            self,
            text_widget=self.text,
            bg_color="#2d2d2d",
            fg_color="#858585"
        )
        self.line_numbers.grid(row=0, column=0, sticky="ns")
        self.text.grid(row=0, column=1, sticky="nsew")
        
        # 3. Scrollbars
        self.v_scrollbar = ttk.Scrollbar(self, orient=tk.VERTICAL, command=self.text.yview)
        self.v_scrollbar.grid(row=0, column=2, sticky="ns")
        self.text.configure(yscrollcommand=self.v_scrollbar.set)
        
        self.h_scrollbar = ttk.Scrollbar(self, orient=tk.HORIZONTAL, command=self.text.xview)
        self.h_scrollbar.grid(row=1, column=1, sticky="ew")
        self.text.configure(xscrollcommand=self.h_scrollbar.set)
        
        # Event bindings
        self.text.bind("<<TextModified>>", self.on_text_modified)
        self.text.bind("<KeyRelease>", self.on_cursor_interaction)
        self.text.bind("<ButtonRelease-1>", self.on_cursor_interaction)
        
        # Highlight tags config
        self.highlight_tags = {
            "Token.Keyword": "#569cd6",
            "Token.Name.Function": "#dcdcaa",
            "Token.Name.Class": "#4ec9b0",
            "Token.String": "#ce9178",
            "Token.Comment": "#6a9955",
            "Token.Number": "#b5cea8",
            "Token.Name.Builtin": "#4fc1ff",
        }
        for tag_name, color in self.highlight_tags.items():
            self.text.tag_config(tag_name, foreground=color)
        
    def on_text_modified(self, event: tk.Event) -> None:
        """Invoked when the text editor view or content is updated."""
        # 1. Redraw line numbers
        self.line_numbers.redraw()
        
        # 2. Update syntax highlighting
        self.highlight_syntax()
        
        # 3. Fire change callback if not in syncing state
        if not self.is_syncing and self.on_change_callback:
            content = self.get_text()
            self.on_change_callback(self.filepath, content)

    def bind_on_change(self, callback: Callable[[str, str], None]) -> None:
        """Binds a callback that fires whenever user modifies the text."""
        self.on_change_callback = callback

    def get_text(self) -> str:
        """Returns the full text from the editor (ignoring tkinter's trailing newline)."""
        return self.text.get("1.0", "end-1c")

    def set_text(self, new_text: str) -> None:
        """Safely updates the text content, bypassing recursive edit callbacks."""
        current_text = self.get_text()
        if current_text == new_text:
            return
            
        # Prevent recursive broadcast loops
        self.is_syncing = True
        
        # Save cursor position & scroll state
        cursor_pos = self.text.index(tk.INSERT)
        scroll_y = self.text.yview()
        scroll_x = self.text.xview()
        
        # Update text
        self.text.delete("1.0", tk.END)
        self.text.insert("1.0", new_text)
        
        # Restore state
        try:
            self.text.mark_set(tk.INSERT, cursor_pos)
            self.text.yview_moveto(scroll_y[0])
            self.text.xview_moveto(scroll_x[0])
        except Exception:
            pass
            
        self.is_syncing = False
        self.line_numbers.redraw()

    def set_file(self, filepath: str, text: str) -> None:
        """Updates both the active file path and text content."""
        self.filepath = filepath
        self.set_text(text)

    def on_cursor_interaction(self, event: Optional[tk.Event] = None) -> None:
        """Called when local cursor is moved via keyboard or mouse clicks."""
        if self.on_cursor_callback:
            index = self.text.index(tk.INSERT)
            self.on_cursor_callback(self.filepath, index)

    def bind_on_cursor_change(self, callback: Callable[[str, str], None]) -> None:
        """Binds callback for local cursor changes."""
        self.on_cursor_callback = callback

    def update_remote_cursor(self, username: str, index: str, color: str) -> None:
        """Draws a colored cursor highlight for a remote collaborator."""
        tag_name = f"cursor_{username}"
        
        # Clear previous tag
        self.text.tag_remove(tag_name, "1.0", tk.END)
        
        # Apply tag to character at index (1 char wide)
        self.text.tag_add(tag_name, index, f"{index}+1c")
        self.text.tag_config(tag_name, background=color, foreground="#000000")

    def remove_remote_cursor(self, username: str) -> None:
        """Clears a remote collaborator's cursor tag."""
        tag_name = f"cursor_{username}"
        self.text.tag_remove(tag_name, "1.0", tk.END)

    def highlight_syntax(self) -> None:
        """Applies real-time Python syntax highlighting using Pygments."""
        code = self.get_text()
        
        # Clear existing highlighting tags
        for tag in self.text.tag_names():
            if tag.startswith("Token."):
                self.text.tag_remove(tag, "1.0", tk.END)
                
        from pygments import lex
        from pygments.lexers import PythonLexer
        
        line = 1
        col = 0
        
        for token_type, value in lex(code, PythonLexer()):
            start_idx = f"{line}.{col}"
            
            newlines = value.count("\n")
            if newlines > 0:
                line += newlines
                col = len(value.split("\n")[-1])
            else:
                col += len(value)
                
            end_idx = f"{line}.{col}"
            
            # Map pygments tokens to configured tags
            t = token_type
            while t:
                tag_name = f"Token.{t}"
                if tag_name in self.highlight_tags:
                    self.text.tag_add(tag_name, start_idx, end_idx)
                    break
                t = t.parent

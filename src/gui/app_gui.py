import os
import sys
import platform
import subprocess
import tkinter as tk
from tkinter import messagebox, filedialog
import customtkinter as ctk
import threading
import json

from ..core.profile_manager import ProfileManager
from ..core.config_manager import ConfigManager
from ..core.path_resolver import resolve_game_config_path, get_steam_launch_options, set_steam_launch_options_for_path
from ..core.hardware_detector import HardwareDetector

# Set appearance and default color theme
ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")

# Modern dark-gaming theme palette
THEME = {
    "bg_dark": "#0B0E14",         # Deep slate dark background
    "bg_card": "#161B22",         # Lighter dark for cards
    "bg_sidebar": "#090C12",      # Slightly darker sidebar
    "accent": "#6366F1",          # Sleek Indigo accent (vibrant, modern)
    "accent_hover": "#4F46E5",    # Darker Indigo for hover
    "border": "#21262D",          # Fine border line
    "text_main": "#F3F4F6",       # Bright off-white text
    "text_muted": "#8B949E",      # Muted slate gray
    "success": "#10B981",         # Emerald green
    "success_hover": "#059669",   # Green hover
    "warning": "#F59E0B",         # Amber
    "warning_hover": "#D97706",   # Amber hover
    "danger": "#EF4444",          # Crimson red
    "danger_hover": "#DC2626",    # Crimson hover
    "bg_secondary": "#21262D",    # Secondary button background
    "bg_secondary_hover": "#30363D" # Secondary button hover
}

class DiffDialog(ctk.CTkToplevel):
    def __init__(self, parent, active_path, backup_path, backup_name):
        super().__init__(parent)
        self.title(f"Configuration Diff: Active vs {backup_name}")
        self.geometry("900x600")
        self.configure(fg_color=THEME["bg_dark"])
        
        self.transient(parent)
        self.grab_set()
        
        # Center window relative to parent
        parent.update_idletasks()
        x = parent.winfo_x() + (parent.winfo_width() - 900) // 2
        y = parent.winfo_y() + (parent.winfo_height() - 600) // 2
        self.geometry(f"+{x}+{y}")
        
        # Layout
        title_lbl = ctk.CTkLabel(
            self,
            text=f"Changes between Backup ({backup_name}) and Current Active File",
            font=ctk.CTkFont(family="Segoe UI", size=16, weight="bold"),
            text_color=THEME["text_main"]
        )
        title_lbl.pack(pady=(15, 10), padx=20, anchor="w")
        
        legend_frame = ctk.CTkFrame(self, fg_color="transparent")
        legend_frame.pack(pady=(0, 10), padx=20, fill="x")
        
        added_lbl = ctk.CTkLabel(legend_frame, text="  + Added in Active  ", fg_color="#1F3A26", text_color="#10B981", font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"))
        added_lbl.pack(side="left", padx=(0, 10))
        
        removed_lbl = ctk.CTkLabel(legend_frame, text="  - Missing in Active  ", fg_color="#441F21", text_color="#EF4444", font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"))
        removed_lbl.pack(side="left", padx=(0, 10))
        
        # Scrollable textbox for diff content
        text_frame = ctk.CTkFrame(self, fg_color=THEME["bg_card"], border_color=THEME["border"], border_width=1)
        text_frame.pack(fill="both", expand=True, padx=20, pady=(0, 15))
        
        self.textbox = tk.Text(
            text_frame,
            wrap="none",
            bg=THEME["bg_card"],
            fg=THEME["text_main"],
            insertbackground=THEME["text_main"],
            relief="flat",
            font=("Consolas", 10),
            padx=10,
            pady=10
        )
        self.textbox.pack(fill="both", expand=True, side="left")
        
        # Add scrollbars
        v_scroll = ctk.CTkScrollbar(text_frame, orientation="vertical", command=self.textbox.yview)
        v_scroll.pack(fill="y", side="right")
        self.textbox.configure(yscrollcommand=v_scroll.set)
        
        # Define text styles/tags for syntax highlighting
        self.textbox.tag_configure("added", background="#1F3A26", foreground="#10B981")
        self.textbox.tag_configure("removed", background="#441F21", foreground="#EF4444")
        self.textbox.tag_configure("header", foreground="#8B949E")
        self.textbox.tag_configure("info", foreground="#6366F1")
        
        # Load diff
        self.load_diff(active_path, backup_path)
        self.textbox.configure(state="disabled")
        
        # Close button
        close_btn = ctk.CTkButton(
            self,
            text="Close Diff",
            width=100,
            fg_color=THEME["bg_secondary"],
            hover_color=THEME["bg_secondary_hover"],
            text_color=THEME["text_main"],
            command=self.destroy
        )
        close_btn.pack(pady=(0, 15))
        
    def load_diff(self, active_path, backup_path):
        import difflib
        try:
            with open(active_path, "r", encoding="utf-8", errors="ignore") as f:
                active_lines = f.readlines()
            with open(backup_path, "r", encoding="utf-8", errors="ignore") as f:
                backup_lines = f.readlines()
                
            diff = difflib.unified_diff(
                backup_lines,
                active_lines,
                fromfile="Backup Point",
                tofile="Current Config",
                n=3
            )
            
            diff_lines = list(diff)
            if len(diff_lines) <= 2:
                self.textbox.insert("end", "No differences found between this backup point and current active config.\n", "info")
                return
                
            for line in diff_lines:
                if line.startswith("+++") or line.startswith("---"):
                    self.textbox.insert("end", line, "header")
                elif line.startswith("+"):
                    self.textbox.insert("end", line, "added")
                elif line.startswith("-"):
                    self.textbox.insert("end", line, "removed")
                elif line.startswith("@@"):
                    self.textbox.insert("end", line, "info")
                else:
                    self.textbox.insert("end", line)
        except Exception as e:
            self.textbox.insert("end", f"Error generating diff: {e}\n", "removed")


class ShaderCacheDialog(ctk.CTkToplevel):
    def __init__(self, parent, stats):
        super().__init__(parent)
        self.title("Shader Cache Cleanup Utility")
        self.geometry("600x480")
        self.configure(fg_color=THEME["bg_dark"])
        self.parent = parent
        self.stats = stats
        
        self.transient(parent)
        self.grab_set()
        
        parent.update_idletasks()
        x = parent.winfo_x() + (parent.winfo_width() - 600) // 2
        y = parent.winfo_y() + (parent.winfo_height() - 480) // 2
        self.geometry(f"+{x}+{y}")
        
        # Header
        title_lbl = ctk.CTkLabel(
            self,
            text="GPU & DirectX Shader Cache Clean Utility",
            font=ctk.CTkFont(family="Segoe UI", size=16, weight="bold"),
            text_color=THEME["text_main"]
        )
        title_lbl.pack(pady=(15, 5), padx=20, anchor="w")
        
        desc_lbl = ctk.CTkLabel(
            self,
            text="Shader caches prevent stuttering during gameplay, but they can become corrupted or bloated over time, causing performance drops. Clearing them forces the GPU/DirectX to regenerate clean shader state.",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color=THEME["text_muted"],
            wraplength=560,
            justify="left"
        )
        desc_lbl.pack(pady=(0, 15), padx=20, anchor="w")
        
        # List of caches
        list_frame = ctk.CTkScrollableFrame(
            self,
            fg_color=THEME["bg_card"],
            border_color=THEME["border"],
            border_width=1,
            height=220
        )
        list_frame.pack(fill="both", expand=True, padx=20, pady=(0, 15))
        
        self.checkboxes = {}
        
        total_size_bytes = 0
        total_files = 0
        
        for name, info in stats.items():
            size_mb = info["size_bytes"] / (1024 * 1024)
            total_size_bytes += info["size_bytes"]
            total_files += info["files"]
            
            # Sub frame for item
            item_frame = ctk.CTkFrame(list_frame, fg_color="transparent")
            item_frame.pack(fill="x", pady=5)
            
            # Checkbox
            var = tk.BooleanVar(value=info["size_bytes"] > 0)
            chk = ctk.CTkCheckBox(
                item_frame,
                text=f"{name} ({info['files']} files)",
                variable=var,
                font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
                text_color=THEME["text_main"],
                checkmark_color="black",
                hover_color=THEME["accent_hover"],
                fg_color=THEME["accent"]
            )
            chk.pack(side="left", padx=5)
            self.checkboxes[name] = (var, info["path"])
            
            # Size Label
            size_lbl = ctk.CTkLabel(
                item_frame,
                text=f"{size_mb:.2f} MB",
                font=ctk.CTkFont(family="Consolas", size=12),
                text_color=THEME["success"] if info["size_bytes"] > 0 else THEME["text_muted"]
            )
            size_lbl.pack(side="right", padx=10)
            
        # Summary
        total_mb = total_size_bytes / (1024 * 1024)
        summary_lbl = ctk.CTkLabel(
            self,
            text=f"Total reclaimable: {total_mb:.2f} MB in {total_files} files.",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            text_color=THEME["text_main"]
        )
        summary_lbl.pack(pady=(0, 15), padx=20, anchor="w")
        
        # Actions
        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(pady=(0, 15))
        
        self.clean_btn = ctk.CTkButton(
            btn_frame,
            text="Clean Selected Caches",
            width=160,
            fg_color=THEME["danger"],
            hover_color=THEME["danger_hover"],
            text_color="white",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.perform_cleanup
        )
        self.clean_btn.pack(side="left", padx=10)
        
        cancel_btn = ctk.CTkButton(
            btn_frame,
            text="Cancel",
            width=100,
            fg_color=THEME["bg_secondary"],
            hover_color=THEME["bg_secondary_hover"],
            text_color=THEME["text_main"],
            command=self.destroy
        )
        cancel_btn.pack(side="left", padx=10)
        
    def perform_cleanup(self):
        selected_paths = []
        for name, (var, path) in self.checkboxes.items():
            if var.get():
                selected_paths.append((name, path))
                
        if not selected_paths:
            messagebox.showinfo("No Selection", "Please select at least one shader cache category to clean.")
            return
            
        confirm = messagebox.askyesno(
            "Confirm Cleanup",
            "Clearing shader caches is safe, but note that the OS or GPU driver blocks deletion of files currently in use by active processes.\n\n"
            "Would you like to proceed with cleaning selected folders?"
        )
        if not confirm:
            return
            
        cleaned_files = 0
        cleaned_bytes = 0
        failed_files = 0
        
        for name, path in selected_paths:
            if not os.path.exists(path):
                continue
            for root, dirs, files in os.walk(path, topdown=False):
                for f in files:
                    fp = os.path.join(root, f)
                    try:
                        sz = os.path.getsize(fp)
                        os.remove(fp)
                        cleaned_files += 1
                        cleaned_bytes += sz
                    except OSError:
                        failed_files += 1
                for d in dirs:
                    dp = os.path.join(root, d)
                    try:
                        os.rmdir(dp)
                    except OSError:
                        pass
                        
        cleaned_mb = cleaned_bytes / (1024 * 1024)
        
        result_msg = f"Shader cache cleanup completed!\n\n• Cleaned: {cleaned_files} files ({cleaned_mb:.2f} MB)\n"
        if failed_files > 0:
            result_msg += f"• Skipped: {failed_files} files (currently in use/locked by system)"
            
        messagebox.showinfo("Cleanup Summary", result_msg)
        self.destroy()
        
        if hasattr(self.parent, "show_status"):
            self.parent.show_status(f"Cleaned {cleaned_mb:.2f} MB shader cache files.", is_error=False)


class IntroDialog(ctk.CTkToplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.parent = parent
        self.title("Welcome to Config Optimizer")
        self.geometry("620x510")
        self.resizable(False, False)
        self.configure(fg_color=THEME["bg_dark"])
        
        self.transient(parent)
        self.grab_set()
        
        parent.update_idletasks()
        parent_x = parent.winfo_x()
        parent_y = parent.winfo_y()
        parent_w = parent.winfo_width()
        parent_h = parent.winfo_height()
        
        x = parent_x + (parent_w - 620) // 2
        y = parent_y + (parent_h - 510) // 2
        self.geometry(f"+{x}+{y}")
        
        self.setup_ui()
        
    def setup_ui(self):
        main_frame = ctk.CTkFrame(self, corner_radius=0, fg_color=THEME["bg_dark"])
        main_frame.pack(fill="both", expand=True, padx=15, pady=15)
        
        title_lbl = ctk.CTkLabel(
            main_frame,
            text="Get Started with Config Optimizer",
            font=ctk.CTkFont(family="Segoe UI", size=20, weight="bold"),
            text_color=THEME["accent"]
        )
        title_lbl.pack(pady=(20, 5))
        
        subtitle_lbl = ctk.CTkLabel(
            main_frame,
            text="A quick guide to safely modifying and optimizing your game profiles.",
            font=ctk.CTkFont(family="Segoe UI", size=13, slant="italic"),
            text_color=THEME["text_muted"]
        )
        subtitle_lbl.pack(pady=(0, 15))
        
        content_frame = ctk.CTkScrollableFrame(main_frame, fg_color="transparent")
        content_frame.pack(fill="both", expand=True, padx=10, pady=5)
        
        steps = [
            ("Select Game", "Pick a supported game from the sidebar library, or run an Auto-Scan to find installed games.", "1"),
            ("Target Files", "We automatically locate and classify configuration files (graphics, controls, engine options).", "2"),
            ("Adjust Options", "Use category sliders for easy performance gains, or drop into the Advanced Editor for direct key editing.", "3"),
            ("Write Changes", "Changes are kept in memory until saved. Applying updates automatically creates a restore point before writing to disk.", "4")
        ]
        
        for title, desc, step_num in steps:
            card = ctk.CTkFrame(content_frame, corner_radius=8, border_width=1, border_color=THEME["border"], fg_color=THEME["bg_card"])
            card.pack(fill="x", padx=5, pady=5)
            
            num_lbl = ctk.CTkLabel(card, text=step_num, font=ctk.CTkFont(family="Segoe UI", size=20, weight="bold"), text_color=THEME["accent"])
            num_lbl.pack(side="left", padx=20, pady=10)
            
            info_frame = ctk.CTkFrame(card, fg_color="transparent")
            info_frame.pack(side="left", fill="both", expand=True, padx=5, pady=10)
            
            card_title = ctk.CTkLabel(info_frame, text=title, font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"), text_color=THEME["text_main"])
            card_title.pack(anchor="w")
            
            card_desc = ctk.CTkLabel(info_frame, text=desc, font=ctk.CTkFont(family="Segoe UI", size=12), wraplength=420, justify="left", text_color=THEME["text_muted"])
            card_desc.pack(anchor="w", pady=(2, 0))
            
        bottom_frame = ctk.CTkFrame(main_frame, fg_color="transparent")
        bottom_frame.pack(fill="x", side="bottom", pady=(15, 10), padx=10)
        
        self.dont_show_var = tk.BooleanVar(value=False)
        dont_show_cb = ctk.CTkCheckBox(
            bottom_frame,
            text="Don't show this guide on startup again",
            variable=self.dont_show_var,
            font=ctk.CTkFont(family="Segoe UI", size=12),
            fg_color=THEME["accent"],
            hover_color=THEME["accent_hover"],
            text_color=THEME["text_main"]
        )
        dont_show_cb.pack(side="left")
        
        start_btn = ctk.CTkButton(
            bottom_frame,
            text="Get Started",
            width=120,
            fg_color=THEME["accent"],
            hover_color=THEME["accent_hover"],
            text_color=THEME["text_main"],
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.on_close
        )
        start_btn.pack(side="right")
        
    def on_close(self):
        # Save preference
        if self.dont_show_var.get():
            self.parent.show_intro = False
            self.parent.save_user_state()
        self.grab_release()
        self.destroy()

class ComparisonDialog(ctk.CTkToplevel):
    def __init__(self, parent, tweak_key, friendly_name):
        super().__init__(parent)
        self.parent = parent
        self.title(f"Visual Preview: {friendly_name}")
        self.geometry("600x450")
        self.resizable(False, False)
        self.configure(fg_color=THEME["bg_dark"])
        
        self.transient(parent)
        self.grab_set()
        
        parent.update_idletasks()
        parent_x = parent.winfo_x()
        parent_y = parent.winfo_y()
        parent_w = parent.winfo_width()
        parent_h = parent.winfo_height()
        
        x = parent_x + (parent_w - 600) // 2
        y = parent_y + (parent_h - 450) // 2
        self.geometry(f"+{x}+{y}")
        
        self.tweak_key = tweak_key.lower()
        self.friendly_name = friendly_name
        self.setup_ui()
        
    def setup_ui(self):
        main_frame = ctk.CTkFrame(self, corner_radius=12, fg_color=THEME["bg_dark"])
        main_frame.pack(fill="both", expand=True, padx=15, pady=15)
        
        title_lbl = ctk.CTkLabel(
            main_frame,
            text=f"Visual Comparison: {self.friendly_name}",
            font=ctk.CTkFont(family="Segoe UI", size=16, weight="bold"),
            text_color=THEME["accent"]
        )
        title_lbl.pack(pady=(15, 5))
        
        desc_lbl = ctk.CTkLabel(
            main_frame, 
            text="See the visual difference between the settings below:", 
            font=ctk.CTkFont(family="Segoe UI", size=12, slant="italic"), 
            text_color=THEME["text_muted"]
        )
        desc_lbl.pack(pady=(0, 15))
        
        compare_container = ctk.CTkFrame(main_frame, fg_color="transparent")
        compare_container.pack(fill="both", expand=True, padx=5, pady=5)
        compare_container.columnconfigure(0, weight=1)
        compare_container.columnconfigure(1, weight=1)
        compare_container.rowconfigure(0, weight=1)
        
        left_card = ctk.CTkFrame(compare_container, corner_radius=8, border_width=1, border_color=THEME["border"], fg_color=THEME["bg_card"])
        left_card.grid(row=0, column=0, padx=8, pady=5, sticky="nsew")
        
        right_card = ctk.CTkFrame(compare_container, corner_radius=8, border_width=1, border_color=THEME["border"], fg_color=THEME["bg_card"])
        right_card.grid(row=0, column=1, padx=8, pady=5, sticky="nsew")
        
        left_title = "Disabled / Low"
        right_title = "Enabled / High"
        
        canvas_left = tk.Canvas(left_card, bg=THEME["bg_dark"], highlightthickness=0, height=180)
        canvas_left.pack(fill="both", expand=True, padx=5, pady=5)
        
        canvas_right = tk.Canvas(right_card, bg=THEME["bg_dark"], highlightthickness=0, height=180)
        canvas_right.pack(fill="both", expand=True, padx=5, pady=5)
        
        left_desc = ""
        right_desc = ""
        
        if "vsync" in self.tweak_key or "presentinterval" in self.tweak_key:
            left_title = "VSync OFF"
            right_title = "VSync ON"
            left_desc = "Unlocked FPS\nPotential screen tearing\nLower input lag"
            right_desc = "Framerate capped\nSmooth rendering\nSlight input latency"
            
            canvas_left.create_rectangle(15, 15, 245, 165, fill="#1B1F27", outline="#30363D")
            canvas_left.create_line(15, 80, 120, 80, fill=THEME["danger"], width=2)
            canvas_left.create_line(120, 90, 245, 90, fill=THEME["danger"], width=2)
            canvas_left.create_rectangle(50, 30, 110, 80, fill=THEME["accent"], outline="")
            canvas_left.create_rectangle(70, 90, 130, 140, fill=THEME["accent"], outline="")
            canvas_left.create_text(130, 115, text="TEARING LINE", fill=THEME["danger"], font=("Helvetica", 8, "bold"))
            
            canvas_right.create_rectangle(15, 15, 245, 165, fill="#1B1F27", outline="#30363D")
            canvas_right.create_rectangle(60, 40, 120, 130, fill=THEME["accent"], outline="")
            canvas_right.create_text(130, 85, text="SYNCED / SMOOTH", fill=THEME["success"], font=("Helvetica", 8, "bold"))
            
        elif "shadow" in self.tweak_key:
            left_title = "Shadows LOW (512)"
            right_title = "Shadows HIGH (4096)"
            left_desc = "Pixelated/blocky shadows\nMaximum frame rate\nLow VRAM usage"
            right_desc = "Sharp, soft shadows\nModerate frame drop\nHigh VRAM usage"
            
            canvas_left.create_rectangle(15, 15, 245, 165, fill="#1B1F27", outline="#30363D")
            canvas_left.create_oval(110, 30, 140, 60, fill="#FFD700", outline="")
            for x in range(50, 190, 15):
                canvas_left.create_rectangle(x, 110, x+15, 125, fill="#0F0F0F", outline="#222222")
            canvas_left.create_text(130, 85, text="BLOCKY SHADOWS", fill=THEME["text_muted"], font=("Helvetica", 8, "bold"))
            
            canvas_right.create_rectangle(15, 15, 245, 165, fill="#1B1F27", outline="#30363D")
            canvas_right.create_oval(110, 30, 140, 60, fill="#FFD700", outline="")
            canvas_right.create_oval(40, 110, 180, 125, fill="#0A0A0A", outline="")
            canvas_right.create_text(130, 85, text="SMOOTH GRADIENT", fill=THEME["success"], font=("Helvetica", 8, "bold"))
            
        elif "motionblur" in self.tweak_key or "blur" in self.tweak_key:
            left_title = "Motion Blur OFF"
            right_title = "Motion Blur ON"
            left_desc = "Sharp image in motion\nPrecise aiming/tracking\nClean visual feedback"
            right_desc = "Smudged/cinematic motion\nCan cause motion sickness\nBlurs fast moving details"
            
            canvas_left.create_rectangle(15, 15, 245, 165, fill="#1B1F27", outline="#30363D")
            canvas_left.create_rectangle(90, 60, 140, 110, fill=THEME["accent"], outline="white", width=2)
            canvas_left.create_text(115, 85, text="SHARP", fill="white", font=("Helvetica", 8, "bold"))
            
            canvas_right.create_rectangle(15, 15, 245, 165, fill="#1B1F27", outline="#30363D")
            for i in range(4):
                offset = i * 12
                alpha_col = f"gray{20 + i*15}"
                canvas_right.create_rectangle(60 + offset, 60, 110 + offset, 110, fill=THEME["accent"], outline=alpha_col)
            canvas_right.create_text(135, 85, text="BLURRED", fill=THEME["text_muted"], font=("Helvetica", 8, "bold"))
            
        elif "ao" in self.tweak_key or "occlusion" in self.tweak_key:
            left_title = "Ambient Occlusion OFF"
            right_title = "Ambient Occlusion ON"
            left_desc = "Flat lighting in corners\nExtra performance\nObjects look floating"
            right_desc = "Realistic corner shadows\nGrounded world elements\nSmall performance cost"
            
            canvas_left.create_rectangle(15, 15, 245, 165, fill="#1B1F27", outline="#30363D")
            canvas_left.create_rectangle(70, 90, 160, 130, fill="#888888")
            canvas_left.create_line(15, 130, 245, 130, fill="#555555", width=2)
            
            canvas_right.create_rectangle(15, 15, 245, 165, fill="#1B1F27", outline="#30363D")
            canvas_right.create_oval(60, 122, 170, 133, fill="#0B0B0B", outline="")
            canvas_right.create_rectangle(70, 90, 160, 130, fill="#888888")
            canvas_right.create_line(15, 130, 245, 130, fill="#555555", width=2)
            
        else:
            left_title = "Performance Option"
            right_title = "High Quality Option"
            left_desc = "Higher Frame Rates\nLower VRAM & GPU load\nLower asset detail level"
            right_desc = "Maximum Visual Fidelity\nDetailed shaders & mesh\nHigh VRAM usage"
            
            canvas_left.create_rectangle(15, 15, 245, 165, fill="#1B1F27", outline="#30363D")
            canvas_left.create_polygon(40, 130, 90, 60, 140, 130, fill=THEME["accent"])
            canvas_left.create_text(120, 85, text="LOW DETAIL", fill=THEME["text_muted"], font=("Helvetica", 8, "bold"))
            
            canvas_right.create_rectangle(15, 15, 245, 165, fill="#1B1F27", outline="#30363D")
            canvas_right.create_polygon(40, 130, 90, 60, 140, 130, fill=THEME["accent"], outline="white", width=2)
            canvas_right.create_oval(80, 80, 100, 100, fill="#FFD700")
            canvas_right.create_text(120, 85, text="HIGH DETAIL", fill="white", font=("Helvetica", 8, "bold"))

        left_lbl = ctk.CTkLabel(left_card, text=left_title, font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"), text_color=THEME["text_main"])
        left_lbl.pack(pady=3)
        left_desc_lbl = ctk.CTkLabel(left_card, text=left_desc, font=ctk.CTkFont(family="Segoe UI", size=10), text_color=THEME["text_muted"], justify="left")
        left_desc_lbl.pack(pady=(0, 8))
        
        right_lbl = ctk.CTkLabel(right_card, text=right_title, font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"), text_color=THEME["text_main"])
        right_lbl.pack(pady=3)
        right_desc_lbl = ctk.CTkLabel(right_card, text=right_desc, font=ctk.CTkFont(family="Segoe UI", size=10), text_color=THEME["text_muted"], justify="left")
        right_desc_lbl.pack(pady=(0, 8))
        
        close_btn = ctk.CTkButton(
            main_frame, 
            text="Close Preview", 
            width=120, 
            fg_color=THEME["accent"],
            hover_color=THEME["accent_hover"],
            text_color=THEME["text_main"],
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.on_close
        )
        close_btn.pack(side="bottom", pady=10)
        
    def on_close(self):
        self.grab_release()
        self.destroy()

class AddKeyDialog(ctk.CTkToplevel):
    def __init__(self, parent, default_section):
        super().__init__(parent)
        self.parent = parent
        self.title("Add Custom Config Key")
        self.geometry("450x300")
        self.resizable(False, False)
        self.configure(fg_color=THEME["bg_dark"])
        
        self.transient(parent)
        self.grab_set()
        
        parent.update_idletasks()
        parent_x = parent.winfo_x()
        parent_y = parent.winfo_y()
        parent_w = parent.winfo_width()
        parent_h = parent.winfo_height()
        
        x = parent_x + (parent_w - 450) // 2
        y = parent_y + (parent_h - 300) // 2
        self.geometry(f"+{x}+{y}")
        
        self.default_section = default_section
        self.setup_ui()
        
    def setup_ui(self):
        main_frame = ctk.CTkFrame(self, corner_radius=12, fg_color=THEME["bg_dark"])
        main_frame.pack(fill="both", expand=True, padx=15, pady=15)
        
        title_lbl = ctk.CTkLabel(
            main_frame,
            text="Add Custom Configuration Key",
            font=ctk.CTkFont(family="Segoe UI", size=16, weight="bold"),
            text_color=THEME["accent"]
        )
        title_lbl.pack(pady=(15, 10))
        
        sec_lbl = ctk.CTkLabel(main_frame, text="Section Name:", font=ctk.CTkFont(family="Segoe UI", size=12), text_color=THEME["text_main"])
        sec_lbl.pack(anchor="w", padx=20)
        self.sec_entry = ctk.CTkEntry(
            main_frame, 
            width=350,
            fg_color=THEME["bg_card"],
            border_color=THEME["border"],
            text_color=THEME["text_main"]
        )
        self.sec_entry.pack(padx=20, pady=(0, 10))
        if self.default_section and self.default_section != "(No sections found)":
            self.sec_entry.insert(0, self.default_section)
            
        key_lbl = ctk.CTkLabel(main_frame, text="Key Name:", font=ctk.CTkFont(family="Segoe UI", size=12), text_color=THEME["text_main"])
        key_lbl.pack(anchor="w", padx=20)
        self.key_entry = ctk.CTkEntry(
            main_frame, 
            width=350,
            fg_color=THEME["bg_card"],
            border_color=THEME["border"],
            text_color=THEME["text_main"]
        )
        self.key_entry.pack(padx=20, pady=(0, 10))
        
        val_lbl = ctk.CTkLabel(main_frame, text="Value:", font=ctk.CTkFont(family="Segoe UI", size=12), text_color=THEME["text_main"])
        val_lbl.pack(anchor="w", padx=20)
        self.val_entry = ctk.CTkEntry(
            main_frame, 
            width=350,
            fg_color=THEME["bg_card"],
            border_color=THEME["border"],
            text_color=THEME["text_main"]
        )
        self.val_entry.pack(padx=20, pady=(0, 15))
        
        btn_frame = ctk.CTkFrame(main_frame, fg_color="transparent")
        btn_frame.pack(fill="x", padx=20, side="bottom", pady=10)
        
        cancel_btn = ctk.CTkButton(
            btn_frame,
            text="Cancel",
            width=100,
            fg_color=THEME["bg_secondary"],
            hover_color=THEME["bg_secondary_hover"],
            text_color=THEME["text_main"],
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.destroy
        )
        cancel_btn.pack(side="left")
        
        add_btn = ctk.CTkButton(
            btn_frame,
            text="Add Key",
            width=120,
            fg_color=THEME["accent"],
            hover_color=THEME["accent_hover"],
            text_color=THEME["text_main"],
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.on_add
        )
        add_btn.pack(side="right")
        
    def on_add(self):
        sec = self.sec_entry.get().strip()
        key = self.key_entry.get().strip()
        val = self.val_entry.get().strip()
        
        if not sec or not key:
            messagebox.showerror("Write Failure", "Section Name and Key Name cannot be empty.")
            return
            
        self.parent.add_custom_key(sec, key, val)
        self.destroy()

class GameConfigApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        
        self.title("Refactored Happiness - Game Config Scanner & Optimizer")
        self.geometry("1150x750")
        self.minsize(1000, 650)
        self.configure(fg_color=THEME["bg_dark"])
        
        # Set window icon safely
        try:
            # Set AppUserModelID on Windows so the custom icon shows up on the taskbar/hotbar
            if platform.system() == "Windows" and "unittest" not in sys.modules:
                import ctypes
                ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("UniversalGameConfig.ScannerOptimizer.1.0")
            
            # Skip icon loading in unit tests to avoid pyimage cross-interpreter warnings
            if "unittest" not in sys.modules:
                base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
                icon_path = os.path.join(base_dir, "app_icon.png")
                if os.path.exists(icon_path):
                    from PIL import Image, ImageTk
                    pil_img = Image.open(icon_path)
                    img = ImageTk.PhotoImage(pil_img)
                    self.app_icon_img = img  # Keep reference to prevent garbage collection
                    self.wm_iconphoto(False, img)
        except Exception as e:
            print(f"Could not load window icon: {e}", file=sys.stderr)
            
        # Detect hardware specs
        self.cpu_cores, self.cpu_name, self.gpu_name, self.gpu_vram = HardwareDetector.get_system_specs()
        
        # Core managers
        self.profile_manager = ProfileManager()
        
        # State variables
        self.current_game = None
        self.current_file_idx = 0
        self.config_data = {}          # Loaded config data: {section: {key: value}}
        self.original_config_data = {} # Pristine state at load: {section: {key: value}}
        self.pending_changes = {}      # Modified unsaved changes: {section: {key: value}}
        self.custom_paths = {}         # User manually selected paths: {game_id: {file_index: path}}
        self.show_intro = True
        
        # Load persistent user state (manually mapped paths, intro preferences)
        self.load_user_state()
        
        # Auto-Scan state variables
        self.scanned_games = []
        self.is_scanning = False
        
        # Search queries
        self.game_search_query = ""
        self.key_search_query = ""
        
        # UI Element trackers
        self.game_buttons = {}
        self.tweak_widgets = {}        # Track widgets for recommended tweaks to update them
        
        # Layout Setup
        self.setup_layout()
        
        # Load initial game list
        self.populate_game_list()
        
        # Show welcome screen
        self.show_welcome_view()
        
        # Show welcome guide popup on startup if enabled
        if "unittest" not in sys.modules:
            self.after(500, self.show_intro_dialog_if_needed)

    def get_user_state_path(self) -> str:
        """Get the path to store user configuration/state (e.g., custom paths, intro visibility preference)."""
        if platform.system() == "Windows":
            base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA") or os.path.expanduser("~")
        elif platform.system() == "Darwin":
            base = os.path.expanduser("~/Library/Application Support")
        else:  # Linux/other
            base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
        
        app_dir = os.path.join(base, "GameConfigOptimizer")
        os.makedirs(app_dir, exist_ok=True)
        return os.path.join(app_dir, "user_state.json")

    def save_user_state(self):
        """Saves custom file paths and preferences to a JSON file in AppData."""
        try:
            state_path = self.get_user_state_path()
            state_data = {
                "show_intro": self.show_intro,
                "custom_paths": self.custom_paths
            }
            with open(state_path, "w", encoding="utf-8") as f:
                json.dump(state_data, f, indent=4)
        except Exception as e:
            print(f"Error saving user state: {e}", file=sys.stderr)

    def load_user_state(self):
        """Loads custom file paths and preferences from the JSON user state file."""
        self.custom_paths = {}
        self.show_intro = True
        try:
            state_path = self.get_user_state_path()
            if os.path.exists(state_path):
                with open(state_path, "r", encoding="utf-8") as f:
                    state_data = json.load(f)
                self.show_intro = state_data.get("show_intro", True)
                
                raw_paths = state_data.get("custom_paths", {})
                # Convert file_index strings back to integers
                for game_id, file_paths in raw_paths.items():
                    self.custom_paths[game_id] = {}
                    for file_idx_str, path in file_paths.items():
                        try:
                            self.custom_paths[game_id][int(file_idx_str)] = path
                        except ValueError:
                            self.custom_paths[game_id][file_idx_str] = path
        except Exception as e:
            print(f"Error loading user state: {e}", file=sys.stderr)

    def show_intro_dialog_if_needed(self):
        """Shows the welcome guide popup if self.show_intro is True."""
        if self.show_intro:
            IntroDialog(self)

    def glow_active_config_selector(self):
        """Makes the Active Config File label and selector glow/flash to draw user attention."""
        if not hasattr(self, "file_selector") or not self.file_selector:
            return
        if not hasattr(self, "file_selector_label") or not self.file_selector_label:
            return
            
        # Try to capture current/original values
        try:
            orig_lbl_color = self.file_selector_label.cget("text_color")
        except Exception:
            orig_lbl_color = ("black", "white")
            
        is_segmented = isinstance(self.file_selector, ctk.CTkSegmentedButton)
        try:
            if is_segmented:
                orig_sel_color = self.file_selector.cget("selected_color")
            else:
                orig_sel_color = self.file_selector.cget("fg_color")
                orig_btn_color = self.file_selector.cget("button_color")
        except Exception:
            orig_sel_color = None
            orig_btn_color = None

        glow_lbl_color = "#FF9800" # Bright Orange
        glow_widget_color = "#E65100" # Darker Orange / Amber
        
        def apply_colors(glow: bool):
            if not hasattr(self, "file_selector") or not self.file_selector or not self.file_selector.winfo_exists():
                return
            if not hasattr(self, "file_selector_label") or not self.file_selector_label or not self.file_selector_label.winfo_exists():
                return
                
            if glow:
                self.file_selector_label.configure(text_color=glow_lbl_color)
                if is_segmented:
                    self.file_selector.configure(selected_color=glow_widget_color)
                else:
                    self.file_selector.configure(fg_color=glow_widget_color, button_color=glow_widget_color)
            else:
                self.file_selector_label.configure(text_color=orig_lbl_color if orig_lbl_color else ("black", "white"))
                if is_segmented:
                    self.file_selector.configure(selected_color=orig_sel_color if orig_sel_color else ("#3B8ED0", "#1F538D"))
                else:
                    self.file_selector.configure(
                        fg_color=orig_sel_color if orig_sel_color else ("#3B8ED0", "#1F538D"),
                        button_color=orig_btn_color if orig_btn_color else ("#3B8ED0", "#1F538D")
                    )

        # Sequence of 2 glows:
        # 150ms: glow 1
        # 450ms: normal
        # 750ms: glow 2
        # 1050ms: normal
        self.after(150, lambda: apply_colors(True))
        self.after(450, lambda: apply_colors(False))
        self.after(750, lambda: apply_colors(True))
        self.after(1050, lambda: apply_colors(False))

    def show_comparison(self, key, friendly_name):
        """Opens a ComparisonDialog modal for visual before/after previews."""
        ComparisonDialog(self, key, friendly_name)

    def apply_preset(self, preset_name: str):
        """Applies a preset (Max Performance, Balanced, Visual Quality) to the active config."""
        if not self.current_game or not self.config_data:
            messagebox.showerror(
                "Preset Failed", 
                "No active configuration file is loaded. Please select a game and map its path first."
            )
            return
            
        confirm = messagebox.askyesno(
            "Confirm Preset Application",
            f"Are you sure you want to apply the '{preset_name}' preset?\n\n"
            "This will adjust graphics, shadows, LOD, and performance settings. "
            "You will still need to click 'Apply & Save Changes' to write these changes to disk."
        )
        if not confirm:
            return
            
        changes_applied = 0
        
        # Check for profile-specific custom presets first (data-driven overrides)
        custom_presets = self.current_game.get("presets", {})
        if preset_name in custom_presets:
            tweaks = custom_presets[preset_name]
            for tweak in tweaks:
                section = tweak.get("section")
                key = tweak.get("key")
                target_val = tweak.get("value")
                
                curr_val = self.config_data.get(section, {}).get(key, "")
                if str(curr_val).strip() != str(target_val).strip():
                    if section not in self.pending_changes:
                        self.pending_changes[section] = {}
                    self.pending_changes[section][key] = target_val
                    
                    if section not in self.config_data:
                        self.config_data[section] = {}
                    self.config_data[section][key] = target_val
                    changes_applied += 1
        else:
            # Fall back to generic rules
            preset_rules = [
                (r"vsync|presentinterval|present_interval|busevsync", "0", "1", "1"),
                (r"maxfps|fmaxfps|frameratelimit|fpslimit", "360", "144", "0"),
                (r"shadowmapresolution|ishadowmapresolution", "512", "2048", "4096"),
                (r"shadowquality|ishadowdetail|bshadows|shadowmapsize|sg\.shadowquality", "0", "2", "3"),
                (r"raytracing|rtx|accumulationspeed", "0", "1", "2"),
                (r"motionblur|bmotionblur|depthoffield|bdo_depth_of_field|bdof", "0", "0", "1"),
                (r"antialiasing|iaa|buseantialiasing|sg\.antialiasingquality", "0", "2", "3"),
                (r"dlss|fsr|xess|upscale", "1", "1", "0"),
                (r"ugridstoload", "5", "5", "7"),
                (r"waterdetail|iwaterdetail", "0", "1", "2"),
                (r"ssao|ambientocclusion|bambientocclusion", "0", "1", "2"),
                (r"volumetric|bgodrays|godrays", "0", "1", "2"),
                (r"decals|idecal|particles", "0", "100", "1000"),
                (r"sg\.resolutionquality", "50.000000", "85.000000", "100.000000"),
                (r"sg\.viewdistancequality", "0", "2", "3"),
                (r"sg\.postprocessquality", "0", "2", "3"),
                (r"sg\.texturequality", "0", "2", "3"),
                (r"sg\.effectsquality", "0", "2", "3"),
                (r"sg\.foliagequality", "0", "2", "3"),
                (r"sg\.shadingquality", "0", "2", "3")
            ]
            
            if preset_name == "Max Performance":
                idx = 1
            elif preset_name == "Balanced":
                idx = 2
            else: # Visual Quality
                idx = 3
                
            def format_val_like_original(orig_val, target_val_str):
                orig_lower = str(orig_val).lower().strip()
                target_is_true = target_val_str in ("1", "true", "yes", "on")
                if orig_lower in ("true", "false"):
                    return "True" if target_is_true else "False"
                elif orig_lower in ("yes", "no"):
                    return "Yes" if target_is_true else "No"
                elif orig_lower in ("on", "off"):
                    return "On" if target_is_true else "Off"
                return target_val_str
                
            import re
            for section, keys in self.config_data.items():
                for key, val in keys.items():
                    low_key = key.lower()
                    for pattern, val_low, val_med, val_high in preset_rules:
                        if re.search(pattern, low_key):
                            raw_target = val_low if idx == 1 else (val_med if idx == 2 else val_high)
                            target_val = format_val_like_original(val, raw_target)
                            if str(val).strip() != str(target_val).strip():
                                if section not in self.pending_changes:
                                    self.pending_changes[section] = {}
                                self.pending_changes[section][key] = target_val
                                self.config_data[section][key] = target_val
                                changes_applied += 1
                                break
                                
        if changes_applied > 0:
            self.refresh_tweaks_view()
            self.refresh_graphics_view()
            self.refresh_advanced_view()
            self.check_save_button_state()
            self.show_status(f"Preset '{preset_name}' applied. Modified {changes_applied} keys.", is_error=False)
        else:
            self.show_status(f"Preset '{preset_name}' applied. No settings needed changing.", is_error=False)

    def apply_auto_tune(self):
        """Automatically determines and applies the best preset based on CPU/GPU specifications."""
        if not self.current_game or not self.config_data:
            messagebox.showerror(
                "Auto-Tune Failed", 
                "No active configuration file is loaded. Please select a game first."
            )
            return
            
        preset_name = "Balanced"
        reason = "System hardware falls in the mid-range bracket."
        vram = self.gpu_vram
        cores = self.cpu_cores
        
        if vram is not None:
            if vram <= 3.0 or cores <= 4:
                preset_name = "Max Performance"
                reason = f"Low-end hardware profile detected (VRAM: {vram:.1f}GB, CPU cores: {cores})."
            elif vram > 6.0 and cores >= 6:
                preset_name = "Visual Quality"
                reason = f"High-end hardware profile detected (VRAM: {vram:.1f}GB, CPU cores: {cores})."
            else:
                preset_name = "Balanced"
                reason = f"Mid-range hardware profile detected (VRAM: {vram:.1f}GB, CPU cores: {cores})."
        else:
            if cores <= 4:
                preset_name = "Max Performance"
                reason = f"Low CPU core count ({cores}) and undetected GPU VRAM."
            else:
                preset_name = "Balanced"
                reason = f"Undetected GPU VRAM with {cores} CPU cores."
                
        messagebox.showinfo(
            "Auto-Tune Analysis",
            f"We detected the following hardware details:\n"
            f"• CPU: {self.cpu_name} ({cores} Cores)\n"
            f"• GPU: {self.gpu_name} ({vram:.1f}GB VRAM if detected)\n\n"
            f"Based on this profile, we recommend the '{preset_name}' configuration preset.\n"
            f"({reason})\n\n"
            f"This will adjust the settings on-screen. Don't forget to click 'Apply & Save Changes' to write the updates to your config file."
        )
        self.apply_preset(preset_name)

    def setup_layout(self):
        # Configure grid layout (1 row, 2 columns)
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=0) # Sidebar
        self.grid_columnconfigure(1, weight=1) # Main area
        
        # Sidebar setup
        self.sidebar_frame = ctk.CTkFrame(
            self, 
            width=280, 
            corner_radius=0,
            fg_color=THEME["bg_sidebar"],
            border_width=1,
            border_color=THEME["border"]
        )
        self.sidebar_frame.grid(row=0, column=0, sticky="nsew", padx=0, pady=0)
        self.sidebar_frame.grid_rowconfigure(3, weight=1) # Scrollable game list gets expansion (row 3)
        
        # Logo / Title
        self.logo_label = ctk.CTkLabel(
            self.sidebar_frame, 
            text="Config Optimizer", 
            font=ctk.CTkFont(family="Segoe UI", size=20, weight="bold"),
            text_color=THEME["accent"]
        )
        self.logo_label.grid(row=0, column=0, padx=20, pady=(20, 10), sticky="w")
        
        # Sidebar Mode Switcher
        self.sidebar_mode = ctk.CTkSegmentedButton(
            self.sidebar_frame,
            values=["Presets", "Auto-Scan"],
            command=self.on_sidebar_mode_changed,
            selected_color=THEME["accent"],
            unselected_color=THEME["bg_dark"],
            text_color=THEME["text_main"]
        )
        self.sidebar_mode.grid(row=1, column=0, padx=15, pady=(0, 10), sticky="ew")
        self.sidebar_mode.set("Presets")
        
        # Search Entry
        self.search_entry = ctk.CTkEntry(
            self.sidebar_frame, 
            placeholder_text="Search games...",
            fg_color=THEME["bg_card"],
            border_color=THEME["border"],
            text_color=THEME["text_main"],
            placeholder_text_color=THEME["text_muted"]
        )
        self.search_entry.grid(row=2, column=0, padx=15, pady=(0, 15), sticky="ew")
        self.search_entry.bind("<KeyRelease>", self.on_game_search)
        
        # Scrollable Game List Frame
        self.game_list_frame = ctk.CTkScrollableFrame(
            self.sidebar_frame, 
            label_text="Supported Games",
            fg_color="transparent",
            label_text_color=THEME["text_main"]
        )
        self.game_list_frame.grid(row=3, column=0, padx=10, pady=(0, 10), sticky="nsew")
        self.game_list_frame.columnconfigure(0, weight=1)
        
        # Sidebar Footer (System status)
        self.sidebar_footer = ctk.CTkFrame(self.sidebar_frame, fg_color="transparent")
        self.sidebar_footer.grid(row=4, column=0, padx=15, pady=10, sticky="ew")
        
        os_name = platform.system()
        cpu_display = self.cpu_name if len(self.cpu_name) < 28 else self.cpu_name[:25] + "..."
        gpu_display = self.gpu_name if len(self.gpu_name) < 28 else self.gpu_name[:25] + "..."
        vram_str = f" ({self.gpu_vram:.1f}GB VRAM)" if self.gpu_vram is not None else ""
        
        self.os_label = ctk.CTkLabel(
            self.sidebar_footer, 
            text=f"OS: {os_name} | CPU: {self.cpu_cores} Cores\nCPU: {cpu_display}\nGPU: {gpu_display}{vram_str}",
            font=ctk.CTkFont(family="Segoe UI", size=10), 
            text_color=THEME["text_muted"],
            justify="left"
        )
        self.os_label.grid(row=0, column=0, sticky="w")
        
        self.clean_shader_btn = ctk.CTkButton(
            self.sidebar_footer,
            text="🧹 Clean Shader Cache",
            height=28,
            fg_color=THEME["bg_secondary"],
            hover_color=THEME["bg_secondary_hover"],
            text_color=THEME["text_main"],
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
            command=self.on_clean_shader_cache
        )
        self.clean_shader_btn.grid(row=1, column=0, padx=0, pady=(8, 8), sticky="ew")
        
        status_suffix = " (cloud)" if getattr(self.profile_manager, "cloud_sync_success", False) else " (offline)"
        self.db_label = ctk.CTkLabel(
            self.sidebar_footer, 
            text=f"Profiles: {len(self.profile_manager.profiles)} loaded{status_suffix}", 
            font=ctk.CTkFont(family="Segoe UI", size=10), 
            text_color=THEME["text_muted"]
        )
        self.db_label.grid(row=2, column=0, sticky="w")

        # Main content container
        self.main_container = ctk.CTkFrame(self, fg_color="transparent")
        self.main_container.grid(row=0, column=1, sticky="nsew", padx=15, pady=15)
        self.main_container.grid_rowconfigure(0, weight=1)
        self.main_container.grid_columnconfigure(0, weight=1)

    # View Switching
    def show_welcome_view(self):
        for widget in self.main_container.winfo_children():
            widget.destroy()
            
        welcome_frame = ctk.CTkFrame(
            self.main_container, 
            corner_radius=15, 
            fg_color=THEME["bg_card"], 
            border_width=1, 
            border_color=THEME["border"]
        )
        welcome_frame.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)
        welcome_frame.grid_columnconfigure(0, weight=1)
        welcome_frame.grid_rowconfigure(0, weight=1)
        
        inner_content = ctk.CTkFrame(welcome_frame, fg_color="transparent")
        inner_content.grid(row=0, column=0)
        
        title_label = ctk.CTkLabel(
            inner_content, 
            text="Universal Game Config Optimizer", 
            font=ctk.CTkFont(family="Segoe UI", size=28, weight="bold"),
            text_color=THEME["text_main"]
        )
        title_label.pack(pady=(10, 5))
        
        desc_label = ctk.CTkLabel(
            inner_content, 
            text="Modify graphics settings, fine-tune key bindings, and optimize engine settings safely.\n"
                 "Select a game profile from the library in the sidebar to begin scanning and editing.",
            font=ctk.CTkFont(family="Segoe UI", size=13),
            text_color=THEME["text_muted"],
            justify="center"
        )
        desc_label.pack(pady=(0, 25))
        
        info_card = ctk.CTkFrame(
            inner_content, 
            fg_color=THEME["bg_dark"], 
            border_width=1, 
            border_color=THEME["border"],
            width=500, 
            height=200
        )
        info_card.pack(padx=20, pady=10, fill="both")
        
        info_title = ctk.CTkLabel(
            info_card, 
            text="Safety & Compatibility Features", 
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            text_color=THEME["accent"]
        )
        info_title.pack(anchor="w", padx=15, pady=(15, 5))
        
        info_text = ctk.CTkLabel(
            info_card, 
            text="• Path Mapping: Automatically detects installation paths, Steam directories, and user settings folders.\n"
                 "• Comment Protection: Preserves all spacing, brackets, and original INI structure/comments on write.\n"
                 "• Automatic Rollbacks: Generates timestamped restore points before making any edits on your disk.",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color=THEME["text_muted"],
            justify="left"
        )
        info_text.pack(anchor="w", padx=15, pady=(0, 15))

    def show_game_view(self):
        for widget in self.main_container.winfo_children():
            widget.destroy()
            
        if not self.current_game:
            self.show_welcome_view()
            return
            
        game_frame = ctk.CTkFrame(self.main_container, fg_color="transparent")
        game_frame.grid(row=0, column=0, sticky="nsew")
        game_frame.grid_columnconfigure(0, weight=1)
        game_frame.grid_rowconfigure(0, weight=0)
        game_frame.grid_rowconfigure(1, weight=0)
        game_frame.grid_rowconfigure(2, weight=1)
        game_frame.grid_rowconfigure(3, weight=0)

        header_frame = ctk.CTkFrame(game_frame, fg_color="transparent")
        header_frame.grid(row=0, column=0, sticky="ew", padx=10, pady=(10, 5))
        header_frame.columnconfigure(0, weight=1)
        
        title_sub_frame = ctk.CTkFrame(header_frame, fg_color="transparent")
        title_sub_frame.grid(row=0, column=0, sticky="w")
        
        self.game_title_label = ctk.CTkLabel(
            title_sub_frame, 
            text=self.current_game["name"], 
            font=ctk.CTkFont(family="Segoe UI", size=24, weight="bold"),
            text_color=THEME["text_main"]
        )
        self.game_title_label.pack(side="left", padx=(0, 10))
        
        if self.current_game.get("steam_appid"):
            badge_frame = ctk.CTkFrame(
                title_sub_frame,
                fg_color=THEME["bg_sidebar"],
                border_width=1,
                border_color=THEME["border"],
                corner_radius=6
            )
            badge_frame.pack(side="left")
            
            appid_badge = ctk.CTkLabel(
                badge_frame, 
                text=f"Steam ID: {self.current_game['steam_appid']}",
                font=ctk.CTkFont(family="Segoe UI", size=10, weight="bold"),
                fg_color="transparent",
                text_color=THEME["accent"],
                padx=6,
                pady=2
            )
            appid_badge.pack()
            
        self.play_game_btn = ctk.CTkButton(
            title_sub_frame,
            text="▶ Play Game",
            width=100,
            height=26,
            fg_color=THEME["success"],
            hover_color=THEME["success_hover"],
            text_color="white",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.on_play_game
        )
        self.play_game_btn.pack(side="left", padx=(10, 0))
            
        file_specs = self.current_game.get("files", [])
        if len(file_specs) > 1:
            self.file_selector_label = ctk.CTkLabel(header_frame, text="Active Config File:", font=ctk.CTkFont(family="Segoe UI", size=12), text_color=THEME["text_main"])
            self.file_selector_label.grid(row=0, column=1, padx=(10, 5), sticky="e")
            
            file_labels = [f.get("label", f.get("filename")) for f in file_specs]
            if len(file_labels) <= 4:
                self.file_selector = ctk.CTkSegmentedButton(
                    header_frame, 
                    values=file_labels,
                    selected_color=THEME["accent"],
                    unselected_color=THEME["bg_sidebar"],
                    text_color=THEME["text_main"],
                    command=self.on_file_changed
                )
            else:
                self.file_selector = ctk.CTkOptionMenu(
                    header_frame,
                    values=file_labels,
                    fg_color=THEME["bg_sidebar"],
                    button_color=THEME["bg_sidebar"],
                    button_hover_color=THEME["accent_hover"],
                    text_color=THEME["text_main"],
                    command=self.on_file_changed,
                    width=250
                )
            self.file_selector.grid(row=0, column=2, sticky="e")
            self.file_selector.set(file_labels[self.current_file_idx])
        else:
            self.file_selector = None
            self.file_selector_label = None

        path_card = ctk.CTkFrame(game_frame, corner_radius=10, fg_color=THEME["bg_card"], border_width=1, border_color=THEME["border"])
        path_card.grid(row=1, column=0, sticky="ew", padx=10, pady=5)
        path_card.columnconfigure(1, weight=1)
        
        badges_sub_frame = ctk.CTkFrame(path_card, fg_color="transparent")
        badges_sub_frame.grid(row=0, column=0, padx=15, pady=(15, 5), sticky="w")
        
        self.path_badge_label = ctk.CTkLabel(
            badges_sub_frame, 
            text="PATH NOT FOUND", 
            font=ctk.CTkFont(family="Segoe UI", size=10, weight="bold"),
            fg_color=THEME["danger"], 
            text_color="white",
            corner_radius=6,
            padx=6,
            pady=2
        )
        self.path_badge_label.pack(side="left", padx=(0, 5))
        
        self.category_badge_label = ctk.CTkLabel(
            badges_sub_frame,
            text="Unverified",
            font=ctk.CTkFont(family="Segoe UI", size=10, weight="bold"),
            fg_color=THEME["border"],
            text_color=THEME["text_muted"],
            corner_radius=6,
            padx=6,
            pady=2
        )
        self.category_badge_label.pack(side="left")
        
        self.path_text_label = ctk.CTkLabel(
            path_card, 
            text="No config file loaded.", 
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color=THEME["text_muted"],
            anchor="w"
        )
        self.path_text_label.grid(row=0, column=1, padx=5, pady=(15, 5), sticky="ew")
        
        path_buttons_frame = ctk.CTkFrame(path_card, fg_color="transparent")
        path_buttons_frame.grid(row=0, column=2, padx=15, pady=(15, 5), sticky="e")
        
        self.browse_btn = ctk.CTkButton(
            path_buttons_frame, 
            text="Browse...", 
            width=80, 
            height=26,
            fg_color=THEME["bg_secondary"],
            hover_color=THEME["bg_secondary_hover"],
            text_color=THEME["text_main"],
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.on_browse_file
        )
        self.browse_btn.pack(side="left", padx=3)
        
        self.open_folder_btn = ctk.CTkButton(
            path_buttons_frame, 
            text="Open Folder", 
            width=90, 
            height=26,
            fg_color=THEME["bg_secondary"],
            hover_color=THEME["bg_secondary_hover"],
            text_color=THEME["text_main"],
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.on_open_folder
        )
        self.open_folder_btn.pack(side="left", padx=3)
        
        sep = ctk.CTkFrame(path_card, height=1, fg_color=THEME["border"])
        sep.grid(row=1, column=0, columnspan=3, sticky="ew", padx=15, pady=5)
        
        backup_frame = ctk.CTkFrame(path_card, fg_color="transparent")
        backup_frame.grid(row=2, column=0, columnspan=3, sticky="ew", padx=15, pady=(5, 15))
        backup_frame.columnconfigure(0, weight=1)
        
        self.backup_status_label = ctk.CTkLabel(
            backup_frame,
            text="Backup status: Unverified",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color=THEME["text_muted"]
        )
        self.backup_status_label.grid(row=0, column=0, sticky="w")
        
        self.backup_selector_label = ctk.CTkLabel(backup_frame, text="Select Restore Point:", font=ctk.CTkFont(family="Segoe UI", size=12), text_color=THEME["text_main"])
        self.backup_selector_label.grid(row=0, column=1, padx=(10, 5), sticky="e")
        
        self.backup_combobox = ctk.CTkComboBox(
            backup_frame,
            values=["(No backups found)"],
            width=230,
            fg_color=THEME["bg_dark"],
            border_color=THEME["border"],
            button_color=THEME["border"],
            button_hover_color=THEME["accent_hover"],
            text_color=THEME["text_main"]
        )
        self.backup_combobox.grid(row=0, column=2, padx=5, sticky="e")
        
        self.restore_btn = ctk.CTkButton(
            backup_frame,
            text="Restore Selected",
            width=120,
            height=26,
            fg_color=THEME["warning"],
            hover_color=THEME["warning_hover"],
            text_color="black",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.on_restore_backup
        )
        self.restore_btn.grid(row=0, column=3, sticky="e")

        self.view_diff_btn = ctk.CTkButton(
            backup_frame,
            text="View Diff",
            width=80,
            height=26,
            fg_color=THEME["accent"],
            hover_color=THEME["accent_hover"],
            text_color=THEME["text_main"],
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.on_view_diff
        )
        self.view_diff_btn.grid(row=0, column=4, padx=(5, 0), sticky="e")

        sep2 = ctk.CTkFrame(path_card, height=1, fg_color=THEME["border"])
        sep2.grid(row=3, column=0, columnspan=3, sticky="ew", padx=15, pady=5)
        
        explore_frame = ctk.CTkFrame(path_card, fg_color="transparent")
        explore_frame.grid(row=4, column=0, columnspan=3, sticky="ew", padx=15, pady=(5, 15))
        explore_frame.columnconfigure(1, weight=1)
        
        explore_label = ctk.CTkLabel(
            explore_frame,
            text="Game Directory Shortcuts:",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color=THEME["text_main"]
        )
        explore_label.grid(row=0, column=0, sticky="w", padx=(0, 10))
        
        btn_container = ctk.CTkFrame(explore_frame, fg_color="transparent")
        btn_container.grid(row=0, column=1, sticky="w")
        
        self.open_install_btn = ctk.CTkButton(
            btn_container,
            text="Open Install Folder",
            width=150,
            height=26,
            fg_color=THEME["bg_secondary"],
            hover_color=THEME["bg_secondary_hover"],
            text_color=THEME["text_main"],
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.on_open_install_folder
        )
        self.open_install_btn.pack(side="left", padx=5)
        
        self.open_saves_btn = ctk.CTkButton(
            btn_container,
            text="Open Saves / User Folder",
            width=180,
            height=26,
            fg_color=THEME["bg_secondary"],
            hover_color=THEME["bg_secondary_hover"],
            text_color=THEME["text_main"],
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.on_open_saves_folder
        )
        self.open_saves_btn.pack(side="left", padx=5)

        self.editor_tabview = ctk.CTkTabview(
            game_frame,
            segmented_button_selected_color=THEME["accent"],
            segmented_button_selected_hover_color=THEME["accent_hover"],
            segmented_button_unselected_color=THEME["bg_sidebar"],
            segmented_button_unselected_hover_color=THEME["bg_card"],
            text_color=THEME["text_main"]
        )
        self.editor_tabview.grid(row=2, column=0, sticky="nsew", padx=10, pady=5)
        
        self.tab_tweaks = self.editor_tabview.add("Recommended Tweaks")
        self.tab_graphics = self.editor_tabview.add("Graphics & FPS Tuning")
        self.tab_advanced = self.editor_tabview.add("Advanced Config Editor")
        
        appid = self.current_game.get("steam_appid") or self.current_game.get("appid")
        if appid:
            self.tab_steam = self.editor_tabview.add("Steam Launch Options")
        
        self.tab_tweaks.columnconfigure(0, weight=1)
        self.tab_tweaks.rowconfigure(0, weight=1)
        
        self.tab_graphics.columnconfigure(0, weight=1)
        self.tab_graphics.rowconfigure(0, weight=0)
        self.tab_graphics.rowconfigure(1, weight=1)
        
        self.tab_advanced.columnconfigure(0, weight=1)
        self.tab_advanced.rowconfigure(0, weight=0)
        self.tab_advanced.rowconfigure(1, weight=1)
        
        self.setup_tweaks_tab()
        self.setup_graphics_tab()
        self.setup_advanced_tab()
        if appid:
            self.setup_steam_tab()

        footer_frame = ctk.CTkFrame(game_frame, fg_color="transparent")
        footer_frame.grid(row=3, column=0, sticky="ew", padx=10, pady=(5, 10))
        footer_frame.columnconfigure(0, weight=1)
        
        self.status_label = ctk.CTkLabel(
            footer_frame,
            text="",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            text_color=THEME["success"]
        )
        self.status_label.grid(row=0, column=0, sticky="w")
        
        self.save_btn = ctk.CTkButton(
            footer_frame,
            text="Apply & Save Changes",
            width=200,
            height=36,
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            fg_color=THEME["success"],
            hover_color=THEME["success_hover"],
            text_color=THEME["text_main"],
            command=self.on_apply_changes
        )
        self.save_btn.grid(row=0, column=1, sticky="e")
        self.save_btn.configure(state="disabled")

        # Load active configuration file
        self.load_active_config()

        # Glow active config selector if multiple files exist
        if len(file_specs) > 1:
            self.glow_active_config_selector()

    def setup_tweaks_tab(self):
        self.tab_tweaks.rowconfigure(0, weight=0)
        self.tab_tweaks.rowconfigure(1, weight=1)
        self.tab_tweaks.columnconfigure(0, weight=1)
        
        presets_bar = ctk.CTkFrame(self.tab_tweaks, fg_color="transparent")
        presets_bar.grid(row=0, column=0, sticky="ew", padx=10, pady=(10, 5))
        presets_bar.columnconfigure(0, weight=1)
        
        lbl = ctk.CTkLabel(presets_bar, text="Apply Preset Profile:", font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"), text_color=THEME["text_main"])
        lbl.pack(side="left", padx=(0, 10))
        
        btn_perf = ctk.CTkButton(
            presets_bar, 
            text="Max Performance", 
            width=150, 
            fg_color=THEME["danger"], 
            hover_color=THEME["danger_hover"],
            text_color="white",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=lambda: self.apply_preset("Max Performance")
        )
        btn_perf.pack(side="left", padx=5)
        
        btn_bal = ctk.CTkButton(
            presets_bar, 
            text="Balanced", 
            width=120, 
            fg_color=THEME["accent"], 
            hover_color=THEME["accent_hover"],
            text_color="white",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=lambda: self.apply_preset("Balanced")
        )
        btn_bal.pack(side="left", padx=5)
        
        btn_qual = ctk.CTkButton(
            presets_bar, 
            text="Visual Quality", 
            width=140, 
            fg_color=THEME["success"], 
            hover_color=THEME["success_hover"],
            text_color="white",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=lambda: self.apply_preset("Visual Quality")
        )
        btn_qual.pack(side="left", padx=5)
 
        btn_autotune = ctk.CTkButton(
            presets_bar,
            text="Auto-Tune Specs",
            width=150,
            fg_color=THEME["warning"],
            hover_color=THEME["warning_hover"],
            text_color="black",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.apply_auto_tune
        )
        btn_autotune.pack(side="left", padx=5)
        
        self.tweaks_scroll = ctk.CTkScrollableFrame(self.tab_tweaks, fg_color="transparent")
        self.tweaks_scroll.grid(row=1, column=0, sticky="nsew", padx=5, pady=5)
        self.tweaks_scroll.columnconfigure(0, weight=1)
 
    def setup_graphics_tab(self):
        filter_bar = ctk.CTkFrame(self.tab_graphics, fg_color="transparent")
        filter_bar.grid(row=0, column=0, sticky="ew", padx=5, pady=(5, 10))
        filter_bar.columnconfigure(0, weight=1)
        
        self.graphics_category_selector = ctk.CTkSegmentedButton(
            filter_bar,
            values=["FPS & Display", "Shadows & Light", "Textures & Details", "Post-Process & AA"],
            selected_color=THEME["accent"],
            unselected_color=THEME["bg_sidebar"],
            text_color=THEME["text_main"],
            command=self.on_graphics_category_changed
        )
        self.graphics_category_selector.grid(row=0, column=0, sticky="ew")
        self.graphics_category_selector.set("FPS & Display")
        
        self.graphics_scroll = ctk.CTkScrollableFrame(self.tab_graphics, fg_color="transparent")
        self.graphics_scroll.grid(row=1, column=0, sticky="nsew", padx=5, pady=5)
        self.graphics_scroll.columnconfigure(0, weight=1)
 
    def setup_advanced_tab(self):
        filter_bar = ctk.CTkFrame(self.tab_advanced, fg_color="transparent")
        filter_bar.grid(row=0, column=0, sticky="ew", padx=5, pady=(5, 10))
        filter_bar.columnconfigure(1, weight=1)
        
        section_label = ctk.CTkLabel(filter_bar, text="Section:", font=ctk.CTkFont(family="Segoe UI", size=12), text_color=THEME["text_main"])
        section_label.grid(row=0, column=0, padx=(0, 5), sticky="w")
        
        self.section_menu = ctk.CTkOptionMenu(
            filter_bar, 
            values=["(No config loaded)"],
            fg_color=THEME["bg_sidebar"],
            button_color=THEME["bg_sidebar"],
            button_hover_color=THEME["accent_hover"],
            text_color=THEME["text_main"],
            command=self.on_section_selected
        )
        self.section_menu.grid(row=0, column=1, sticky="w")
        
        self.show_modified_var = tk.BooleanVar(value=False)
        self.show_modified_cb = ctk.CTkCheckBox(
            filter_bar,
            text="Show Modified Only",
            variable=self.show_modified_var,
            fg_color=THEME["accent"],
            hover_color=THEME["accent_hover"],
            text_color=THEME["text_main"],
            command=self.on_show_modified_toggled,
            font=ctk.CTkFont(family="Segoe UI", size=12)
        )
        self.show_modified_cb.grid(row=0, column=2, padx=10, sticky="w")
        
        search_label = ctk.CTkLabel(filter_bar, text="Filter Keys:", font=ctk.CTkFont(family="Segoe UI", size=12), text_color=THEME["text_main"])
        search_label.grid(row=0, column=3, padx=(10, 5), sticky="e")
        
        self.key_search_entry = ctk.CTkEntry(
            filter_bar, 
            placeholder_text="Search config keys...",
            fg_color=THEME["bg_dark"],
            border_color=THEME["border"],
            text_color=THEME["text_main"],
            placeholder_text_color=THEME["text_muted"],
            width=150
        )
        self.key_search_entry.grid(row=0, column=4, sticky="e")
        self.key_search_entry.bind("<KeyRelease>", self.on_key_search)
        
        self.add_key_btn = ctk.CTkButton(
            filter_bar,
            text="Add Custom Key",
            width=130,
            fg_color=THEME["bg_secondary"],
            hover_color=THEME["bg_secondary_hover"],
            text_color=THEME["text_main"],
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.on_add_key_clicked
        )
        self.add_key_btn.grid(row=0, column=5, padx=(10, 0), sticky="e")
        
        self.advanced_scroll = ctk.CTkScrollableFrame(self.tab_advanced, fg_color="transparent")
        self.advanced_scroll.grid(row=1, column=0, sticky="nsew", padx=5, pady=5)
        self.advanced_scroll.columnconfigure(0, weight=1)
 
    def setup_steam_tab(self):
        self.tab_steam.columnconfigure(0, weight=1)
        self.tab_steam.rowconfigure(0, weight=1)
        
        self.steam_scroll = ctk.CTkScrollableFrame(self.tab_steam, fg_color="transparent")
        self.steam_scroll.grid(row=0, column=0, sticky="nsew", padx=5, pady=5)
        self.steam_scroll.columnconfigure(0, weight=1)

    # Sidebar Action Logic
    def on_sidebar_mode_changed(self, mode):
        # Update label on scrollable frame
        if mode == "Presets":
            self.game_list_frame.configure(label_text="Supported Games")
        else:
            self.game_list_frame.configure(label_text="Installed Games")
        self.populate_game_list()

    def populate_game_list(self):
        for btn in self.game_buttons.values():
            btn.destroy()
        self.game_buttons.clear()
        
        mode = self.sidebar_mode.get()
        
        if mode == "Presets":
            game_names = self.profile_manager.get_game_names()
            
            row_idx = 0
            for name in game_names:
                profile = self.profile_manager.get_profile_by_name(name)
                
                if self.game_search_query:
                    appid_str = str(profile.get("steam_appid", ""))
                    if (self.game_search_query not in name.lower() and 
                        self.game_search_query not in appid_str):
                        continue
                
                is_active = self.current_game and self.current_game["id"] == profile["id"] and not self.current_game.get("is_scanned")
                fg_col = THEME["accent"] if is_active else "transparent"
                text_col = THEME["text_main"] if is_active else THEME["text_muted"]
                
                btn = ctk.CTkButton(
                    self.game_list_frame, 
                    text=name, 
                    anchor="w",
                    fg_color=fg_col,
                    text_color=text_col,
                    hover_color=THEME["bg_card"] if not is_active else None,
                    font=ctk.CTkFont(family="Segoe UI", size=12),
                    command=lambda p=profile: self.select_game(p)
                )
                btn.grid(row=row_idx, column=0, padx=5, pady=3, sticky="ew")
                self.game_buttons[profile["id"]] = btn
                row_idx += 1
                
            if row_idx == 0:
                no_games_lbl = ctk.CTkLabel(
                    self.game_list_frame, 
                    text="No games found", 
                    font=ctk.CTkFont(family="Segoe UI", size=12, slant="italic"),
                    text_color=THEME["text_muted"]
                )
                no_games_lbl.grid(row=0, column=0, padx=5, pady=10, sticky="ew")
                self.game_buttons["_none"] = no_games_lbl
                
        else:
            if self.is_scanning:
                scan_lbl = ctk.CTkLabel(
                    self.game_list_frame, 
                    text="Scanning system...\nPlease wait.", 
                    font=ctk.CTkFont(family="Segoe UI", size=12, slant="italic"),
                    text_color=THEME["text_muted"]
                )
                scan_lbl.grid(row=0, column=0, padx=5, pady=20, sticky="ew")
                self.game_buttons["_scanning"] = scan_lbl
            elif not self.scanned_games:
                scan_btn = ctk.CTkButton(
                    self.game_list_frame,
                    text="Scan PC for Games",
                    fg_color=THEME["accent"],
                    hover_color=THEME["accent_hover"],
                    text_color=THEME["text_main"],
                    font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
                    command=self.start_pc_scan
                )
                scan_btn.grid(row=0, column=0, padx=5, pady=20, sticky="ew")
                self.game_buttons["_scan_btn"] = scan_btn
            else:
                row_idx = 0
                for game in self.scanned_games:
                    name = game["name"]
                    source = game.get("source", "Unknown")
                    display_text = f"{name} ({source})"
                    
                    if self.game_search_query and self.game_search_query not in name.lower():
                        continue
                        
                    is_active = self.current_game and self.current_game["id"] == f"scanned_{name.lower().replace(' ', '_')}"
                    fg_col = THEME["accent"] if is_active else "transparent"
                    text_col = THEME["text_main"] if is_active else THEME["text_muted"]
                    
                    btn = ctk.CTkButton(
                        self.game_list_frame, 
                        text=display_text, 
                        anchor="w",
                        fg_color=fg_col,
                        text_color=text_col,
                        hover_color=THEME["bg_card"] if not is_active else None,
                        font=ctk.CTkFont(family="Segoe UI", size=12),
                        command=lambda g=game: self.select_scanned_game(g)
                    )
                    btn.grid(row=row_idx, column=0, padx=5, pady=3, sticky="ew")
                    self.game_buttons[f"scanned_{name.lower().replace(' ', '_')}"] = btn
                    row_idx += 1
                    
                if row_idx == 0:
                    no_scanned_lbl = ctk.CTkLabel(
                        self.game_list_frame, 
                        text="No scanned games found", 
                        font=ctk.CTkFont(family="Segoe UI", size=12, slant="italic"),
                        text_color=THEME["text_muted"]
                    )
                    no_scanned_lbl.grid(row=0, column=0, padx=5, pady=10, sticky="ew")
                    self.game_buttons["_none_scanned"] = no_scanned_lbl

    def select_game(self, profile):
        """Action when a game is selected from the sidebar."""
        if self.pending_changes and not self.confirm_discard_changes():
            return
            
        self.current_game = profile
        self.current_file_idx = 0
        self.pending_changes.clear()
        
        # Ensure manually tracked custom paths exists for this game
        if profile["id"] not in self.custom_paths:
            self.custom_paths[profile["id"]] = {}
            
        # Rebuild sidebar highlight
        self.populate_game_list()
        
        # Build layout and load files
        self.show_game_view()

    def select_scanned_game(self, game):
        """Action when an auto-scanned game is selected from the sidebar."""
        # Try to find a matching predefined profile from the local/cloud database
        db_profile = None
        appid = game.get("appid") or game.get("steam_appid")
        if appid:
            for p in self.profile_manager.profiles:
                if p.get("steam_appid") == appid:
                    db_profile = p
                    break
        if not db_profile:
            # Match by name (e.g. check if lowercase names match or are substrings)
            game_name_clean = game["name"].lower().replace(":", "").replace("-", "").strip()
            for p in self.profile_manager.profiles:
                db_name_clean = p["name"].lower().replace(":", "").replace("-", "").strip()
                if db_name_clean in game_name_clean or game_name_clean in db_name_clean:
                    db_profile = p
                    break

        # Clean / deduplicate config file labels dynamically
        from collections import Counter
        basenames = [os.path.basename(p) for p in game["ini_files"]]
        counts = Counter(basenames)
        
        files_spec = []
        used_labels = set()
        
        for path in game["ini_files"]:
            fname = os.path.basename(path)
            
            # Determine category dynamically to show in the dropdown/segmented list
            category = ConfigManager.categorize_config_file(path)
            
            if counts[fname] > 1:
                # Include parent directory to make it unique
                parent = os.path.basename(os.path.dirname(path))
                label = f"{fname} ({parent}) [{category}]"
            else:
                label = f"{fname} [{category}]"
                
            # Fallback if still duplicate
            if label in used_labels:
                parent = os.path.basename(os.path.dirname(path))
                grandparent = os.path.basename(os.path.dirname(os.path.dirname(path)))
                label = f"{fname} ({grandparent}/{parent}) [{category}]"
                
                idx = 2
                base_label = label
                while label in used_labels:
                    label = f"{base_label} [{idx}]"
                    idx += 1
                    
            used_labels.add(label)
            
            # If we found a matching profile, copy its recommended tweaks for this specific filename
            file_tweaks = []
            if db_profile:
                for db_file in db_profile.get("files", []):
                    if db_file.get("filename", "").lower() == fname.lower():
                        file_tweaks = db_file.get("recommended_tweaks", [])
                        break
            
            files_spec.append({
                "label": label,
                "filename": fname,
                "paths": {
                    "windows": path,
                    "linux": path,
                    "macos": path
                },
                "recommended_tweaks": file_tweaks
            })
            
        # Create a mock profile that mimics the games.json structure
        profile = {
            "id": f"scanned_{game['name'].lower().replace(' ', '_')}",
            "name": game["name"],
            "is_scanned": True,
            "steam_appid": game.get("appid") or game.get("steam_appid"),
            "appid": game.get("appid") or game.get("steam_appid"),
            "install_path": game.get("install_path"),
            "source": game.get("source"),
            "files": files_spec,
            "presets": db_profile.get("presets", {}) if db_profile else {}
        }
        self.select_game(profile)

    def start_pc_scan(self):
        """Launches the PC scanner in a background thread to prevent UI lockup."""
        if self.is_scanning:
            return
        self.is_scanning = True
        self.populate_game_list()
        
        thread = threading.Thread(target=self.run_pc_scan)
        thread.daemon = True
        thread.start()
        
    def run_pc_scan(self):
        """Background thread target to scan for games."""
        try:
            from ..core.auto_scanner import AutoScanner
            games = AutoScanner.scan_all_installed_games()
            self.after(0, lambda: self._on_scan_complete(games))
        except Exception as e:
            self.after(0, lambda: self._on_scan_complete([], error=e))
            
    def _on_scan_complete(self, games, error=None):
        """Main thread callback when scanning finishes."""
        self.is_scanning = False
        if error:
            messagebox.showerror("Scan Error", f"An error occurred during system scanning:\n\n{error}")
            self.show_status(f"Scan error: {error}", is_error=True)
        else:
            self.scanned_games = games
            self.show_status(f"Scan complete. Found {len(games)} games.", is_error=False)
            
        self.populate_game_list()

    def on_game_search(self, event):
        """Triggers when user types in the game search bar."""
        self.game_search_query = self.search_entry.get().strip().lower()
        self.populate_game_list()

    # Core Config Loader/Parser
    def get_resolved_path(self) -> str:
        """Helper to get the current config file path (resolves or uses custom path)."""
        if not self.current_game:
            return ""
            
        # Check custom manual path first
        custom_path = self.custom_paths.get(self.current_game["id"], {}).get(self.current_file_idx)
        if custom_path:
            return custom_path
            
        # Otherwise resolve using path_resolver
        file_spec = self.current_game["files"][self.current_file_idx]
        steam_appid = self.current_game.get("steam_appid")
        return resolve_game_config_path(file_spec, steam_appid)

    def load_active_config(self):
        path = self.get_resolved_path()
        self.pending_changes.clear()
        self.save_btn.configure(state="disabled")
        
        if path:
            self.path_text_label.configure(text=path, text_color=THEME["text_muted"])
            file_exists = os.path.exists(path)
            
            if file_exists:
                self.path_badge_label.configure(text="FOUND", fg_color=THEME["success"])
                
                category = ConfigManager.categorize_config_file(path)
                color_map = {
                    "Graphics & Display": THEME["accent"],
                    "Controls & Input": THEME["warning"],
                    "Gameplay & UI": THEME["success"],
                    "General Settings": THEME["border"]
                }
                badge_color = color_map.get(category, THEME["border"])
                self.category_badge_label.configure(text=category, fg_color=badge_color)
                
                self.config_data = ConfigManager.load_config_dict(path)
                self.original_config_data = {
                    sec: keys.copy() for sec, keys in self.config_data.items()
                }
                self.open_folder_btn.configure(state="normal")
            else:
                self.path_badge_label.configure(text="NOT FOUND", fg_color=THEME["danger"])
                self.category_badge_label.configure(text="Unverified", fg_color=THEME["border"])
                self.config_data.clear()
                self.original_config_data.clear()
                self.open_folder_btn.configure(state="disabled")
        else:
            self.path_badge_label.configure(text="PATH UNMAPPED", fg_color=THEME["warning"])
            self.category_badge_label.configure(text="Unverified", fg_color=THEME["border"])
            self.path_text_label.configure(text="No configuration path mapped for this platform.", text_color=THEME["warning"])
            self.config_data.clear()
            self.original_config_data.clear()
            self.open_folder_btn.configure(state="disabled")
            
        self.update_backup_status(path)
        self.update_explore_buttons()
        
        sections = sorted(list(self.config_data.keys()))
        if sections:
            self.section_menu.configure(values=sections)
            default_sec = "Display" if "Display" in sections else sections[0]
            self.section_menu.set(default_sec)
        else:
            self.section_menu.configure(values=["(No sections found)"])
            self.section_menu.set("(No sections found)")
            
        self.refresh_tweaks_view()
        self.refresh_graphics_view()
        self.refresh_advanced_view()
        self.refresh_steam_tab()

    def update_backup_status(self, path: str):
        if not path:
            if hasattr(self, "backup_status_label"):
                self.backup_status_label.configure(text="Backup status: Unverified", text_color=THEME["text_muted"])
            if hasattr(self, "backup_combobox"):
                self.backup_combobox.configure(values=["(No backups found)"])
                self.backup_combobox.set("(No backups found)")
            if hasattr(self, "restore_btn"):
                self.restore_btn.configure(state="disabled")
            if hasattr(self, "view_diff_btn"):
                self.view_diff_btn.configure(state="disabled")
            return
            
        history = ConfigManager.get_backup_history(path)
        if history:
            if hasattr(self, "backup_status_label"):
                self.backup_status_label.configure(
                    text=f"Backups available: {len(history)}", 
                    text_color=THEME["success"]
                )
            self.backup_history_list = history
            options = [h["display"] for h in history]
            if hasattr(self, "backup_combobox"):
                self.backup_combobox.configure(values=options)
                self.backup_combobox.set(options[0])
            if hasattr(self, "restore_btn"):
                self.restore_btn.configure(state="normal")
            if hasattr(self, "view_diff_btn"):
                self.view_diff_btn.configure(state="normal")
        else:
            if hasattr(self, "backup_status_label"):
                self.backup_status_label.configure(
                    text="Backup status: No backup found. (Auto-backup on apply).", 
                    text_color=THEME["text_muted"]
                )
            self.backup_history_list = []
            if hasattr(self, "backup_combobox"):
                self.backup_combobox.configure(values=["(No backups found)"])
                self.backup_combobox.set("(No backups found)")
            if hasattr(self, "restore_btn"):
                self.restore_btn.configure(state="disabled")
            if hasattr(self, "view_diff_btn"):
                self.view_diff_btn.configure(state="disabled")

    def on_file_changed(self, selected_label):
        if self.pending_changes and not self.confirm_discard_changes():
            file_specs = self.current_game.get("files", [])
            file_labels = [f.get("label", f.get("filename")) for f in file_specs]
            self.file_selector.set(file_labels[self.current_file_idx])
            return
            
        file_specs = self.current_game.get("files", [])
        for idx, spec in enumerate(file_specs):
            if spec.get("label") == selected_label or spec.get("filename") == selected_label:
                self.current_file_idx = idx
                break
                
        self.load_active_config()

    def refresh_tweaks_view(self):
        for widget in self.tweaks_scroll.winfo_children():
            widget.destroy()
        self.tweak_widgets.clear()
        
        if not self.current_game:
            return
            
        file_spec = self.current_game["files"][self.current_file_idx]
        tweaks = file_spec.get("recommended_tweaks", [])
        
        path = self.get_resolved_path()
        if not path or not os.path.exists(path):
            no_file_lbl = ctk.CTkLabel(
                self.tweaks_scroll,
                text="Please locate the config file to view recommended tweaks.",
                font=ctk.CTkFont(family="Segoe UI", size=12, slant="italic"),
                text_color=THEME["text_muted"]
            )
            no_file_lbl.grid(row=0, column=0, padx=20, pady=20, sticky="ew")
            return
            
        if not tweaks:
            no_tweaks_lbl = ctk.CTkLabel(
                self.tweaks_scroll,
                text="No recommended tweaks defined for this config file in games.json.",
                font=ctk.CTkFont(family="Segoe UI", size=12, slant="italic"),
                text_color=THEME["text_muted"]
            )
            no_tweaks_lbl.grid(row=0, column=0, padx=20, pady=20, sticky="ew")
            return
            
        row_idx = 0
        for tweak in tweaks:
            sec = tweak["section"]
            key = tweak["key"]
            rec_val = tweak["value"]
            desc = tweak["description"]
            val_type = tweak.get("type", "str")
            options = tweak.get("options")
            
            curr_val = self.config_data.get(sec, {}).get(key, "")
            
            card = ctk.CTkFrame(
                self.tweaks_scroll, 
                corner_radius=8, 
                border_width=1, 
                border_color=THEME["border"],
                fg_color=THEME["bg_card"]
            )
            card.grid(row=row_idx, column=0, padx=10, pady=5, sticky="ew")
            card.columnconfigure(0, weight=1)
            card.columnconfigure(1, weight=0)
            
            info_frame = ctk.CTkFrame(card, fg_color="transparent")
            info_frame.grid(row=0, column=0, padx=15, pady=10, sticky="w")
            
            badge_text = "Optimal"
            badge_color = THEME["success"]
            
            if curr_val == "":
                badge_text = "Not Set"
                badge_color = THEME["warning"]
            elif str(curr_val).strip().lower() != str(rec_val).strip().lower():
                badge_text = "Non-optimal"
                badge_color = THEME["danger"]
                
            badge_lbl = ctk.CTkLabel(
                info_frame, 
                text=badge_text,
                font=ctk.CTkFont(family="Segoe UI", size=9, weight="bold"),
                fg_color=badge_color,
                text_color="white",
                corner_radius=4,
                padx=5,
                pady=1
            )
            badge_lbl.pack(anchor="w", pady=(0, 2))
            
            title_lbl = ctk.CTkLabel(
                info_frame, 
                text=f"{key}   [{sec}]", 
                font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
                text_color=THEME["text_main"]
            )
            title_lbl.pack(anchor="w", pady=(0, 2))
            
            desc_lbl = ctk.CTkLabel(
                info_frame, 
                text=f"{desc}\nRecommended: {rec_val}", 
                font=ctk.CTkFont(family="Segoe UI", size=11),
                text_color=THEME["text_muted"],
                justify="left"
            )
            desc_lbl.pack(anchor="w")
            
            is_comparable = any(x in key.lower() for x in ["vsync", "presentinterval", "shadow", "blur", "ao", "occlusion", "detail", "resolution"])
            if is_comparable:
                from ..core.validator import ConfigValidator
                fl = ConfigValidator.get_friendly_label(key)
                compare_btn = ctk.CTkButton(
                    info_frame,
                    text="Visual Compare",
                    width=110,
                    height=20,
                    fg_color=THEME["bg_secondary"],
                    hover_color=THEME["bg_secondary_hover"],
                    font=ctk.CTkFont(family="Segoe UI", size=10),
                    command=lambda k=key, f_lbl=fl: self.show_comparison(k, f_lbl)
                )
                compare_btn.pack(anchor="w", pady=(5, 0))
            
            control_frame = ctk.CTkFrame(card, fg_color="transparent")
            control_frame.grid(row=0, column=1, padx=15, pady=10, sticky="e")
            
            init_val = curr_val if curr_val != "" else ""
            
            if val_type == "bool" and (options == ["0", "1"] or not options):
                switch_var = tk.StringVar(value=init_val)
                if not init_val:
                    switch_var.set("0")
                    
                switch = ctk.CTkSwitch(
                    control_frame,
                    text="Active",
                    variable=switch_var,
                    onvalue="1",
                    offvalue="0",
                    progress_color=THEME["accent"],
                    text_color=THEME["text_main"],
                    font=ctk.CTkFont(family="Segoe UI", size=12),
                    command=lambda s=sec, k=key, var=switch_var: self.on_tweak_changed(s, k, var.get())
                )
                switch.pack()
                if switch_var.get() == "1":
                    switch.select()
                else:
                    switch.deselect()
                self.tweak_widgets[(sec, key)] = (switch, switch_var)
                
            elif options:
                opt_var = tk.StringVar(value=init_val)
                if not init_val:
                    opt_var.set(options[0])
                    
                combo = ctk.CTkComboBox(
                    control_frame,
                    values=options,
                    variable=opt_var,
                    width=100,
                    fg_color=THEME["bg_dark"],
                    border_color=THEME["border"],
                    button_color=THEME["border"],
                    button_hover_color=THEME["accent_hover"],
                    text_color=THEME["text_main"],
                    command=lambda val, s=sec, k=key: self.on_tweak_changed(s, k, val)
                )
                combo.pack()
                self.tweak_widgets[(sec, key)] = (combo, opt_var)
            else:
                ent_var = tk.StringVar(value=init_val)
                entry = ctk.CTkEntry(
                    control_frame,
                    textvariable=ent_var,
                    width=120,
                    fg_color=THEME["bg_dark"],
                    border_color=THEME["border"],
                    text_color=THEME["text_main"]
                )
                entry.pack(side="left", padx=5)
                entry.bind(
                    "<KeyRelease>",
                    lambda e, s=sec, k=key, var=ent_var: self.on_tweak_changed(s, k, var.get())
                )
                self.tweak_widgets[(sec, key)] = (entry, ent_var)
                
            row_idx += 1

    def on_tweak_changed(self, section, key, val):
        """Fires when a recommended tweak widget value changes."""
        # Clean value strings
        val = str(val).strip()
        
        # Check original value
        orig_val = self.original_config_data.get(section, {}).get(key, "")
        
        # Save pending change
        if section not in self.pending_changes:
            self.pending_changes[section] = {}
            
        self.pending_changes[section][key] = val
        
        # If reverted back to original loaded value, pop it
        if str(orig_val).strip() == val:
            self.pending_changes[section].pop(key, None)
            if not self.pending_changes[section]:
                self.pending_changes.pop(section, None)
                
        # Update config_data so the UI stays synchronized across tabs
        if section not in self.config_data:
            self.config_data[section] = {}
        self.config_data[section][key] = val
        
        # Re-check save button enablement
        self.check_save_button_state()
        
        # Update advanced editor entries if they are visible
        self.refresh_advanced_view(preserve_scroll=True)

    # Graphics & FPS Tuning Rendering
    def on_graphics_category_changed(self, category):
        self.refresh_graphics_view()

    def refresh_graphics_view(self):
        for widget in self.graphics_scroll.winfo_children():
            widget.destroy()
            
        if not self.current_game:
            return
            
        path = self.get_resolved_path()
        if not path or not os.path.exists(path):
            no_file_lbl = ctk.CTkLabel(
                self.graphics_scroll,
                text="Locate configuration file to view graphics tuning.",
                font=ctk.CTkFont(family="Segoe UI", size=12, slant="italic"),
                text_color=THEME["text_muted"]
            )
            no_file_lbl.grid(row=0, column=0, padx=20, pady=20, sticky="ew")
            return
            
        active_category = self.graphics_category_selector.get()
        
        from ..core.validator import ConfigValidator
        
        matched_keys = []
        for section, keys in self.config_data.items():
            for key, val in keys.items():
                cat = ConfigValidator.classify_key(key)
                if cat == active_category:
                    matched_keys.append((section, key, val))
                    
        matched_keys.sort(key=lambda item: item[1])
        
        if not matched_keys:
            no_keys_lbl = ctk.CTkLabel(
                self.graphics_scroll,
                text=f"No settings matching '{active_category}' found in this file.",
                font=ctk.CTkFont(family="Segoe UI", size=12, slant="italic"),
                text_color=THEME["text_muted"]
            )
            no_keys_lbl.grid(row=0, column=0, padx=20, pady=20, sticky="ew")
            return
            
        row_idx = 0
        for section, key, val in matched_keys:
            orig_val = self.original_config_data.get(section, {}).get(key, "")
            is_modified = str(val).strip() != str(orig_val).strip()
            
            meta = ConfigValidator.get_key_metadata(key)
            friendly_label = meta.get("label", ConfigValidator.get_friendly_label(key))
            description = meta.get("description", f"Configuration key under [{section}]")
            
            card = ctk.CTkFrame(
                self.graphics_scroll, 
                corner_radius=8, 
                border_width=1, 
                border_color=THEME["border"] if not is_modified else THEME["warning"],
                fg_color=THEME["bg_card"]
            )
            card.grid(row=row_idx, column=0, padx=10, pady=5, sticky="ew")
            card.columnconfigure(0, weight=1)
            card.columnconfigure(1, weight=0)
            
            info_frame = ctk.CTkFrame(card, fg_color="transparent")
            info_frame.grid(row=0, column=0, padx=15, pady=10, sticky="w")
            
            title_lbl = ctk.CTkLabel(
                info_frame,
                text=f"{friendly_label}  ({key})",
                font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
                text_color=THEME["text_main"]
            )
            title_lbl.pack(anchor="w", pady=(0, 2))
            
            desc_lbl = ctk.CTkLabel(
                info_frame,
                text=f"{description}\nSection: [{section}]",
                font=ctk.CTkFont(family="Segoe UI", size=11),
                text_color=THEME["text_muted"],
                justify="left"
            )
            desc_lbl.pack(anchor="w")
            
            warning_lbl = ctk.CTkLabel(
                info_frame,
                text="",
                font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
                text_color=THEME["warning"],
                wraplength=400,
                justify="left"
            )
            warning_lbl.pack(anchor="w", pady=(2, 0))
            
            warn_msg = ConfigValidator.validate_value(key, val)
            
            hw_msg = ""
            if self.gpu_vram is not None and self.gpu_vram <= 4.0:
                is_texture_related = any(x in key.lower() for x in ["texture", "shadow", "lod", "distance"])
                if is_texture_related:
                    hw_msg = "Low GPU VRAM detected (<4GB). Lower textures/shadows recommended."
                    
            if "numhwthreads" in key.lower() or "workerthreads" in key.lower() or "thread" in key.lower():
                recommended_threads = self.cpu_cores
                if "worker" in key.lower() or "task" in key.lower():
                    recommended_threads = max(2, self.cpu_cores - 2)
                hw_msg = f"CPU cores: {self.cpu_cores}. Recommended thread count: {recommended_threads}."
                
            final_warn = warn_msg
            if hw_msg:
                final_warn = (warn_msg + "\n" + hw_msg) if warn_msg else hw_msg
                
            if final_warn:
                warning_lbl.configure(text=final_warn)
                
            is_comparable = any(x in key.lower() for x in ["vsync", "presentinterval", "shadow", "blur", "ao", "occlusion", "detail", "resolution"])
            if is_comparable:
                compare_btn = ctk.CTkButton(
                    info_frame,
                    text="Visual Compare",
                    width=110,
                    height=20,
                    fg_color=THEME["bg_secondary"],
                    hover_color=THEME["bg_secondary_hover"],
                    font=ctk.CTkFont(family="Segoe UI", size=10),
                    command=lambda k=key, f_lbl=friendly_label: self.show_comparison(k, f_lbl)
                )
                compare_btn.pack(anchor="w", pady=(5, 0))
            
            control_frame = ctk.CTkFrame(card, fg_color="transparent")
            control_frame.grid(row=0, column=1, padx=15, pady=10, sticky="e")
            
            options = meta.get("options")
            
            warn_msg = ConfigValidator.validate_value(key, val)
            if warn_msg:
                warning_lbl.configure(text=warn_msg)
            
            if options:
                opt_var = tk.StringVar(value=str(val))
                combo = ctk.CTkComboBox(
                    control_frame,
                    values=options,
                    variable=opt_var,
                    width=100,
                    fg_color=THEME["bg_dark"],
                    border_color=THEME["border"],
                    button_color=THEME["border"],
                    button_hover_color=THEME["accent_hover"],
                    text_color=THEME["text_main"],
                    command=lambda v, s=section, k=key, wl=warning_lbl: self.on_graphics_key_changed(s, k, v, wl)
                )
                combo.pack()
            else:
                ent_var = tk.StringVar(value=str(val))
                entry = ctk.CTkEntry(
                    control_frame,
                    textvariable=ent_var,
                    width=120,
                    fg_color=THEME["bg_dark"],
                    border_color=THEME["border"],
                    text_color=THEME["text_main"]
                )
                entry.pack(side="left", padx=5)
                entry.bind(
                    "<KeyRelease>",
                    lambda e, s=section, k=key, var=ent_var, wl=warning_lbl: self.on_graphics_key_changed(s, k, var.get(), wl)
                )
                
            row_idx += 1

    def on_graphics_key_changed(self, section, key, val, warning_label):
        """Fires when a graphics key entry widget value changes."""
        val = str(val).strip()
        
        # Check validation
        from ..core.validator import ConfigValidator
        warn_msg = ConfigValidator.validate_value(key, val)
        
        # Check hardware suggestions
        hw_msg = ""
        if self.gpu_vram is not None and self.gpu_vram <= 4.0:
            is_texture_related = any(x in key.lower() for x in ["texture", "shadow", "lod", "distance"])
            if is_texture_related:
                hw_msg = "⚠️ System: Low GPU VRAM detected (<4GB). Low/Medium textures are recommended."
                
        if "numhwthreads" in key.lower() or "workerthreads" in key.lower() or "thread" in key.lower():
            recommended_threads = self.cpu_cores
            if "worker" in key.lower() or "task" in key.lower():
                recommended_threads = max(2, self.cpu_cores - 2)
            hw_msg = f"⚙️ CPU Optimization: Detected {self.cpu_cores} cores. Thread recommendation: {recommended_threads}."
            
        final_warn = warn_msg
        if hw_msg:
            final_warn = (warn_msg + "\n" + hw_msg) if warn_msg else hw_msg
            
        if final_warn:
            warning_label.configure(text=final_warn)
        else:
            warning_label.configure(text="")
            
        # Update config changes
        if section not in self.pending_changes:
            self.pending_changes[section] = {}
        self.pending_changes[section][key] = val
        
        orig_val = self.original_config_data.get(section, {}).get(key, "")
        if str(orig_val).strip() == val:
            self.pending_changes[section].pop(key, None)
            if not self.pending_changes[section]:
                self.pending_changes.pop(section, None)
                
        # Sync current state
        if section not in self.config_data:
            self.config_data[section] = {}
        self.config_data[section][key] = val
        
        self.check_save_button_state()

    # Advanced Editor Rendering
    def refresh_advanced_view(self, preserve_scroll=False):
        active_sec = self.section_menu.get()
        
        for widget in self.advanced_scroll.winfo_children():
            widget.destroy()
            
        if active_sec == "(No config loaded)" or active_sec == "(No sections found)" or not active_sec:
            no_data_lbl = ctk.CTkLabel(
                self.advanced_scroll,
                text="Please select a game and section to edit keys.",
                font=ctk.CTkFont(family="Segoe UI", size=12, slant="italic"),
                text_color=THEME["text_muted"]
            )
            no_data_lbl.grid(row=0, column=0, padx=20, pady=20, sticky="ew")
            return
            
        sec_keys = self.config_data.get(active_sec, {})
        
        filtered_keys = sorted(list(sec_keys.keys()))
        if self.key_search_query:
            filtered_keys = [k for k in filtered_keys if self.key_search_query in k.lower()]
            
        if self.show_modified_var.get():
            filtered_keys = [
                k for k in filtered_keys 
                if (active_sec in self.pending_changes and k in self.pending_changes[active_sec])
                or str(sec_keys[k]).strip() != str(self.original_config_data.get(active_sec, {}).get(k, "")).strip()
            ]
            
        if not filtered_keys:
            no_keys_lbl = ctk.CTkLabel(
                self.advanced_scroll,
                text="No keys matched the filter in this section.",
                font=ctk.CTkFont(family="Segoe UI", size=12, slant="italic"),
                text_color=THEME["text_muted"]
            )
            no_keys_lbl.grid(row=0, column=0, padx=20, pady=20, sticky="ew")
            return
            
        row_idx = 0
        for key in filtered_keys:
            curr_val = sec_keys[key]
            orig_val = self.original_config_data.get(active_sec, {}).get(key, "")
            
            is_modified = str(curr_val).strip() != str(orig_val).strip()
            
            row_frame = ctk.CTkFrame(
                self.advanced_scroll, 
                fg_color="transparent" if not is_modified else THEME["bg_sidebar"]
            )
            row_frame.grid(row=row_idx, column=0, padx=5, pady=2, sticky="ew")
            row_frame.columnconfigure(0, weight=1)
            row_frame.columnconfigure(1, weight=0)
            row_frame.columnconfigure(2, weight=0)
            
            display_name = f"{key} *" if is_modified else key
            lbl_color = THEME["warning"] if is_modified else THEME["text_main"]
            lbl_weight = "bold" if is_modified else "normal"
            
            key_lbl = ctk.CTkLabel(
                row_frame, 
                text=display_name, 
                anchor="w",
                text_color=lbl_color,
                font=ctk.CTkFont(family="Segoe UI", weight=lbl_weight)
            )
            key_lbl.grid(row=0, column=0, padx=10, pady=5, sticky="w")
            
            from ..core.validator import ConfigValidator
            warn_msg = ConfigValidator.validate_value(key, curr_val)
            
            warning_lbl = ctk.CTkLabel(
                row_frame,
                text=warn_msg if warn_msg else "",
                font=ctk.CTkFont(family="Segoe UI", size=10, weight="bold"),
                text_color=THEME["warning"],
                wraplength=500,
                justify="left"
            )
            if warn_msg:
                warning_lbl.grid(row=1, column=0, columnspan=3, padx=10, pady=(0, 5), sticky="w")
            
            ent_var = tk.StringVar(value=curr_val)
            entry = ctk.CTkEntry(
                row_frame, 
                textvariable=ent_var, 
                width=220,
                fg_color=THEME["bg_dark"],
                border_color=THEME["border"],
                text_color=THEME["text_main"]
            )
            entry.grid(row=0, column=1, padx=5, pady=5, sticky="e")
            
            entry.bind(
                "<KeyRelease>",
                lambda e, s=active_sec, k=key, var=ent_var, wl=warning_lbl: self.on_advanced_key_changed(s, k, var.get(), wl)
            )
            
            revert_btn = ctk.CTkButton(
                row_frame, 
                text="Revert", 
                width=60, 
                height=22,
                fg_color=THEME["bg_secondary"],
                hover_color=THEME["bg_secondary_hover"],
                text_color=THEME["text_main"],
                font=ctk.CTkFont(family="Segoe UI", size=11),
                state="normal" if is_modified else "disabled",
                command=lambda s=active_sec, k=key, val=orig_val: self.revert_key(s, k, val)
            )
            revert_btn.grid(row=0, column=2, padx=(5, 10), pady=5, sticky="e")
            
            row_idx += 1

    def on_section_selected(self, selected_section):
        """Fires when user switches sections in advanced editor."""
        self.refresh_advanced_view()

    def on_key_search(self, event):
        """Fires when user types in advanced editor keys filter."""
        self.key_search_query = self.key_search_entry.get().strip().lower()
        self.refresh_advanced_view()

    def on_advanced_key_changed(self, section, key, val, warning_lbl):
        """Fires when an advanced editor entry widget value changes."""
        val = str(val).strip()
        orig_val = self.original_config_data.get(section, {}).get(key, "")
        
        # Update pending modifications list
        if section not in self.pending_changes:
            self.pending_changes[section] = {}
            
        self.pending_changes[section][key] = val
        
        # Pop change if reverted back to original
        if str(orig_val).strip() == val:
            self.pending_changes[section].pop(key, None)
            if not self.pending_changes[section]:
                self.pending_changes.pop(section, None)
                
        # Sync current state
        if section not in self.config_data:
            self.config_data[section] = {}
        self.config_data[section][key] = val
        
        # Real-time validation check
        from ..core.validator import ConfigValidator
        warn_msg = ConfigValidator.validate_value(key, val)
        
        # Check hardware suggestions
        hw_msg = ""
        if self.gpu_vram is not None and self.gpu_vram <= 4.0:
            is_texture_related = any(x in key.lower() for x in ["texture", "shadow", "lod", "distance"])
            if is_texture_related:
                hw_msg = "⚠️ System: Low GPU VRAM detected (<4GB). Low/Medium textures are recommended."
                
        if "numhwthreads" in key.lower() or "workerthreads" in key.lower() or "thread" in key.lower():
            recommended_threads = self.cpu_cores
            if "worker" in key.lower() or "task" in key.lower():
                recommended_threads = max(2, self.cpu_cores - 2)
            hw_msg = f"⚙️ CPU Optimization: Detected {self.cpu_cores} cores. Thread recommendation: {recommended_threads}."
            
        final_warn = warn_msg
        if hw_msg:
            final_warn = (warn_msg + "\n" + hw_msg) if warn_msg else hw_msg
            
        if final_warn:
            warning_lbl.configure(text=final_warn)
            warning_lbl.grid(row=1, column=0, columnspan=3, padx=10, pady=(0, 5), sticky="w")
        else:
            warning_lbl.configure(text="")
            warning_lbl.grid_forget()
            
        # Check save button state
        self.check_save_button_state()
        
        # Sync recommended tweaks UI if that tweak is loaded in the other tab
        # We can just refresh it or do it quietly. Re-rendering tweaks tab takes care of it.
        # But we don't want to rebuild it actively to avoid focus loss, so we do it when tab switches.

    def revert_key(self, section, key, original_val):
        """Reverts a single advanced key back to its loaded value."""
        if section in self.pending_changes:
            self.pending_changes[section].pop(key, None)
            if not self.pending_changes[section]:
                self.pending_changes.pop(section, None)
                
        self.config_data[section][key] = original_val
        self.check_save_button_state()
        self.refresh_advanced_view()

    # Browse, Open Folder & Restore Actions
    def on_browse_file(self):
        """Handles manual browsing to select the configuration file."""
        file_spec = self.current_game["files"][self.current_file_idx]
        filename = file_spec["filename"]
        
        path = filedialog.askopenfilename(
            title=f"Locate {filename} for {self.current_game['name']}",
            filetypes=[("Config Files", ("*.ini", "*.cfg", "*.txt", "*.json", filename)), ("All Files", "*.*")]
        )
        if path:
            game_id = self.current_game["id"]
            if game_id not in self.custom_paths:
                self.custom_paths[game_id] = {}
            self.custom_paths[game_id][self.current_file_idx] = os.path.normpath(path)
            self.save_user_state()
            self.load_active_config()
            self.show_status("Manual file path set successfully.", is_error=False)

    def on_open_folder(self):
        """Opens the active configuration file's container directory in the system file explorer."""
        path = self.get_resolved_path()
        if not path or not os.path.exists(path):
            self.show_status("Cannot open folder: path does not exist.", is_error=True)
            return
            
        folder = os.path.dirname(path)
        try:
            if platform.system() == "Windows":
                os.startfile(folder)
            elif platform.system() == "Darwin":
                subprocess.call(["open", folder])
            else: # Linux
                subprocess.call(["xdg-open", folder])
        except Exception as e:
            self.show_status(f"Error opening folder: {e}", is_error=True)

    def get_current_install_path(self) -> str:
        """Resolves the active game's installation directory."""
        if not self.current_game:
            return ""
        path = self.current_game.get("install_path")
        if path and os.path.exists(path):
            return path
        appid = self.current_game.get("steam_appid")
        if appid and hasattr(self, "scanned_games") and self.scanned_games:
            for g in self.scanned_games:
                if g.get("appid") == appid:
                    p = g.get("install_path")
                    if p and os.path.exists(p):
                        return p
        return ""

    def get_current_saves_path(self) -> str:
        """Locates the active game's saves or user documents directory."""
        if not self.current_game:
            return ""
        game_name = self.current_game.get("name", "")
        if not game_name:
            return ""
        import re
        from ..core.path_resolver import get_documents_path
        user_dirs = [
            os.path.join(os.path.expanduser("~"), "Saved Games"),
            os.path.join(get_documents_path(), "My Games"),
            get_documents_path(),
            os.environ.get("LOCALAPPDATA", ""),
            os.environ.get("APPDATA", ""),
            os.path.expanduser("~")
        ]
        clean_game = re.sub(r"[^\w]", "", game_name).lower()
        if not clean_game:
            return ""
        for base_dir in user_dirs:
            if not base_dir or not os.path.exists(base_dir):
                continue
            try:
                for item in os.listdir(base_dir):
                    l1_path = os.path.join(base_dir, item)
                    if os.path.isdir(l1_path):
                        clean_folder = re.sub(r"[^\w]", "", item).lower()
                        if clean_folder in ("local", "locallow", "roaming", "mygames", "documents", "savedgames"):
                            continue
                        if clean_game in clean_folder or clean_folder in clean_game:
                            return l1_path
                        try:
                            for sub_item in os.listdir(l1_path):
                                l2_path = os.path.join(l1_path, sub_item)
                                if os.path.isdir(l2_path):
                                    clean_sub = re.sub(r"[^\w]", "", sub_item).lower()
                                    if clean_game in clean_sub or clean_sub in clean_game:
                                        return l2_path
                        except Exception:
                            pass
            except Exception:
                pass
        cfg_path = self.get_resolved_path()
        if cfg_path and os.path.exists(cfg_path):
            return os.path.dirname(cfg_path)
        return ""

    def update_explore_buttons(self):
        """Updates states of the folder explore buttons based on their existence."""
        install_path = self.get_current_install_path()
        saves_path = self.get_current_saves_path()
        if install_path and os.path.exists(install_path):
            self.open_install_btn.configure(state="normal")
        else:
            self.open_install_btn.configure(state="disabled")
        if saves_path and os.path.exists(saves_path):
            self.open_saves_btn.configure(state="normal")
        else:
            self.open_saves_btn.configure(state="disabled")

    def on_open_install_folder(self):
        """Opens the game installation directory in file explorer."""
        path = self.get_current_install_path()
        if not path or not os.path.exists(path):
            self.show_status("Cannot open install folder: path does not exist.", is_error=True)
            return
        try:
            if platform.system() == "Windows":
                os.startfile(path)
            elif platform.system() == "Darwin":
                subprocess.call(["open", path])
            else:
                subprocess.call(["xdg-open", path])
            self.show_status("Opened install folder.", is_error=False)
        except Exception as e:
            self.show_status(f"Error opening install folder: {e}", is_error=True)

    def on_open_saves_folder(self):
        """Opens the game saves / user folder in file explorer."""
        path = self.get_current_saves_path()
        if not path or not os.path.exists(path):
            self.show_status("Cannot open saves folder: path does not exist.", is_error=True)
            return
        try:
            if platform.system() == "Windows":
                os.startfile(path)
            elif platform.system() == "Darwin":
                subprocess.call(["open", path])
            else:
                subprocess.call(["xdg-open", path])
            self.show_status("Opened saves / user folder.", is_error=False)
        except Exception as e:
            self.show_status(f"Error opening saves folder: {e}", is_error=True)

    def on_restore_backup(self):
        """Restores the selected backup file, overwriting active modifications."""
        path = self.get_resolved_path()
        selected_display = self.backup_combobox.get()
        
        if not path or not hasattr(self, "backup_history_list") or not self.backup_history_list:
            messagebox.showerror("Restore Failed", "No backup history is loaded.")
            return
            
        selected_item = None
        for item in self.backup_history_list:
            if item["display"] == selected_display:
                selected_item = item
                break
                
        if not selected_item:
            messagebox.showerror("Restore Failed", "Please select a valid restore point.")
            return
            
        confirm = messagebox.askyesno(
            "Confirm Restore", 
            f"Are you sure you want to restore the configuration to:\n{selected_display}?\n\n"
            "This will overwrite all active settings with the selected backup state."
        )
        
        if confirm:
            backup_path = selected_item["path"]
            success = ConfigManager.restore_backup_by_path(path, backup_path)
            if success:
                if selected_item["filename"].endswith(".bak"):
                    try:
                        os.remove(backup_path)
                    except Exception:
                        pass
                messagebox.showinfo("Backup Restored", f"Configuration file successfully restored to: {selected_display}")
                self.load_active_config()
                self.show_status("Backup restored successfully.", is_error=False)
            else:
                messagebox.showerror("Restore Error", "An error occurred while restoring the selected backup file.")
                self.show_status("Error restoring backup.", is_error=True)

    # Apply & Save Changes
    def check_save_button_state(self):
        """Enables/disables save button based on whether changes are pending."""
        if self.pending_changes:
            self.save_btn.configure(state="normal")
        else:
            self.save_btn.configure(state="disabled")

    def on_apply_changes(self):
        """Saves pending changes to the configuration file, creating a backup first."""
        path = self.get_resolved_path()
        if not path:
            messagebox.showerror("Save Failed", "Configuration file path is not mapped.")
            return
            
        if not self.pending_changes:
            return
            
        # Validate all pending changes for safety warnings
        warnings = []
        from ..core.validator import ConfigValidator
        for section, keys in self.pending_changes.items():
            for key, val in keys.items():
                warn_msg = ConfigValidator.validate_value(key, val)
                if warn_msg:
                    friendly_name = ConfigValidator.get_friendly_label(key)
                    warnings.append(f"• [{section}] {friendly_name} ({key}):\n  {warn_msg}")
                    
        if warnings:
            warn_text = "\n\n".join(warnings)
            confirm = messagebox.askyesno(
                "Unsafe Settings Detected",
                f"The following configuration warnings were found:\n\n{warn_text}\n\n"
                "Saving these values might cause instability or crash the game.\n"
                "Are you sure you want to save anyway?"
            )
            if not confirm:
                return
            
        try:
            # Apply changes via ConfigManager
            success = ConfigManager.apply_changes(path, self.pending_changes)
            if success:
                messagebox.showinfo("Changes Saved", "Configuration updates successfully saved. Original config backup created.")
                self.load_active_config() # Reload config and clear pending state
                self.show_status("Configuration saved successfully.", is_error=False)
            else:
                messagebox.showerror("Save Error", "An error occurred while writing changes to the INI file.")
                self.show_status("Error saving changes.", is_error=True)
        except Exception as e:
            messagebox.showerror("Save Error", f"Unexpected error during saving: {e}")
            self.show_status(f"Unexpected save error: {e}", is_error=True)

    # Conflict Resolution
    def confirm_discard_changes(self) -> bool:
        """Asks user if they want to discard unsaved pending changes when leaving/changing file."""
        return messagebox.askyesno(
            "Unsaved Changes", 
            "You have unsaved changes. Changing games or files will discard them.\n"
            "Do you want to continue and discard changes?"
        )

    def show_status(self, message: str, is_error: bool = False):
        """Displays a status message at the bottom of the window if it exists."""
        if hasattr(self, "status_label") and self.status_label.winfo_exists():
            color = THEME["danger"] if is_error else THEME["success"]
            self.status_label.configure(text=message, text_color=color)
            # Clear status message after 5 seconds
            self.after(5000, lambda: self.status_label.configure(text=""))
        
    def refresh_steam_tab(self):
        appid = self.current_game.get("steam_appid") or self.current_game.get("appid") if self.current_game else None
        if not appid or not hasattr(self, "steam_scroll"):
            return
            
        for widget in self.steam_scroll.winfo_children():
            widget.destroy()
            
        if not self.current_game:
            return
            
        appid = self.current_game.get("steam_appid")
        if not appid:
            lbl = ctk.CTkLabel(
                self.steam_scroll,
                text="This game profile does not have a Steam App ID and is not configured as a Steam game.",
                font=ctk.CTkFont(family="Segoe UI", size=12, slant="italic"),
                text_color=THEME["text_muted"]
            )
            lbl.pack(pady=20)
            return
            
        from ..core.path_resolver import get_steam_install_path
        steam_path = get_steam_install_path()
        if not steam_path:
            lbl = ctk.CTkLabel(
                self.steam_scroll,
                text="Steam installation not found on this computer.",
                font=ctk.CTkFont(family="Segoe UI", size=12, slant="italic"),
                text_color=THEME["text_muted"]
            )
            lbl.pack(pady=20)
            return
            
        from ..core.path_resolver import get_steam_launch_options
        options = get_steam_launch_options(appid)
        if not options:
            lbl = ctk.CTkLabel(
                self.steam_scroll,
                text="No Steam user profiles found with localconfig.vdf.",
                font=ctk.CTkFont(family="Segoe UI", size=12, slant="italic"),
                text_color=THEME["text_muted"]
            )
            lbl.pack(pady=20)
            return
            
        header_card = ctk.CTkFrame(
            self.steam_scroll, 
            corner_radius=8, 
            fg_color=THEME["bg_card"],
            border_width=1,
            border_color=THEME["border"]
        )
        header_card.pack(fill="x", padx=10, pady=10)
        
        header_title = ctk.CTkLabel(
            header_card, 
            text="Steam Launch Options", 
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            text_color=THEME["accent"]
        )
        header_title.pack(anchor="w", padx=15, pady=(10, 5))
        
        header_desc = ctk.CTkLabel(
            header_card, 
            text="Launch options let you run Steam games with customized environment variables,\n"
                 "custom arguments (e.g. -windowed), or tools like Proton Layer tweaks on Linux.\n"
                 "Edits are written directly to Steam's localconfig.vdf file.",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color=THEME["text_muted"],
            justify="left"
        )
        header_desc.pack(anchor="w", padx=15, pady=(0, 10))
        
        for config_path, current_opts in options.items():
            parts = config_path.split(os.sep)
            user_id = "Default User"
            if "userdata" in parts:
                idx = parts.index("userdata")
                if idx + 1 < len(parts):
                    user_id = f"User Profile ({parts[idx+1]})"
            
            card = ctk.CTkFrame(
                self.steam_scroll, 
                corner_radius=8, 
                border_width=1, 
                border_color=THEME["border"],
                fg_color=THEME["bg_card"]
            )
            card.pack(fill="x", padx=10, pady=5)
            
            lbl_user = ctk.CTkLabel(
                card, 
                text=user_id, 
                font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
                text_color=THEME["text_main"]
            )
            lbl_user.pack(anchor="w", padx=15, pady=(10, 2))
            
            lbl_path = ctk.CTkLabel(
                card, 
                text=config_path, 
                font=ctk.CTkFont(family="Segoe UI", size=10),
                text_color=THEME["text_muted"]
            )
            lbl_path.pack(anchor="w", padx=15, pady=(0, 5))
            
            ent_var = tk.StringVar(value=current_opts)
            entry = ctk.CTkEntry(
                card, 
                textvariable=ent_var,
                placeholder_text="No launch options set (e.g., -novid -fullscreen)",
                fg_color=THEME["bg_dark"],
                border_color=THEME["border"],
                text_color=THEME["text_main"],
                placeholder_text_color=THEME["text_muted"],
                width=550
            )
            entry.pack(fill="x", padx=15, pady=(0, 10))
            
            btn_save = ctk.CTkButton(
                card,
                text="Save Launch Options",
                width=150,
                height=26,
                fg_color=THEME["success"],
                hover_color=THEME["success_hover"],
                text_color=THEME["text_main"],
                font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
                command=lambda aid=appid, ev=ent_var, cp=config_path: self.on_save_steam_launch_options(aid, ev.get(), cp)
            )
            btn_save.pack(anchor="e", padx=15, pady=(0, 10))

    def on_save_steam_launch_options(self, appid: int, launch_opts: str, config_path: str):
        """Saves launch options directly to a specific user localconfig.vdf file."""
        from ..core.path_resolver import set_steam_launch_options_for_path
        
        confirm = messagebox.askyesno(
            "Confirm Save",
            f"Are you sure you want to write these launch options to Steam's config?\n\n"
            f"Launch Options: {launch_opts if launch_opts else '(None)'}"
        )
        if not confirm:
            return
            
        success = set_steam_launch_options_for_path(config_path, appid, launch_opts)
        if success:
            messagebox.showinfo("Success", "Steam launch options successfully saved. Please restart Steam for changes to take effect.")
            self.show_status("Steam launch options saved successfully.", is_error=False)
            self.refresh_steam_tab()
        else:
            messagebox.showerror("Error", "Failed to save Steam launch options.")
            self.show_status("Error saving Steam launch options.", is_error=True)

    def on_show_modified_toggled(self):
        """Fires when the Show Modified Only checkbox is toggled."""
        self.refresh_advanced_view()

    def on_add_key_clicked(self):
        """Opens the AddKeyDialog to let the user add a custom key/section."""
        if not self.current_game or not self.config_data:
            messagebox.showerror(
                "Add Key Failed", 
                "No config file is loaded. Please select a game first."
            )
            return
        active_sec = self.section_menu.get()
        AddKeyDialog(self, active_sec)

    def add_custom_key(self, section: str, key: str, value: str):
        """Adds a custom key/section to config_data and registers it as pending."""
        if section not in self.config_data:
            self.config_data[section] = {}
        self.config_data[section][key] = value
        
        if section not in self.pending_changes:
            self.pending_changes[section] = {}
        self.pending_changes[section][key] = value
        
        if section not in self.original_config_data:
            self.original_config_data[section] = {}
        if key not in self.original_config_data[section]:
            self.original_config_data[section][key] = ""
            
        sections = sorted(list(self.config_data.keys()))
        self.section_menu.configure(values=sections)
        self.section_menu.set(section)
        
        self.refresh_advanced_view()
        self.check_save_button_state()
        self.show_status(f"Added key [{section}] {key} = {value}.", is_error=False)

    def on_closing(self):
        """Fires when the main window is closed. Prompt if changes are pending."""
        if self.pending_changes:
            if not self.confirm_discard_changes():
                return
        self.destroy()

    def on_view_diff(self):
        """Displays a dialog showing the difference between active config and selected backup."""
        selected_display = self.backup_combobox.get()
        path = self.get_resolved_path()
        
        if not path or not hasattr(self, "backup_history_list") or not self.backup_history_list:
            messagebox.showerror("Diff Failed", "No backup history is loaded.")
            return
            
        selected_item = None
        for item in self.backup_history_list:
            if item["display"] == selected_display:
                selected_item = item
                break
                
        if not selected_item:
            messagebox.showerror("Diff Failed", "Selected backup point could not be found.")
            return
            
        backup_path = selected_item["path"]
        if not os.path.exists(backup_path):
            messagebox.showerror("Diff Failed", "The backup file no longer exists on disk.")
            return
            
        DiffDialog(self, path, backup_path, selected_display)

    def scan_shader_caches(self) -> dict:
        """Scans local shader cache directories on Windows. Returns dict with sizes and counts."""
        stats = {}
        if platform.system() != "Windows":
            return stats
            
        local_appdata = os.environ.get("LOCALAPPDATA", "")
        appdata = os.environ.get("APPDATA", "")
        
        paths = {
            "DirectX Shader Cache": os.path.join(local_appdata, "Microsoft", "D3DSCache"),
            "NVIDIA GL Cache": os.path.join(appdata, "NVIDIA", "GLCache"),
            "NVIDIA DX Cache": os.path.join(local_appdata, "NVIDIA", "DXCache"),
            "NVIDIA VK Cache": os.path.join(local_appdata, "NVIDIA", "VKCache"),
            "AMD DX Cache": os.path.join(local_appdata, "AMD", "DxcCache"),
            "AMD VK Cache": os.path.join(local_appdata, "AMD", "VkCache")
        }
        
        for name, p in paths.items():
            if os.path.exists(p):
                total_size = 0
                file_count = 0
                try:
                    for root, dirs, files in os.walk(p):
                        for f in files:
                            fp = os.path.join(root, f)
                            try:
                                total_size += os.path.getsize(fp)
                                file_count += 1
                            except OSError:
                                pass
                except Exception:
                    pass
                stats[name] = {"path": p, "size_bytes": total_size, "files": file_count}
        return stats

    def on_clean_shader_cache(self):
        """Opens the Shader Cache Cleanup utility dialog."""
        if platform.system() != "Windows":
            messagebox.showinfo("Not Supported", "Shader cache cleanup utility is currently only supported on Windows.")
            return
        stats = self.scan_shader_caches()
        if not stats:
            messagebox.showinfo("No Shader Caches Found", "No GPU/DirectX shader cache directories were found on this system.")
            return
        ShaderCacheDialog(self, stats)

    def on_play_game(self):
        """Launches the selected game via direct executable with Steamworks hooks, falling back to Steam URI."""
        if not self.current_game:
            return
            
        appid = self.current_game.get("steam_appid") or self.current_game.get("appid")
        is_windows = (platform.system() == "Windows")
        
        # 1. On non-Windows (Linux/macOS), if it is a Steam game, prioritize Steam URI launch
        # so Steam can configure compatibility runtimes (e.g., Proton).
        if not is_windows and appid:
            import webbrowser
            try:
                webbrowser.open(f"steam://run/{appid}")
                self.show_status("Launching game via Steam...", is_error=False)
                return
            except Exception:
                pass

        install_path = self.get_current_install_path()
        primary_exe = None
        
        if install_path and os.path.exists(install_path):
            exes = []
            try:
                # Recursively walk up to 3 levels deep to find executables
                install_path_len = len(install_path.split(os.sep))
                for root, dirs, files in os.walk(install_path):
                    depth = len(root.split(os.sep)) - install_path_len
                    if depth >= 3:
                        dirs.clear()  # prevent deeper scanning
                        
                    for file in files:
                        low_file = file.lower()
                        
                        # Platform-specific executable detection
                        is_candidate = False
                        if is_windows:
                            is_candidate = low_file.endswith(".exe")
                        else:
                            # On Unix, check for .sh scripts, macOS .app directories,
                            # or generic binaries with execute permissions.
                            full_path = os.path.join(root, file)
                            is_candidate = (
                                low_file.endswith((".sh", ".app")) or
                                (os.access(full_path, os.X_OK) and "." not in file and not file.startswith("."))
                            )
                            
                        if is_candidate:
                            # Filter out common utility / launcher / helper / setup files
                            if any(x in low_file for x in ("unins", "crash", "redist", "setup", "helper", "patcher", "validate", "egs", "epic")):
                                continue
                            exes.append(os.path.join(root, file))
            except Exception:
                pass
                
            if exes:
                def exe_score(exe_path):
                    name_low = os.path.basename(exe_path).lower()
                    score = 0
                    game_words = self.current_game["name"].lower().split()
                    for w in game_words:
                        if len(w) > 2 and w in name_low:
                            score += 10
                    if "launcher" in name_low or "setup" in name_low:
                        score -= 5
                    return score
                    
                exes.sort(key=exe_score, reverse=True)
                primary_exe = exes[0]

        # 2. Direct executable launch
        if primary_exe:
            exe_dir = os.path.dirname(primary_exe)
            
            # Setup environment variables for Steamworks SDK
            env = os.environ.copy()
            if appid:
                env["SteamAppId"] = str(appid)
                env["SteamAppID"] = str(appid)
                
                # Write steam_appid.txt in the executable's directory to satisfy API checks
                appid_file = os.path.join(exe_dir, "steam_appid.txt")
                try:
                    with open(appid_file, "w") as f:
                        f.write(str(appid))
                except Exception as e:
                    print(f"Warning: Could not write steam_appid.txt: {e}", file=sys.stderr)
            
            try:
                if is_windows:
                    subprocess.Popen(primary_exe, cwd=exe_dir, env=env, shell=True)
                else:
                    # On macOS, if it is a .app bundle, launch using the open command
                    if platform.system() == "Darwin" and ".app" in primary_exe:
                        app_path = primary_exe
                        while app_path and not app_path.endswith(".app"):
                            app_path = os.path.dirname(app_path)
                        if app_path:
                            subprocess.Popen(["open", app_path], env=env)
                        else:
                            subprocess.Popen([primary_exe], cwd=exe_dir, env=env)
                    else:
                        subprocess.Popen([primary_exe], cwd=exe_dir, env=env)
                        
                self.show_status(f"Launching {os.path.basename(primary_exe)} directly...", is_error=False)
                return
            except Exception as e:
                print(f"Error launching executable directly: {e}. Trying fallback...", file=sys.stderr)
                
        # 3. Fallback: Launch via Steam URI scheme if it is a Steam app
        if appid:
            import webbrowser
            try:
                webbrowser.open(f"steam://run/{appid}")
                self.show_status("Launching game via Steam URI...", is_error=False)
                return
            except Exception as e:
                pass
                
        messagebox.showerror(
            "Launch Failed", 
            "Could not launch the game. No game executable could be resolved on disk, and no Steam App ID is available."
        )

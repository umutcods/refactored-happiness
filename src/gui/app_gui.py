import os
import sys
import platform
import subprocess
import tkinter as tk
from tkinter import messagebox, filedialog
import customtkinter as ctk
import threading

from ..core.profile_manager import ProfileManager
from ..core.config_manager import ConfigManager
from ..core.path_resolver import resolve_game_config_path

# Set appearance and default color theme
ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")

class GameConfigApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        
        self.title("Universal Game Config Scanner & Optimizer")
        self.geometry("1150x750")
        self.minsize(1000, 650)
        
        # Core managers
        self.profile_manager = ProfileManager()
        
        # State variables
        self.current_game = None
        self.current_file_idx = 0
        self.config_data = {}          # Loaded config data: {section: {key: value}}
        self.original_config_data = {} # Pristine state at load: {section: {key: value}}
        self.pending_changes = {}      # Modified unsaved changes: {section: {key: value}}
        self.custom_paths = {}         # User manually selected paths: {game_id: {file_index: path}}
        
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

    def setup_layout(self):
        # Configure grid layout (1 row, 2 columns)
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=0) # Sidebar
        self.grid_columnconfigure(1, weight=1) # Main area
        
        # =====================================================================
        # SIDEBAR
        # =====================================================================
        self.sidebar_frame = ctk.CTkFrame(self, width=280, corner_radius=0)
        self.sidebar_frame.grid(row=0, column=0, sticky="nsew", padx=0, pady=0)
        self.sidebar_frame.grid_rowconfigure(3, weight=1) # Scrollable game list gets expansion (row 3)
        
        # Logo / Title
        self.logo_label = ctk.CTkLabel(
            self.sidebar_frame, 
            text="🎮 Config Optimizer", 
            font=ctk.CTkFont(size=20, weight="bold")
        )
        self.logo_label.grid(row=0, column=0, padx=20, pady=(20, 10), sticky="w")
        
        # Sidebar Mode Switcher
        self.sidebar_mode = ctk.CTkSegmentedButton(
            self.sidebar_frame,
            values=["Presets", "Auto-Scan"],
            command=self.on_sidebar_mode_changed
        )
        self.sidebar_mode.grid(row=1, column=0, padx=15, pady=(0, 10), sticky="ew")
        self.sidebar_mode.set("Presets")
        
        # Search Entry
        self.search_entry = ctk.CTkEntry(
            self.sidebar_frame, 
            placeholder_text="Search games..."
        )
        self.search_entry.grid(row=2, column=0, padx=15, pady=(0, 15), sticky="ew")
        self.search_entry.bind("<KeyRelease>", self.on_game_search)
        
        # Scrollable Game List Frame
        self.game_list_frame = ctk.CTkScrollableFrame(self.sidebar_frame, label_text="Supported Games")
        self.game_list_frame.grid(row=3, column=0, padx=10, pady=(0, 10), sticky="nsew")
        self.game_list_frame.columnconfigure(0, weight=1)
        
        # Sidebar Footer (System status)
        self.sidebar_footer = ctk.CTkFrame(self.sidebar_frame, fg_color="transparent")
        self.sidebar_footer.grid(row=4, column=0, padx=15, pady=10, sticky="ew")
        
        os_name = platform.system()
        os_release = platform.release()
        self.os_label = ctk.CTkLabel(
            self.sidebar_footer, 
            text=f"System: {os_name} {os_release}", 
            font=ctk.CTkFont(size=11), 
            text_color="gray"
        )
        self.os_label.grid(row=0, column=0, sticky="w")
        
        self.db_label = ctk.CTkLabel(
            self.sidebar_footer, 
            text=f"Profiles: {len(self.profile_manager.profiles)} loaded", 
            font=ctk.CTkFont(size=11), 
            text_color="gray"
        )
        self.db_label.grid(row=1, column=0, sticky="w")

        # =====================================================================
        # MAIN CONTENT PANEL
        # =====================================================================
        self.main_container = ctk.CTkFrame(self, fg_color="transparent")
        self.main_container.grid(row=0, column=1, sticky="nsew", padx=15, pady=15)
        self.main_container.grid_rowconfigure(0, weight=1)
        self.main_container.grid_columnconfigure(0, weight=1)

    # =========================================================================
    # VIEW SWITCHING
    # =========================================================================
    def show_welcome_view(self):
        """Displays the splash/welcome screen when no game is selected."""
        # Clear main container
        for widget in self.main_container.winfo_children():
            widget.destroy()
            
        welcome_frame = ctk.CTkFrame(self.main_container, corner_radius=15)
        welcome_frame.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)
        welcome_frame.grid_columnconfigure(0, weight=1)
        welcome_frame.grid_rowconfigure(0, weight=1)
        
        inner_content = ctk.CTkFrame(welcome_frame, fg_color="transparent")
        inner_content.grid(row=0, column=0)
        
        logo_label = ctk.CTkLabel(
            inner_content, 
            text="🕹️", 
            font=ctk.CTkFont(size=72)
        )
        logo_label.pack(pady=10)
        
        title_label = ctk.CTkLabel(
            inner_content, 
            text="Universal Game Config Scanner", 
            font=ctk.CTkFont(size=28, weight="bold")
        )
        title_label.pack(pady=10)
        
        desc_label = ctk.CTkLabel(
            inner_content, 
            text="Scan, edit, and optimize your game configuration (.ini) files safely.\n"
                 "Select a game from the left sidebar to automatically search and edit its settings.",
            font=ctk.CTkFont(size=14),
            text_color="gray",
            justify="center"
        )
        desc_label.pack(pady=(0, 20))
        
        # Info Box (card style)
        info_card = ctk.CTkFrame(inner_content, fg_color=("#E5E5E5", "#2B2B2B"), width=500, height=200)
        info_card.pack(padx=20, pady=10, fill="both")
        
        info_title = ctk.CTkLabel(
            info_card, 
            text="🛡️ Safe Operations Standard", 
            font=ctk.CTkFont(size=14, weight="bold")
        )
        info_title.pack(anchor="w", padx=15, pady=(15, 5))
        
        info_text = ctk.CTkLabel(
            info_card, 
            text="• Environment variables are resolved automatically across operating systems.\n"
                 "• Linux compatibility checks detect Proton steam compatdata prefixes dynamically.\n"
                 "• Original comments, whitespaces, and structures are fully preserved.\n"
                 "• Backups (.bak) are automatically taken before any saving occurs.",
            font=ctk.CTkFont(size=12),
            justify="left"
        )
        info_text.pack(anchor="w", padx=15, pady=(0, 15))

    def show_game_view(self):
        """Builds the main game editing interface."""
        # Clear main container
        for widget in self.main_container.winfo_children():
            widget.destroy()
            
        if not self.current_game:
            self.show_welcome_view()
            return
            
        game_frame = ctk.CTkFrame(self.main_container, fg_color="transparent")
        game_frame.grid(row=0, column=0, sticky="nsew")
        game_frame.grid_columnconfigure(0, weight=1)
        game_frame.grid_rowconfigure(0, weight=0) # Title header
        game_frame.grid_rowconfigure(1, weight=0) # Path and Backup card
        game_frame.grid_rowconfigure(2, weight=1) # Tabs (Editor)
        game_frame.grid_rowconfigure(3, weight=0) # Action buttons footer

        # 1. HEADER (Title & File selector)
        header_frame = ctk.CTkFrame(game_frame, fg_color="transparent")
        header_frame.grid(row=0, column=0, sticky="ew", padx=10, pady=(10, 5))
        header_frame.columnconfigure(0, weight=1)
        
        # Title & Badges
        title_sub_frame = ctk.CTkFrame(header_frame, fg_color="transparent")
        title_sub_frame.grid(row=0, column=0, sticky="w")
        
        self.game_title_label = ctk.CTkLabel(
            title_sub_frame, 
            text=self.current_game["name"], 
            font=ctk.CTkFont(size=24, weight="bold")
        )
        self.game_title_label.pack(side="left", padx=(0, 10))
        
        if self.current_game.get("steam_appid"):
            appid_badge = ctk.CTkLabel(
                title_sub_frame, 
                text=f"Steam ID: {self.current_game['steam_appid']}",
                font=ctk.CTkFont(size=10, weight="bold"),
                fg_color="#1F538D",
                text_color="white",
                corner_radius=6,
                padx=6,
                pady=2
            )
            appid_badge.pack(side="left")
            
        # File selector (if game has multiple config files)
        file_specs = self.current_game.get("files", [])
        if len(file_specs) > 1:
            file_selector_label = ctk.CTkLabel(header_frame, text="Active Config File:")
            file_selector_label.grid(row=0, column=1, padx=(10, 5), sticky="e")
            
            file_labels = [f.get("label", f.get("filename")) for f in file_specs]
            if len(file_labels) <= 4:
                self.file_selector = ctk.CTkSegmentedButton(
                    header_frame, 
                    values=file_labels,
                    command=self.on_file_changed
                )
            else:
                self.file_selector = ctk.CTkOptionMenu(
                    header_frame,
                    values=file_labels,
                    command=self.on_file_changed,
                    width=250
                )
            self.file_selector.grid(row=0, column=2, sticky="e")
            self.file_selector.set(file_labels[self.current_file_idx])
        else:
            self.file_selector = None

        # 2. PATH AND BACKUP CONTROL CARD
        path_card = ctk.CTkFrame(game_frame, corner_radius=10)
        path_card.grid(row=1, column=0, sticky="ew", padx=10, pady=5)
        path_card.columnconfigure(1, weight=1)
        
        # Path Label & Status Badge
        self.path_badge_label = ctk.CTkLabel(
            path_card, 
            text="PATH NOT FOUND", 
            font=ctk.CTkFont(size=10, weight="bold"),
            fg_color="#D32F2F", 
            text_color="white",
            corner_radius=6,
            padx=6,
            pady=2
        )
        self.path_badge_label.grid(row=0, column=0, padx=15, pady=(15, 5), sticky="w")
        
        self.path_text_label = ctk.CTkLabel(
            path_card, 
            text="No config file loaded.", 
            font=ctk.CTkFont(size=12),
            text_color="gray",
            anchor="w"
        )
        self.path_text_label.grid(row=0, column=1, padx=5, pady=(15, 5), sticky="ew")
        
        # Path control buttons
        path_buttons_frame = ctk.CTkFrame(path_card, fg_color="transparent")
        path_buttons_frame.grid(row=0, column=2, padx=15, pady=(15, 5), sticky="e")
        
        self.browse_btn = ctk.CTkButton(
            path_buttons_frame, 
            text="Browse...", 
            width=80, 
            height=26,
            command=self.on_browse_file
        )
        self.browse_btn.pack(side="left", padx=3)
        
        self.open_folder_btn = ctk.CTkButton(
            path_buttons_frame, 
            text="Open Folder", 
            width=90, 
            height=26,
            fg_color="gray30",
            hover_color="gray40",
            command=self.on_open_folder
        )
        self.open_folder_btn.pack(side="left", padx=3)
        
        # Separator line
        sep = ctk.CTkFrame(path_card, height=1, fg_color="gray25")
        sep.grid(row=1, column=0, columnspan=3, sticky="ew", padx=15, pady=5)
        
        # Backup controls
        backup_frame = ctk.CTkFrame(path_card, fg_color="transparent")
        backup_frame.grid(row=2, column=0, columnspan=3, sticky="ew", padx=15, pady=(5, 15))
        backup_frame.columnconfigure(1, weight=1)
        
        self.backup_status_label = ctk.CTkLabel(
            backup_frame,
            text="Backup status: Unverified",
            font=ctk.CTkFont(size=12),
            text_color="gray"
        )
        self.backup_status_label.grid(row=0, column=0, sticky="w")
        
        self.restore_btn = ctk.CTkButton(
            backup_frame,
            text="Restore Backup",
            width=120,
            height=26,
            fg_color="#E65100", # Warm orange for restoration warning/importance
            hover_color="#F57C00",
            command=self.on_restore_backup
        )
        self.restore_btn.grid(row=0, column=2, sticky="e")

        # Separator line 2
        sep2 = ctk.CTkFrame(path_card, height=1, fg_color="gray25")
        sep2.grid(row=3, column=0, columnspan=3, sticky="ew", padx=15, pady=5)
        
        # Explore directories
        explore_frame = ctk.CTkFrame(path_card, fg_color="transparent")
        explore_frame.grid(row=4, column=0, columnspan=3, sticky="ew", padx=15, pady=(5, 15))
        explore_frame.columnconfigure(1, weight=1)
        
        explore_label = ctk.CTkLabel(
            explore_frame,
            text="Game Directory Shortcuts:",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=("black", "gray80")
        )
        explore_label.grid(row=0, column=0, sticky="w", padx=(0, 10))
        
        btn_container = ctk.CTkFrame(explore_frame, fg_color="transparent")
        btn_container.grid(row=0, column=1, sticky="w")
        
        self.open_install_btn = ctk.CTkButton(
            btn_container,
            text="Open Install Folder",
            width=150,
            height=26,
            fg_color="gray30",
            hover_color="gray40",
            command=self.on_open_install_folder
        )
        self.open_install_btn.pack(side="left", padx=5)
        
        self.open_saves_btn = ctk.CTkButton(
            btn_container,
            text="Open Saves / User Folder",
            width=180,
            height=26,
            fg_color="gray30",
            hover_color="gray40",
            command=self.on_open_saves_folder
        )
        self.open_saves_btn.pack(side="left", padx=5)

        # 3. EDITOR TABS (TWEAKS VS GRAPHICS VS ADVANCED)
        self.editor_tabview = ctk.CTkTabview(game_frame)
        self.editor_tabview.grid(row=2, column=0, sticky="nsew", padx=10, pady=5)
        
        self.tab_tweaks = self.editor_tabview.add("Recommended Tweaks")
        self.tab_graphics = self.editor_tabview.add("Graphics & FPS Tuning")
        self.tab_advanced = self.editor_tabview.add("Advanced Config Editor")
        
        self.tab_tweaks.columnconfigure(0, weight=1)
        self.tab_tweaks.rowconfigure(0, weight=1)
        
        self.tab_graphics.columnconfigure(0, weight=1)
        self.tab_graphics.rowconfigure(0, weight=0) # Category bar
        self.tab_graphics.rowconfigure(1, weight=1) # Scrollable area
        
        self.tab_advanced.columnconfigure(0, weight=1)
        self.tab_advanced.rowconfigure(0, weight=0) # Filter bar
        self.tab_advanced.rowconfigure(1, weight=1) # Scrollable area
        
        self.setup_tweaks_tab()
        self.setup_graphics_tab()
        self.setup_advanced_tab()

        # 4. FOOTER (Status message and Save changes)
        footer_frame = ctk.CTkFrame(game_frame, fg_color="transparent")
        footer_frame.grid(row=3, column=0, sticky="ew", padx=10, pady=(5, 10))
        footer_frame.columnconfigure(0, weight=1)
        
        self.status_label = ctk.CTkLabel(
            footer_frame,
            text="",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#4CAF50" # Green for success
        )
        self.status_label.grid(row=0, column=0, sticky="w")
        
        self.save_btn = ctk.CTkButton(
            footer_frame,
            text="Apply & Save Changes",
            width=200,
            height=36,
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="#2E7D32", # Forest green for affirmative action
            hover_color="#388E3C",
            command=self.on_apply_changes
        )
        self.save_btn.grid(row=0, column=1, sticky="e")
        self.save_btn.configure(state="disabled") # Disable until changes exist

        # Load active configuration file
        self.load_active_config()

    def setup_tweaks_tab(self):
        """Sets up the scrollable layout for recommended tweaks."""
        self.tweaks_scroll = ctk.CTkScrollableFrame(self.tab_tweaks)
        self.tweaks_scroll.grid(row=0, column=0, sticky="nsew", padx=5, pady=5)
        self.tweaks_scroll.columnconfigure(0, weight=1)

    def setup_graphics_tab(self):
        """Sets up the layout for the Graphics & FPS Tuning tab."""
        # Top category selector
        filter_bar = ctk.CTkFrame(self.tab_graphics, fg_color="transparent")
        filter_bar.grid(row=0, column=0, sticky="ew", padx=5, pady=(5, 10))
        filter_bar.columnconfigure(0, weight=1)
        
        self.graphics_category_selector = ctk.CTkSegmentedButton(
            filter_bar,
            values=["FPS & Display", "Shadows & Light", "Textures & Details", "Post-Process & AA"],
            command=self.on_graphics_category_changed
        )
        self.graphics_category_selector.grid(row=0, column=0, sticky="ew")
        self.graphics_category_selector.set("FPS & Display")
        
        # Scrollable area
        self.graphics_scroll = ctk.CTkScrollableFrame(self.tab_graphics)
        self.graphics_scroll.grid(row=1, column=0, sticky="nsew", padx=5, pady=5)
        self.graphics_scroll.columnconfigure(0, weight=1)

    def setup_advanced_tab(self):
        """Sets up the interactive search and section filtering for advanced INI keys."""
        # Top filter bar
        filter_bar = ctk.CTkFrame(self.tab_advanced, fg_color="transparent")
        filter_bar.grid(row=0, column=0, sticky="ew", padx=5, pady=(5, 10))
        filter_bar.columnconfigure(1, weight=1)
        
        # Section OptionMenu
        section_label = ctk.CTkLabel(filter_bar, text="Section:")
        section_label.grid(row=0, column=0, padx=(0, 5), sticky="w")
        
        self.section_menu = ctk.CTkOptionMenu(
            filter_bar, 
            values=["(No config loaded)"],
            command=self.on_section_selected
        )
        self.section_menu.grid(row=0, column=1, sticky="w")
        
        # Key Search Entry
        search_label = ctk.CTkLabel(filter_bar, text="Filter Keys:")
        search_label.grid(row=0, column=2, padx=(20, 5), sticky="e")
        
        self.key_search_entry = ctk.CTkEntry(
            filter_bar, 
            placeholder_text="Search config keys...",
            width=200
        )
        self.key_search_entry.grid(row=0, column=3, sticky="e")
        self.key_search_entry.bind("<KeyRelease>", self.on_key_search)
        
        # Scrollable Key list
        self.advanced_scroll = ctk.CTkScrollableFrame(self.tab_advanced)
        self.advanced_scroll.grid(row=1, column=0, sticky="nsew", padx=5, pady=5)
        self.advanced_scroll.columnconfigure(0, weight=1)

    # =========================================================================
    # SIDEBAR ACTION LOGIC
    # =========================================================================
    def on_sidebar_mode_changed(self, mode):
        # Update label on scrollable frame
        if mode == "Presets":
            self.game_list_frame.configure(label_text="Supported Games")
        else:
            self.game_list_frame.configure(label_text="Installed Games")
        self.populate_game_list()

    def populate_game_list(self):
        """Populates the left sidebar game list based on the search query."""
        # Clean current buttons
        for btn in self.game_buttons.values():
            btn.destroy()
        self.game_buttons.clear()
        
        mode = self.sidebar_mode.get()
        
        if mode == "Presets":
            game_names = self.profile_manager.get_game_names()
            
            row_idx = 0
            for name in game_names:
                profile = self.profile_manager.get_profile_by_name(name)
                
                # Filter if search query matches game name or steam appid
                if self.game_search_query:
                    appid_str = str(profile.get("steam_appid", ""))
                    if (self.game_search_query not in name.lower() and 
                        self.game_search_query not in appid_str):
                        continue
                
                # Select button theme based on whether it is active
                is_active = self.current_game and self.current_game["id"] == profile["id"] and not self.current_game.get("is_scanned")
                fg_col = ("#3B8ED0", "#1F538D") if is_active else "transparent"
                text_col = "white" if is_active else ("black", "white")
                
                btn = ctk.CTkButton(
                    self.game_list_frame, 
                    text=name, 
                    anchor="w",
                    fg_color=fg_col,
                    text_color=text_col,
                    hover_color=("gray85", "gray25") if not is_active else None,
                    command=lambda p=profile: self.select_game(p)
                )
                btn.grid(row=row_idx, column=0, padx=5, pady=3, sticky="ew")
                self.game_buttons[profile["id"]] = btn
                row_idx += 1
                
            if row_idx == 0:
                no_games_lbl = ctk.CTkLabel(
                    self.game_list_frame, 
                    text="No games found", 
                    font=ctk.CTkFont(slant="italic"),
                    text_color="gray"
                )
                no_games_lbl.grid(row=0, column=0, padx=5, pady=10, sticky="ew")
                self.game_buttons["_none"] = no_games_lbl
                
        else: # Auto-Scan mode
            if self.is_scanning:
                scan_lbl = ctk.CTkLabel(
                    self.game_list_frame, 
                    text="Scanning system...\nPlease wait.", 
                    font=ctk.CTkFont(slant="italic"),
                    text_color="gray"
                )
                scan_lbl.grid(row=0, column=0, padx=5, pady=20, sticky="ew")
                self.game_buttons["_scanning"] = scan_lbl
            elif not self.scanned_games:
                scan_btn = ctk.CTkButton(
                    self.game_list_frame,
                    text="Scan PC for Games",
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
                    
                    # Filter
                    if self.game_search_query and self.game_search_query not in name.lower():
                        continue
                        
                    is_active = self.current_game and self.current_game["id"] == f"scanned_{name.lower().replace(' ', '_')}"
                    fg_col = ("#3B8ED0", "#1F538D") if is_active else "transparent"
                    text_col = "white" if is_active else ("black", "white")
                    
                    btn = ctk.CTkButton(
                        self.game_list_frame, 
                        text=display_text, 
                        anchor="w",
                        fg_color=fg_col,
                        text_color=text_col,
                        hover_color=("gray85", "gray25") if not is_active else None,
                        command=lambda g=game: self.select_scanned_game(g)
                    )
                    btn.grid(row=row_idx, column=0, padx=5, pady=3, sticky="ew")
                    self.game_buttons[f"scanned_{name.lower().replace(' ', '_')}"] = btn
                    row_idx += 1
                    
                if row_idx == 0:
                    no_scanned_lbl = ctk.CTkLabel(
                        self.game_list_frame, 
                        text="No scanned games found", 
                        font=ctk.CTkFont(slant="italic"),
                        text_color="gray"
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
        # Clean / deduplicate config file labels dynamically
        from collections import Counter
        basenames = [os.path.basename(p) for p in game["ini_files"]]
        counts = Counter(basenames)
        
        files_spec = []
        used_labels = set()
        
        for path in game["ini_files"]:
            fname = os.path.basename(path)
            if counts[fname] > 1:
                # Include parent directory to make it unique
                parent = os.path.basename(os.path.dirname(path))
                label = f"{fname} ({parent})"
            else:
                label = fname
                
            # Fallback if still duplicate
            if label in used_labels:
                parent = os.path.basename(os.path.dirname(path))
                grandparent = os.path.basename(os.path.dirname(os.path.dirname(path)))
                label = f"{fname} ({grandparent}/{parent})"
                
                idx = 2
                base_label = label
                while label in used_labels:
                    label = f"{base_label} [{idx}]"
                    idx += 1
                    
            used_labels.add(label)
            
            files_spec.append({
                "label": label,
                "filename": fname,
                "paths": {
                    "windows": path,
                    "linux": path,
                    "macos": path
                },
                "recommended_tweaks": []
            })
            
        # Create a mock profile that mimics the games.json structure
        profile = {
            "id": f"scanned_{game['name'].lower().replace(' ', '_')}",
            "name": game["name"],
            "is_scanned": True,
            "files": files_spec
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

    # =========================================================================
    # CORE CONFIG LOAD/PARSE
    # =========================================================================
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
        """Loads and parses the active config file, updating the UI elements."""
        path = self.get_resolved_path()
        self.pending_changes.clear()
        self.save_btn.configure(state="disabled")
        
        # Update path display
        if path:
            self.path_text_label.configure(text=path, text_color=("black", "gray80"))
            file_exists = os.path.exists(path)
            
            if file_exists:
                self.path_badge_label.configure(text="FOUND", fg_color="#2E7D32")
                # Parse config
                self.config_data = ConfigManager.load_config_dict(path)
                # Backup of pristine loaded state
                self.original_config_data = {
                    sec: keys.copy() for sec, keys in self.config_data.items()
                }
                self.open_folder_btn.configure(state="normal")
            else:
                self.path_badge_label.configure(text="NOT FOUND", fg_color="#D32F2F")
                self.config_data.clear()
                self.original_config_data.clear()
                self.open_folder_btn.configure(state="disabled")
        else:
            self.path_badge_label.configure(text="PATH UNMAPPED", fg_color="#E65100")
            self.path_text_label.configure(text="No configuration path mapped for this platform.", text_color="orange")
            self.config_data.clear()
            self.original_config_data.clear()
            self.open_folder_btn.configure(state="disabled")
            
        # Update backup status
        self.update_backup_status(path)
        
        # Update explore buttons
        self.update_explore_buttons()
        
        # Populate Section dropdown
        sections = sorted(list(self.config_data.keys()))
        if sections:
            self.section_menu.configure(values=sections)
            # Default to first section or 'Display' if available
            default_sec = "Display" if "Display" in sections else sections[0]
            self.section_menu.set(default_sec)
        else:
            self.section_menu.configure(values=["(No sections found)"])
            self.section_menu.set("(No sections found)")
            
        # Refresh tabs
        self.refresh_tweaks_view()
        self.refresh_graphics_view()
        self.refresh_advanced_view()

    def update_backup_status(self, path: str):
        """Updates the backup status label and enables/disables the Restore button."""
        if path and ConfigManager.backup_exists(path):
            self.backup_status_label.configure(
                text="Backup status: Original backup (.bak) exists.", 
                text_color="#4CAF50"
            )
            self.restore_btn.configure(state="normal")
        else:
            self.backup_status_label.configure(
                text="Backup status: No backup found. (A backup will be created on apply).", 
                text_color="gray"
            )
            self.restore_btn.configure(state="disabled")

    def on_file_changed(self, selected_label):
        """Triggered when the segmented button switches configuration files."""
        if self.pending_changes and not self.confirm_discard_changes():
            # Reset segmented button selection
            file_specs = self.current_game.get("files", [])
            file_labels = [f.get("label", f.get("filename")) for f in file_specs]
            self.file_selector.set(file_labels[self.current_file_idx])
            return
            
        # Find index of selected label
        file_specs = self.current_game.get("files", [])
        for idx, spec in enumerate(file_specs):
            if spec.get("label") == selected_label or spec.get("filename") == selected_label:
                self.current_file_idx = idx
                break
                
        self.load_active_config()

    # =========================================================================
    # RECOMMENDED TWEAKS RENDERING
    # =========================================================================
    def refresh_tweaks_view(self):
        """Renders the Recommended Tweaks view using cards."""
        # Clean current widgets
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
                font=ctk.CTkFont(slant="italic"),
                text_color="gray"
            )
            no_file_lbl.grid(row=0, column=0, padx=20, pady=20, sticky="ew")
            return
            
        if not tweaks:
            no_tweaks_lbl = ctk.CTkLabel(
                self.tweaks_scroll,
                text="No recommended tweaks defined for this config file in games.json.",
                font=ctk.CTkFont(slant="italic"),
                text_color="gray"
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
            
            # Read current active value (fallback to recommended value if not present)
            curr_val = self.config_data.get(sec, {}).get(key, "")
            
            # Build Card Frame
            card = ctk.CTkFrame(self.tweaks_scroll, corner_radius=8, border_width=1, border_color="gray25")
            card.grid(row=row_idx, column=0, padx=10, pady=5, sticky="ew")
            card.columnconfigure(0, weight=1)
            card.columnconfigure(1, weight=0)
            
            # Left Card Info: Title & Description
            info_frame = ctk.CTkFrame(card, fg_color="transparent")
            info_frame.grid(row=0, column=0, padx=15, pady=10, sticky="w")
            
            # Badge showing current state (Optimal vs Custom vs Missing)
            badge_text = "Optimal"
            badge_color = "#2E7D32"
            
            if curr_val == "":
                badge_text = "Not Set"
                badge_color = "#E65100"
            elif str(curr_val).strip().lower() != str(rec_val).strip().lower():
                badge_text = "Non-optimal"
                badge_color = "#D32F2F"
                
            badge_lbl = ctk.CTkLabel(
                info_frame, 
                text=badge_text,
                font=ctk.CTkFont(size=9, weight="bold"),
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
                font=ctk.CTkFont(size=14, weight="bold")
            )
            title_lbl.pack(anchor="w", pady=(0, 2))
            
            desc_lbl = ctk.CTkLabel(
                info_frame, 
                text=f"{desc}\nRecommended: {rec_val}", 
                font=ctk.CTkFont(size=11),
                text_color="gray",
                justify="left"
            )
            desc_lbl.pack(anchor="w")
            
            # Right Card Control: Widget
            control_frame = ctk.CTkFrame(card, fg_color="transparent")
            control_frame.grid(row=0, column=1, padx=15, pady=10, sticky="e")
            
            # Create control based on type
            # Initialize with current active value or empty if missing
            init_val = curr_val if curr_val != "" else ""
            
            if val_type == "bool" and (options == ["0", "1"] or not options):
                # Switch control
                switch_var = tk.StringVar(value=init_val)
                # Map blank to recommended or "0"
                if not init_val:
                    switch_var.set("0")
                    
                switch = ctk.CTkSwitch(
                    control_frame,
                    text="Active",
                    variable=switch_var,
                    onvalue="1",
                    offvalue="0",
                    command=lambda s=sec, k=key, var=switch_var: self.on_tweak_changed(s, k, var.get())
                )
                switch.pack()
                # If set to 1, toggle switch on
                if switch_var.get() == "1":
                    switch.select()
                else:
                    switch.deselect()
                self.tweak_widgets[(sec, key)] = (switch, switch_var)
                
            elif options:
                # ComboBox / OptionMenu
                opt_var = tk.StringVar(value=init_val)
                if not init_val:
                    opt_var.set(options[0])
                    
                combo = ctk.CTkComboBox(
                    control_frame,
                    values=options,
                    variable=opt_var,
                    width=100,
                    command=lambda val, s=sec, k=key: self.on_tweak_changed(s, k, val)
                )
                combo.pack()
                self.tweak_widgets[(sec, key)] = (combo, opt_var)
            else:
                # Normal Entry Field
                ent_var = tk.StringVar(value=init_val)
                entry = ctk.CTkEntry(
                    control_frame,
                    textvariable=ent_var,
                    width=120
                )
                entry.pack(side="left", padx=5)
                # Bind key release to update changes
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

    # =========================================================================
    # GRAPHICS & FPS TUNING RENDERING
    # =========================================================================
    def on_graphics_category_changed(self, category):
        self.refresh_graphics_view()

    def refresh_graphics_view(self):
        """Scans the INI configuration file for graphics keys and builds tuning cards."""
        for widget in self.graphics_scroll.winfo_children():
            widget.destroy()
            
        if not self.current_game:
            return
            
        path = self.get_resolved_path()
        if not path or not os.path.exists(path):
            no_file_lbl = ctk.CTkLabel(
                self.graphics_scroll,
                text="Please locate the config file to view graphics tuning settings.",
                font=ctk.CTkFont(slant="italic"),
                text_color="gray"
            )
            no_file_lbl.grid(row=0, column=0, padx=20, pady=20, sticky="ew")
            return
            
        active_category = self.graphics_category_selector.get()
        
        # Scan self.config_data for keys matching the category
        from ..core.validator import ConfigValidator
        
        matched_keys = [] # list of (section, key, value)
        for section, keys in self.config_data.items():
            for key, val in keys.items():
                cat = ConfigValidator.classify_key(key)
                if cat == active_category:
                    matched_keys.append((section, key, val))
                    
        # Sort matched keys by key name
        matched_keys.sort(key=lambda item: item[1])
        
        if not matched_keys:
            no_keys_lbl = ctk.CTkLabel(
                self.graphics_scroll,
                text=f"No settings matching '{active_category}' found in this config file.",
                font=ctk.CTkFont(slant="italic"),
                text_color="gray"
            )
            no_keys_lbl.grid(row=0, column=0, padx=20, pady=20, sticky="ew")
            return
            
        row_idx = 0
        for section, key, val in matched_keys:
            orig_val = self.original_config_data.get(section, {}).get(key, "")
            is_modified = str(val).strip() != str(orig_val).strip()
            
            # Retrieve validation metadata
            meta = ConfigValidator.get_key_metadata(key)
            friendly_label = meta.get("label", ConfigValidator.get_friendly_label(key))
            description = meta.get("description", f"Configuration key under [{section}]")
            
            # Card container
            card = ctk.CTkFrame(
                self.graphics_scroll, 
                corner_radius=8, 
                border_width=1, 
                border_color="gray25" if not is_modified else "orange"
            )
            card.grid(row=row_idx, column=0, padx=10, pady=5, sticky="ew")
            card.columnconfigure(0, weight=1)
            card.columnconfigure(1, weight=0)
            
            # Info side
            info_frame = ctk.CTkFrame(card, fg_color="transparent")
            info_frame.grid(row=0, column=0, padx=15, pady=10, sticky="w")
            
            title_lbl = ctk.CTkLabel(
                info_frame,
                text=f"{friendly_label}  ({key})",
                font=ctk.CTkFont(size=14, weight="bold")
            )
            title_lbl.pack(anchor="w", pady=(0, 2))
            
            desc_lbl = ctk.CTkLabel(
                info_frame,
                text=f"{description}\nSection: [{section}]",
                font=ctk.CTkFont(size=11),
                text_color="gray",
                justify="left"
            )
            desc_lbl.pack(anchor="w")
            
            # Warning label (will be shown if validation fails)
            warning_lbl = ctk.CTkLabel(
                info_frame,
                text="",
                font=ctk.CTkFont(size=11, weight="bold"),
                text_color="orange",
                wraplength=400,
                justify="left"
            )
            warning_lbl.pack(anchor="w", pady=(2, 0))
            
            # Control side
            control_frame = ctk.CTkFrame(card, fg_color="transparent")
            control_frame.grid(row=0, column=1, padx=15, pady=10, sticky="e")
            
            # Check validation rules for dropdown options
            options = meta.get("options")
            
            # Initialize warning label on load!
            warn_msg = ConfigValidator.validate_value(key, val)
            if warn_msg:
                warning_lbl.configure(text=warn_msg)
            
            if options:
                # OptionMenu / Dropdown
                opt_var = tk.StringVar(value=str(val))
                combo = ctk.CTkComboBox(
                    control_frame,
                    values=options,
                    variable=opt_var,
                    width=100,
                    command=lambda v, s=section, k=key, wl=warning_lbl: self.on_graphics_key_changed(s, k, v, wl)
                )
                combo.pack()
            else:
                # Text Entry
                ent_var = tk.StringVar(value=str(val))
                entry = ctk.CTkEntry(
                    control_frame,
                    textvariable=ent_var,
                    width=120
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
        if warn_msg:
            warning_label.configure(text=warn_msg)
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

    # =========================================================================
    # ADVANCED EDITOR RENDERING
    # =========================================================================
    def refresh_advanced_view(self, preserve_scroll=False):
        """Renders the advanced INI config editor key-value list."""
        active_sec = self.section_menu.get()
        
        # Save scroll position if requested and possible
        # CustomTkinter does not expose yview directly, so we rebuild cleanly.
        # Clean current key rows
        for widget in self.advanced_scroll.winfo_children():
            widget.destroy()
            
        if active_sec == "(No config loaded)" or active_sec == "(No sections found)" or not active_sec:
            no_data_lbl = ctk.CTkLabel(
                self.advanced_scroll,
                text="Please select a game and section to edit keys.",
                font=ctk.CTkFont(slant="italic"),
                text_color="gray"
            )
            no_data_lbl.grid(row=0, column=0, padx=20, pady=20, sticky="ew")
            return
            
        sec_keys = self.config_data.get(active_sec, {})
        
        # Filter keys matching search query
        filtered_keys = sorted(list(sec_keys.keys()))
        if self.key_search_query:
            filtered_keys = [k for k in filtered_keys if self.key_search_query in k.lower()]
            
        if not filtered_keys:
            no_keys_lbl = ctk.CTkLabel(
                self.advanced_scroll,
                text="No keys matched the filter in this section.",
                font=ctk.CTkFont(slant="italic"),
                text_color="gray"
            )
            no_keys_lbl.grid(row=0, column=0, padx=20, pady=20, sticky="ew")
            return
            
        row_idx = 0
        for key in filtered_keys:
            curr_val = sec_keys[key]
            orig_val = self.original_config_data.get(active_sec, {}).get(key, "")
            
            # Is key modified?
            is_modified = str(curr_val).strip() != str(orig_val).strip()
            
            # Row container
            row_frame = ctk.CTkFrame(
                self.advanced_scroll, 
                fg_color="transparent" if not is_modified else ("#FFF8E1", "#3E2723") # Tint yellow/amber if modified
            )
            row_frame.grid(row=row_idx, column=0, padx=5, pady=2, sticky="ew")
            row_frame.columnconfigure(0, weight=1)
            row_frame.columnconfigure(1, weight=0)
            row_frame.columnconfigure(2, weight=0)
            
            # Key Label (Highlight label if modified)
            display_name = f"{key} *" if is_modified else key
            lbl_color = "orange" if is_modified else ("black", "white")
            lbl_weight = "bold" if is_modified else "normal"
            
            key_lbl = ctk.CTkLabel(
                row_frame, 
                text=display_name, 
                anchor="w",
                text_color=lbl_color,
                font=ctk.CTkFont(weight=lbl_weight)
            )
            key_lbl.grid(row=0, column=0, padx=10, pady=5, sticky="w")
            
            # Warning label below the inputs (hidden by default unless warning exists)
            from ..core.validator import ConfigValidator
            warn_msg = ConfigValidator.validate_value(key, curr_val)
            
            warning_lbl = ctk.CTkLabel(
                row_frame,
                text=warn_msg if warn_msg else "",
                font=ctk.CTkFont(size=10, weight="bold"),
                text_color="orange",
                wraplength=500,
                justify="left"
            )
            if warn_msg:
                warning_lbl.grid(row=1, column=0, columnspan=3, padx=10, pady=(0, 5), sticky="w")
            
            # Value Entry
            ent_var = tk.StringVar(value=curr_val)
            entry = ctk.CTkEntry(row_frame, textvariable=ent_var, width=220)
            entry.grid(row=0, column=1, padx=5, pady=5, sticky="e")
            
            # Bind key release to save the edit dynamically and validate it
            entry.bind(
                "<KeyRelease>",
                lambda e, s=active_sec, k=key, var=ent_var, wl=warning_lbl: self.on_advanced_key_changed(s, k, var.get(), wl)
            )
            
            # Revert Button (Only if modified)
            revert_btn = ctk.CTkButton(
                row_frame, 
                text="Revert", 
                width=60, 
                height=22,
                fg_color="gray30",
                hover_color="gray40",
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
        if warn_msg:
            warning_lbl.configure(text=warn_msg)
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

    # =========================================================================
    # BROWSE, OPEN FOLDER & RESTORE ACTION LOGIC
    # =========================================================================
    def on_browse_file(self):
        """Handles manual browsing to select the configuration file."""
        file_spec = self.current_game["files"][self.current_file_idx]
        filename = file_spec["filename"]
        
        path = filedialog.askopenfilename(
            title=f"Locate {filename} for {self.current_game['name']}",
            filetypes=[("INI Config Files", f"*.ini;{filename}"), ("All Files", "*.*")]
        )
        if path:
            self.custom_paths[self.current_game["id"]][self.current_file_idx] = os.path.normpath(path)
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
        """Restores the .bak backup file, overwriting active modifications."""
        path = self.get_resolved_path()
        if not path or not ConfigManager.backup_exists(path):
            messagebox.showerror("Restore Failed", "No backup file exists for this configuration.")
            return
            
        confirm = messagebox.askyesno(
            "Confirm Restore", 
            "Are you sure you want to restore the backup? This will overwrite your active settings "
            "with the original configuration state and remove the backup file."
        )
        
        if confirm:
            success = ConfigManager.restore_backup(path)
            if success:
                messagebox.showinfo("Backup Restored", "Configuration file successfully restored to its original state.")
                self.load_active_config()
                self.show_status("Backup restored successfully.", is_error=False)
            else:
                messagebox.showerror("Restore Error", "An error occurred while restoring the backup file.")
                self.show_status("Error restoring backup.", is_error=True)

    # =========================================================================
    # APPLY & SAVE CHANGES
    # =========================================================================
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

    # =========================================================================
    # CONFLICT RESOLUTION
    # =========================================================================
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
            color = "#D32F2F" if is_error else "#4CAF50"
            self.status_label.configure(text=message, text_color=color)
            # Clear status message after 5 seconds
            self.after(5000, lambda: self.status_label.configure(text=""))
        
    def on_closing(self):
        """Fires when the main window is closed. Prompt if changes are pending."""
        if self.pending_changes:
            if not self.confirm_discard_changes():
                return
        self.destroy()

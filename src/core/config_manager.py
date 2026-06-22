import os
import shutil
import sys
import re
from configupdater import ConfigUpdater

class ConfigManager:
    """
    Handles safe loading, updating, and backup/restoration of game INI config files
    using configupdater to preserve formatting and comments.
    Supports standard and headerless INI files.
    """
    
    @staticmethod
    def get_backup_dir(config_path: str) -> str:
        """Returns the path to the timestamped backups directory for this config."""
        if not config_path:
            return ""
        dir_name = os.path.dirname(config_path)
        base_name = os.path.basename(config_path)
        return os.path.join(dir_name, "config_backups", base_name)

    @classmethod
    def backup_exists(cls, config_path: str) -> bool:
        """Checks if any backup (original .bak or timestamped backups) exists."""
        if not config_path:
            return False
        if os.path.exists(config_path + ".bak"):
            return True
        backup_dir = cls.get_backup_dir(config_path)
        if os.path.exists(backup_dir):
            try:
                files = [f for f in os.listdir(backup_dir) if f.endswith(os.path.basename(config_path))]
                if files:
                    return True
            except Exception:
                pass
        return False

    @classmethod
    def create_backup(cls, config_path: str) -> bool:
        """
        Creates both a standard fallback backup (.bak) and a new timestamped backup.
        """
        if not config_path or not os.path.exists(config_path):
            return False
            
        success = False
        
        # 1. Create standard fallback .bak if it doesn't exist
        bak_path = config_path + ".bak"
        try:
            if not os.path.exists(bak_path):
                shutil.copy2(config_path, bak_path)
                success = True
        except Exception as e:
            print(f"Error creating standard .bak for {config_path}: {e}", file=sys.stderr)

        # 2. Create timestamped history backup
        try:
            from datetime import datetime
            backup_dir = cls.get_backup_dir(config_path)
            os.makedirs(backup_dir, exist_ok=True)
            
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            base_name = os.path.basename(config_path)
            history_bak_path = os.path.join(backup_dir, f"{timestamp}_{base_name}")
            
            shutil.copy2(config_path, history_bak_path)
            success = True
        except Exception as e:
            print(f"Error creating timestamped backup for {config_path}: {e}", file=sys.stderr)
            
        return success

    @classmethod
    def get_backup_history(cls, config_path: str) -> list:
        """
        Returns a sorted list of all timestamped backups.
        List items format: {"filename": str, "path": str, "display": str}
        Sorted newest first.
        """
        history = []
        if not config_path:
            return history
            
        # Add the original .bak if it exists
        bak_path = config_path + ".bak"
        if os.path.exists(bak_path):
            mtime = os.path.getmtime(bak_path)
            from datetime import datetime
            dt = datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M:%S")
            history.append({
                "filename": os.path.basename(bak_path),
                "path": bak_path,
                "display": f"Original Backup ({dt})"
            })
            
        # Add timestamped backups
        backup_dir = cls.get_backup_dir(config_path)
        if os.path.exists(backup_dir):
            try:
                base_name = os.path.basename(config_path)
                from datetime import datetime
                for f in os.listdir(backup_dir):
                    if f.endswith(base_name) and "_" in f:
                        f_path = os.path.join(backup_dir, f)
                        ts_str = f.split("_", 2)
                        display_time = "Unknown Time"
                        if len(ts_str) >= 2:
                            raw_ts = ts_str[0] + "_" + ts_str[1]
                            try:
                                dt = datetime.strptime(raw_ts, "%Y%m%d_%H%M%S")
                                display_time = dt.strftime("%Y-%m-%d %H:%M:%S")
                            except Exception:
                                pass
                        
                        history.append({
                            "filename": f,
                            "path": f_path,
                            "display": f"Restore Point ({display_time})"
                        })
            except Exception as e:
                print(f"Error reading backup history for {config_path}: {e}", file=sys.stderr)
                
        # Sort: newest timestamped first, Original Backup at the end
        timestamped = [h for h in history if "Original" not in h["display"]]
        timestamped.sort(key=lambda x: x["filename"], reverse=True)
        
        originals = [h for h in history if "Original" in h["display"]]
        
        return timestamped + originals

    @classmethod
    def restore_backup_by_path(cls, config_path: str, backup_file_path: str) -> bool:
        """
        Restores a specific backup file path over the active configuration file.
        """
        if not config_path or not backup_file_path or not os.path.exists(backup_file_path):
            return False
            
        try:
            shutil.copy2(backup_file_path, config_path)
            return True
        except Exception as e:
            print(f"Error restoring backup path {backup_file_path} to {config_path}: {e}", file=sys.stderr)
            return False

    @classmethod
    def restore_backup(cls, config_path: str) -> bool:
        """
        Restores the backup file (.bak) over the active config file.
        Removes the backup file after successful restoration, allowing a new pristine
        backup to be created on future edits.
        """
        if not config_path:
            return False
            
        bak_path = config_path + ".bak"
        if not os.path.exists(bak_path):
            return False
            
        try:
            # Overwrite active config with the backup
            shutil.copy2(bak_path, config_path)
            # Remove the backup so that the next modification takes a new original backup
            os.remove(bak_path)
            
            # Clean up the history backups folder too so that backup_exists returns False
            backup_dir = cls.get_backup_dir(config_path)
            if os.path.exists(backup_dir):
                shutil.rmtree(backup_dir)
                
            return True
        except Exception as e:
            print(f"Error restoring backup for {config_path}: {e}", file=sys.stderr)
            return False

    @staticmethod
    def is_headerless_ini(config_path: str) -> bool:
        """
        Checks if the file exists and does not contain standard INI sections.
        Headerless files start directly with key=value pairs instead of [Section].
        """
        if not config_path or not os.path.exists(config_path):
            return False
        try:
            with open(config_path, "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith("#") or line.startswith(";"):
                        continue
                    # First non-comment semantic line must start with '[' for standard INI
                    return not line.startswith("[")
        except Exception:
            pass
        return False

    @classmethod
    def read_config(cls, config_path: str) -> ConfigUpdater:
        """
        Reads and returns a ConfigUpdater instance from the config path.
        Automatically handles headerless INI files by wrapping them in a '[root]' section.
        """
        updater = ConfigUpdater()
        updater.optionxform = str  # Preserve case sensitivity
        
        if config_path and os.path.exists(config_path):
            is_headerless = cls.is_headerless_ini(config_path)
            
            # Read file content safely
            content = ""
            encoding = "utf-8"
            try:
                with open(config_path, "r", encoding=encoding) as f:
                    content = f.read()
            except Exception:
                try:
                    encoding = sys.getdefaultencoding()
                    with open(config_path, "r", encoding=encoding) as f:
                        content = f.read()
                except Exception as e:
                    print(f"Error reading raw config file {config_path}: {e}", file=sys.stderr)
                    return updater
            
            # Parse content using ConfigUpdater
            try:
                if is_headerless:
                    # Prepend a virtual [root] section header
                    updater.read_string("[root]\n" + content)
                else:
                    updater.read_string(content)
            except Exception as e:
                print(f"Error parsing config content {config_path}: {e}", file=sys.stderr)
                # Fallback to standard read if string parsing fails
                try:
                    updater.read(config_path, encoding=encoding)
                except Exception as e2:
                    print(f"Fallback reading failed for {config_path}: {e2}", file=sys.stderr)
                    
        return updater

    @staticmethod
    def _flatten_json(d, current_path=None) -> dict:
        if current_path is None:
            current_path = []
        flat_data = {}
        has_subdicts = any(isinstance(v, dict) for v in d.values())
        if not has_subdicts:
            sec_name = ".".join(current_path) if current_path else "root"
            flat_data[sec_name] = {}
            for k, v in d.items():
                flat_data[sec_name][k] = str(v)
        else:
            for k, v in d.items():
                if isinstance(v, dict):
                    sub_flat = ConfigManager._flatten_json(v, current_path + [k])
                    for sec, keys in sub_flat.items():
                        if sec not in flat_data:
                            flat_data[sec] = {}
                        flat_data[sec].update(keys)
                else:
                    sec_name = ".".join(current_path) if current_path else "root"
                    if sec_name not in flat_data:
                        flat_data[sec_name] = {}
                    flat_data[sec_name][k] = str(v)
        return flat_data

    @staticmethod
    def _cast_to_original_type(val_str: str, original_val):
        if original_val is None:
            if val_str.lower() == "true": return True
            if val_str.lower() == "false": return False
            try: return int(val_str)
            except ValueError:
                try: return float(val_str)
                except ValueError: return val_str
        orig_type = type(original_val)
        if orig_type is bool:
            return val_str.lower() in ("true", "1", "yes", "on")
        elif orig_type is int:
            try: return int(val_str)
            except ValueError: return original_val
        elif orig_type is float:
            try: return float(val_str)
            except ValueError: return original_val
        return val_str

    @staticmethod
    def _apply_changes_to_json(original_json, changes):
        for sec, keys in changes.items():
            path = [] if sec == "root" else sec.split(".")
            for k, v in keys.items():
                curr = original_json
                for p in path:
                    if p not in curr or not isinstance(curr[p], dict):
                        curr[p] = {}
                    curr = curr[p]
                orig_val = curr.get(k)
                curr[k] = ConfigManager._cast_to_original_type(v, orig_val)

    @classmethod
    def load_config_dict(cls, config_path: str) -> dict:
        """
        Loads the config file (INI or JSON) and returns a structured dictionary representation:
        { section: { key: value } }
        """
        if config_path and config_path.lower().endswith(".json"):
            import json
            if os.path.exists(config_path):
                try:
                    with open(config_path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    return cls._flatten_json(data)
                except Exception as e:
                    print(f"Error loading JSON config {config_path}: {e}", file=sys.stderr)
            return {}

        updater = cls.read_config(config_path)
        config_data = {}
        for section in updater.sections():
            config_data[section] = {}
            for option in updater.options(section):
                config_data[section][option] = updater[section][option].value
        return config_data

    @classmethod
    def apply_changes(cls, config_path: str, changes: dict) -> bool:
        """
        Applies a dictionary of changes to the INI or JSON file.
        Creates a backup of the original file first if it doesn't already exist.
        
        changes format:
        {
            "SectionName": {
                "key_name": "new_value",
                ...
            },
            ...
        }
        """
        if not config_path:
            return False
            
        # Ensure we have a backup of the original before making changes
        cls.create_backup(config_path)

        if config_path.lower().endswith(".json"):
            import json
            if not os.path.exists(config_path):
                os.makedirs(os.path.dirname(config_path), exist_ok=True)
                data = {}
            else:
                try:
                    with open(config_path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                except Exception as e:
                    print(f"Error loading JSON for modify {config_path}: {e}", file=sys.stderr)
                    data = {}

            try:
                cls._apply_changes_to_json(data, changes)
                with open(config_path, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=2)
                return True
            except Exception as e:
                print(f"Error applying changes to JSON {config_path}: {e}", file=sys.stderr)
                return False
            
        # Check if the file is headerless BEFORE applying changes
        is_headerless = cls.is_headerless_ini(config_path)
        if not os.path.exists(config_path) and len(changes) == 1 and "root" in changes:
            is_headerless = True
            
        # Load the configuration (which wraps in [root] if headerless)
        updater = cls.read_config(config_path)
        
        # If the file didn't exist, make sure directories are created
        if not os.path.exists(config_path):
            os.makedirs(os.path.dirname(config_path), exist_ok=True)
            
        try:
            for section, keys in changes.items():
                if section not in updater:
                    updater.add_section(section)
                    
                for key, value in keys.items():
                    updater[section][key] = str(value)
                    
            # Write the file back
            import io
            buf = io.StringIO()
            updater.write(buf)
            content = buf.getvalue()
            
            if is_headerless:
                # Strip the virtual [root] section header and its trailing newline
                content = re.sub(r"^\[root\]\s*\r?\n", "", content)
                
            with open(config_path, "w", encoding="utf-8") as f:
                f.write(content)
            return True
        except Exception as e:
            print(f"Error applying changes to {config_path}: {e}", file=sys.stderr)
            return False

    @classmethod
    def categorize_config_file(cls, config_path: str) -> str:
        """
        Analyzes the filename and keys of a config file to determine its primary purpose.
        Returns a string category: e.g. "Graphics & Display", "Controls & Input", "Gameplay & UI", or "General Settings".
        """
        if not config_path or not os.path.exists(config_path):
            return "General Settings"
            
        fname_low = os.path.basename(config_path).lower()
        
        # 1. Quick check by filename keywords
        if any(x in fname_low for x in ["graphics", "video", "display", "render", "resolution", "prefs", "pref", "engine"]):
            return "Graphics & Display"
        if any(x in fname_low for x in ["input", "control", "key", "bind", "mouse", "action", "sens"]):
            return "Controls & Input"
        if any(x in fname_low for x in ["gameplay", "difficulty", "hud", "ui", "menu"]):
            return "Gameplay & UI"
            
        # 2. Key-based content analysis
        try:
            config = cls.load_config_dict(config_path)
            
            graphics_count = 0
            controls_count = 0
            gameplay_count = 0
            
            graphics_keywords = ["shadow", "light", "bloom", "vsync", "fps", "texture", "resolution", "antialias", "blur", "quality", "lod", "detail", "render", "water", "grass", "postprocess", "fog", "depth", "raytrac", "rtx", "gamma"]
            controls_keywords = ["mouse", "key", "bind", "invert", "sensitivity", "deadzone", "aim", "axis", "button", "controller", "gamepad", "sens"]
            gameplay_keywords = ["difficulty", "hud", "subtitle", "tutorial", "camera", "crosshair", "autosave", "violence", "gore", "blood", "damage"]
            
            for section, keys in config.items():
                for key in keys.keys():
                    key_low = key.lower()
                    if any(k in key_low for k in graphics_keywords):
                        graphics_count += 1
                    if any(k in key_low for k in controls_keywords):
                        controls_count += 1
                    if any(k in key_low for k in gameplay_keywords):
                        gameplay_count += 1
                        
            counts = {
                "Graphics & Display": graphics_count,
                "Controls & Input": controls_count,
                "Gameplay & UI": gameplay_count
            }
            max_cat = max(counts, key=counts.get)
            if counts[max_cat] > 0:
                return max_cat
        except Exception:
            pass
            
        return "General Settings"

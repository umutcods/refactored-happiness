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
    def backup_exists(config_path: str) -> bool:
        """Checks if a backup (.bak) file exists for the given config path."""
        if not config_path:
            return False
        return os.path.exists(config_path + ".bak")

    @staticmethod
    def create_backup(config_path: str) -> bool:
        """
        Creates a backup of the original config file.
        Preserves the absolute original file (does not overwrite an existing backup
        if it already exists, to avoid backing up modified files).
        """
        if not config_path or not os.path.exists(config_path):
            return False
            
        bak_path = config_path + ".bak"
        try:
            if not os.path.exists(bak_path):
                shutil.copy2(config_path, bak_path)
                return True
        except Exception as e:
            print(f"Error creating backup for {config_path}: {e}", file=sys.stderr)
            
        return False

    @staticmethod
    def restore_backup(config_path: str) -> bool:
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

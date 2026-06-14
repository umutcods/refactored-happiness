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

    @classmethod
    def load_config_dict(cls, config_path: str) -> dict:
        """
        Loads the INI file and returns a structured dictionary representation:
        { section: { key: value } }
        """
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
        Applies a dictionary of changes to the INI file.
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

import os
import shutil
import sys
from configupdater import ConfigUpdater

class ConfigManager:
    """
    Handles safe loading, updating, and backup/restoration of game INI config files
    using configupdater to preserve formatting and comments.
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
    def read_config(config_path: str) -> ConfigUpdater:
        """
        Reads and returns a ConfigUpdater instance from the config path.
        If the file doesn't exist, returns an empty ConfigUpdater.
        """
        updater = ConfigUpdater()
        updater.optionxform = str  # Preserve case sensitivity
        if config_path and os.path.exists(config_path):
            try:
                # Read with UTF-8 encoding to preserve special characters
                updater.read(config_path, encoding="utf-8")
            except Exception as e:
                print(f"Error reading config {config_path}: {e}", file=sys.stderr)
                # If reading fails (e.g. invalid encoding), try default system encoding
                try:
                    updater.read(config_path)
                except Exception as e2:
                    print(f"Fallback reading failed: {e2}", file=sys.stderr)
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
        
        # Load the configuration
        updater = cls.read_config(config_path)
        
        # If the file didn't exist, make sure directories are created
        if not os.path.exists(config_path):
            os.makedirs(os.path.dirname(config_path), exist_ok=True)
            
        try:
            for section, keys in changes.items():
                if section not in updater:
                    updater.add_section(section)
                    
                for key, value in keys.items():
                    # Check if the key exists to use proper assignment,
                    # or dict-style assignment to insert it.
                    # ConfigUpdater supports direct dict assignment: updater[section][key] = str(val)
                    updater[section][key] = str(value)
                    
            # Write the file back
            with open(config_path, "w", encoding="utf-8") as f:
                updater.write(f)
            return True
        except Exception as e:
            print(f"Error applying changes to {config_path}: {e}", file=sys.stderr)
            return False

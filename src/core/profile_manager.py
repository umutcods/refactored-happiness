import json
import os
import sys

def get_default_json_path() -> str:
    """
    Returns the absolute path to games.json. Searches the application root.
    """
    # If compiled with PyInstaller, use the executable's directory or _MEIPASS
    if getattr(sys, 'frozen', False):
        # When running as compiled executable, games.json might be bundled in _MEIPASS or 
        # placed next to the executable. Let's look next to the executable first for easy editing.
        exe_dir = os.path.dirname(sys.executable)
        local_path = os.path.join(exe_dir, "games.json")
        if os.path.exists(local_path):
            return local_path
        # Fallback to bundled asset
        return os.path.join(sys._MEIPASS, "games.json")
        
    # In development mode, look at the root directory relative to this file
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return os.path.join(base_dir, "games.json")

class ProfileManager:
    """
    Manages loading and querying game profiles from the games.json database.
    """
    def __init__(self, json_path: str = None):
        if json_path is None:
            json_path = get_default_json_path()
        self.json_path = json_path
        self.profiles = []
        self.load_profiles()
        
    def load_profiles(self):
        """Loads profiles from the JSON database file."""
        if os.path.exists(self.json_path):
            try:
                with open(self.json_path, "r", encoding="utf-8") as f:
                    self.profiles = json.load(f)
            except Exception as e:
                print(f"Error loading profiles from {self.json_path}: {e}", file=sys.stderr)
                self.profiles = []
        else:
            print(f"Warning: games.json not found at {self.json_path}", file=sys.stderr)
            self.profiles = []
            
    def get_game_names(self) -> list:
        """Returns a sorted list of all game names in the profile database."""
        return sorted([p["name"] for p in self.profiles])
        
    def get_profile_by_name(self, name: str) -> dict:
        """Finds a game profile by its name."""
        for p in self.profiles:
            if p["name"] == name:
                return p
        return None
        
    def get_profile_by_id(self, profile_id: str) -> dict:
        """Finds a game profile by its ID."""
        for p in self.profiles:
            if p["id"] == profile_id:
                return p
        return None

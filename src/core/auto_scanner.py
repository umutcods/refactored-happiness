import os
import re
import json
import platform
import sys
from .path_resolver import get_documents_path, expand_path_vars

class AutoScanner:
    """
    Scans the system for installed games from Steam, Epic Games Store, and GOG.
    Finds related INI files in installation directories and user config folders.
    """

    @staticmethod
    def is_windows() -> bool:
        return platform.system() == "Windows"

    @classmethod
    def get_steam_libraries(cls) -> list:
        """Finds all Steam library folders by querying the registry and reading libraryfolders.vdf."""
        libraries = []
        if not cls.is_windows():
            # Standard Linux Steam path
            linux_steam = os.path.expanduser("~/.steam/steam")
            if os.path.exists(linux_steam):
                libraries.append(linux_steam)
                # Parse libraryfolders on Linux
                lib_vdf = os.path.join(linux_steam, "steamapps", "libraryfolders.vdf")
                if os.path.exists(lib_vdf):
                    libraries.extend(cls._parse_libraryfolders_vdf(lib_vdf))
            return list(set(libraries))

        # Windows Registry check
        import winreg
        steam_path = ""
        for hkey in [winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE]:
            try:
                sub_key = r"Software\Valve\Steam" if hkey == winreg.HKEY_CURRENT_USER else r"Software\Wow6432Node\Valve\Steam"
                with winreg.OpenKey(hkey, sub_key) as key:
                    steam_path, _ = winreg.QueryValueEx(key, "InstallPath")
                    if steam_path:
                        steam_path = os.path.normpath(steam_path)
                        libraries.append(steam_path)
                        break
            except Exception:
                pass

        if not steam_path:
            # Fallback checks
            fallbacks = [
                r"C:\Program Files (x86)\Steam",
                r"C:\Program Files\Steam"
            ]
            for fb in fallbacks:
                if os.path.exists(fb):
                    steam_path = fb
                    libraries.append(fb)
                    break

        if steam_path:
            lib_vdf = os.path.join(steam_path, "steamapps", "libraryfolders.vdf")
            if os.path.exists(lib_vdf):
                libraries.extend(cls._parse_libraryfolders_vdf(lib_vdf))

        # Deduplicate and return existing paths
        return [os.path.normpath(p) for p in set(libraries) if os.path.exists(p)]

    @staticmethod
    def _parse_libraryfolders_vdf(vdf_path: str) -> list:
        """Extracts library paths from Steam's libraryfolders.vdf using regex."""
        paths = []
        try:
            with open(vdf_path, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()
                # Find all path strings in the VDF file
                paths = re.findall(r'"path"\s+"([^"]+)"', content)
        except Exception as e:
            print(f"Error parsing VDF {vdf_path}: {e}", file=sys.stderr)
            
        # Clean paths (convert double backslashes etc)
        return [os.path.normpath(p.replace("\\\\", "\\")) for p in paths]

    @classmethod
    def scan_steam_games(cls) -> list:
        """Scans Steam libraries and reads appmanifest_*.acf files to find games."""
        games = []
        libraries = cls.get_steam_libraries()
        
        for lib in libraries:
            apps_dir = os.path.join(lib, "steamapps")
            if not os.path.exists(apps_dir):
                continue
                
            try:
                for file in os.listdir(apps_dir):
                    if file.startswith("appmanifest_") and file.endswith(".acf"):
                        manifest_path = os.path.join(apps_dir, file)
                        game_info = cls._parse_acf(manifest_path, apps_dir)
                        if game_info:
                            game_info["source"] = "Steam"
                            games.append(game_info)
            except Exception as e:
                print(f"Error scanning Steam library {lib}: {e}", file=sys.stderr)
                
        return games

    @staticmethod
    def _parse_acf(acf_path: str, apps_dir: str) -> dict:
        """Parses appmanifest ACF files using regex to get game metadata."""
        try:
            with open(acf_path, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()
                
            appid_match = re.search(r'"appid"\s+"([^"]+)"', content)
            name_match = re.search(r'"name"\s+"([^"]+)"', content)
            dir_match = re.search(r'"installdir"\s+"([^"]+)"', content)
            
            if appid_match and name_match and dir_match:
                appid = int(appid_match.group(1))
                name = name_match.group(1)
                installdir = dir_match.group(1)
                
                install_path = os.path.join(apps_dir, "common", installdir)
                if os.path.exists(install_path):
                    return {
                        "name": name,
                        "appid": appid,
                        "install_path": os.path.normpath(install_path)
                    }
        except Exception as e:
            print(f"Error parsing manifest {acf_path}: {e}", file=sys.stderr)
        return None

    @classmethod
    def scan_epic_games(cls) -> list:
        """Scans Epic Games Store installation manifests."""
        games = []
        if not cls.is_windows():
            return games

        # Epic Games Launcher stores game manifests in ProgramData
        manifest_dir = r"C:\ProgramData\Epic\EpicGamesLauncher\Data\Manifests"
        if not os.path.exists(manifest_dir):
            return games

        try:
            for file in os.listdir(manifest_dir):
                if file.endswith(".item"):
                    path = os.path.join(manifest_dir, file)
                    try:
                        with open(path, "r", encoding="utf-8", errors="ignore") as f:
                            data = json.load(f)
                            
                        name = data.get("DisplayName")
                        install_path = data.get("InstallLocation")
                        
                        if name and install_path and os.path.exists(install_path):
                            games.append({
                                "name": name,
                                "install_path": os.path.normpath(install_path),
                                "source": "Epic Games"
                            })
                    except Exception:
                        pass
        except Exception as e:
            print(f"Error scanning Epic manifests: {e}", file=sys.stderr)
            
        return games

    @classmethod
    def scan_gog_games(cls) -> list:
        """Scans GOG Galaxy registry entries to find GOG games."""
        games = []
        if not cls.is_windows():
            return games

        import winreg
        gog_paths = [
            r"SOFTWARE\GOG.com\Games",
            r"SOFTWARE\Wow6432Node\GOG.com\Games"
        ]
        
        for base_key in gog_paths:
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base_key) as key:
                    num_keys, _, _ = winreg.QueryInfoKey(key)
                    for i in range(num_keys):
                        try:
                            subkey_name = winreg.EnumKey(key, i)
                            with winreg.OpenKey(key, subkey_name) as subkey:
                                title, _ = winreg.QueryValueEx(subkey, "title")
                                install_path, _ = winreg.QueryValueEx(subkey, "path")
                                if title and install_path and os.path.exists(install_path):
                                    games.append({
                                        "name": title,
                                        "install_path": os.path.normpath(install_path),
                                        "source": "GOG"
                                    })
                        except Exception:
                            pass
            except Exception:
                pass
                
        return games

    @classmethod
    def find_ini_files(cls, game_name: str, install_path: str) -> list:
        """
        Finds INI files associated with a game.
        Searches up to 3 levels deep in the installation directory and checks
        matching folders in common user document/config directories.
        """
        ini_paths = set()
        
        # 1. Search in install path (limit search depth to be fast!)
        max_depth = 3
        install_path_len = len(install_path.split(os.sep))
        
        try:
            for root, dirs, files in os.walk(install_path):
                # Calculate current depth
                depth = len(root.split(os.sep)) - install_path_len
                if depth >= max_depth:
                    # Clear subdirs to prevent further recursion
                    dirs.clear()
                    
                for file in files:
                    if file.lower().endswith(".ini"):
                        # Avoid common log, engine internals or localization files
                        # but keep general settings.
                        low_file = file.lower()
                        ignored_terms = ["log", "steam_", "version", "directx", "physx", "crash"]
                        if not any(t in low_file for t in ignored_terms):
                            ini_paths.add(os.path.join(root, file))
        except Exception:
            pass

        # 2. Search common user directories for config files
        # Directories to scan:
        user_dirs = {
            "Documents": get_documents_path(),
            "My Games": os.path.join(get_documents_path(), "My Games"),
            "Local AppData": os.environ.get("LOCALAPPDATA", ""),
            "Roaming AppData": os.environ.get("APPDATA", ""),
            "Saved Games": os.path.join(os.path.expanduser("~"), "Saved Games")
        }
        
        # Simplify game name for fuzzy folder matching (e.g. "The Elder Scrolls V: Skyrim" -> "Skyrim")
        clean_name = re.sub(r"[^\w\s]", "", game_name).strip().lower()
        words = [w for w in clean_name.split() if w not in ["the", "of", "and", "edition"]]
        
        for dir_label, base_dir in user_dirs.items():
            if not base_dir or not os.path.exists(base_dir):
                continue
                
            try:
                for item in os.listdir(base_dir):
                    item_path = os.path.join(base_dir, item)
                    if os.path.isdir(item_path):
                        # Match folder name if it contains parts of the clean game name
                        item_clean = re.sub(r"[^\w\s]", "", item).strip().lower()
                        
                        match = False
                        # Direct check
                        if clean_name in item_clean or item_clean in clean_name:
                            match = True
                        # Fuzzy check with keywords
                        elif words and all(w in item_clean for w in words):
                            match = True
                            
                        if match:
                            # Scan this folder for INI files
                            for root, _, files in os.walk(item_path):
                                for file in files:
                                    if file.lower().endswith(".ini"):
                                        ini_paths.add(os.path.join(root, file))
            except Exception:
                pass
                
        # Normalize and filter out files that don't exist
        valid_paths = []
        for p in ini_paths:
            norm = os.path.normpath(p)
            if os.path.exists(norm):
                valid_paths.append(norm)
                
        return sorted(valid_paths)

    @classmethod
    def scan_all_installed_games(cls) -> list:
        """Runs the scans for Steam, Epic, GOG, aggregates them, and scans for INI files."""
        all_games = []
        seen_paths = set()
        
        # Collect games from all launchers
        scanned_lists = [
            cls.scan_steam_games(),
            cls.scan_epic_games(),
            cls.scan_gog_games()
        ]
        
        for game_list in scanned_lists:
            for game in game_list:
                path = game.get("install_path")
                if path and path not in seen_paths:
                    seen_paths.add(path)
                    
                    # Scan for INI files
                    ini_files = cls.find_ini_files(game["name"], path)
                    if ini_files:
                        game["ini_files"] = ini_files
                        all_games.append(game)
                        
        # Sort games alphabetically by name
        return sorted(all_games, key=lambda g: g["name"])

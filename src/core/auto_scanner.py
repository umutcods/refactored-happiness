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

        # Try to resolve manifest directory via HKLM registry
        manifest_dir = ""
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Epic Games\EpicGamesLauncher") as key:
                app_data_path, _ = winreg.QueryValueEx(key, "AppDataPath")
                if app_data_path:
                    manifest_dir = os.path.join(os.path.normpath(app_data_path), "Manifests")
        except Exception:
            pass

        # Fallback to standard location if registry lookup failed/doesn't exist
        if not manifest_dir or not os.path.exists(manifest_dir):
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
        Finds INI and settings-related files associated with a game.
        Searches up to 3 levels deep in the installation directory and checks
        matching folders (up to 2 levels deep) in common user config directories.
        Supports .ini, .cfg, .txt, and settings-related .json files.
        """
        ini_paths = set()
        
        ignored_terms = [
            "log", "steam_", "version", "directx", "physx", "crash", "bootstrapper",
            "sdk", "api", "eos", "egs", "plugin", "manifest", "license", "thirdparty",
            "telemetry", "uecc-", "crashreport", "readme"
        ]
        
        ignored_path_terms = [
            "streamingassets", "shadercache", "cache", "unityservices",
            "metadata", "crashreport", "uecc-", "engine\\binaries", "engine\\plugins",
            "media\\scripts", "media/scripts", "projectzomboid\\media",
            "\\mods\\", "/mods/", "\\media\\", "/media/", "\\scripts\\", "/scripts/",
            "\\localization\\", "/localization/", "\\locales\\", "/locales/",
            "\\translations\\", "/translations/", "\\license", "/license",
            "\\jre", "/jre", "\\workshop", "/workshop", "\\bin\\", "/bin/"
        ]
        
        settings_keywords = [
            "graphics", "setting", "config", "option", "profile", "user", "setup",
            "video", "display", "gamer"
        ]
        
        # 1. Collect candidate game terms to match against folders in user dirs
        game_terms = [game_name]
        
        # Exclude common system, engine, or launcher-specific folder/file names
        excluded_names = {
            "engine", "binaries", "content", "plugins", ".egstore", ".steam",
            "monobleedingedge", "redist", "credits", "localization", "locales",
            "support", "crashreport", "unitycrashhandler", "unins000", "launcher",
            "installer", "setup", "helper", "social", "online", "services", "eos",
            "overlay", "crash", "validate", "media", "workshop", "license", "licenses",
            "jre", "jre64", "win32", "win64", "fmod", "javax", "org", "com", "astar",
            "n3d", "zombie", "mods"
        }
        
        if install_path and os.path.exists(install_path):
            try:
                for item in os.listdir(install_path):
                    item_low = item.lower()
                    if len(item_low) <= 3:
                        continue
                    if any(ex in item_low for ex in excluded_names):
                        continue
                        
                    item_path = os.path.join(install_path, item)
                    if os.path.isdir(item_path):
                        game_terms.append(item)
                    elif os.path.isfile(item_path) and item_low.endswith(".exe"):
                        exe_name = os.path.splitext(item)[0]
                        # Strip suffixes like EGS, Steam, Win64, etc.
                        clean_exe = re.sub(r"(egs|steam|launcher|shipping|win64|win32)$", "", exe_name, flags=re.IGNORECASE)
                        clean_exe = clean_exe.rstrip(" _-")
                        if clean_exe and len(clean_exe) > 3:
                            game_terms.append(clean_exe)
            except Exception:
                pass
                
        # Deduplicate terms
        game_terms = list(set(game_terms))
        
        def is_valid_config_file(file_name: str, full_path: str) -> bool:
            low_file = file_name.lower()
            low_path = full_path.lower()
            
            # Check ignored terms in filename
            if any(t in low_file for t in ignored_terms):
                return False
                
            # Check ignored terms in full path
            if any(t in low_path for t in ignored_path_terms):
                return False
                
            # Check extension-specific rules
            if low_file.endswith((".ini", ".cfg")):
                return True
            elif low_file.endswith((".json", ".xml", ".txt")):
                # Require settings-related keywords for json/xml/txt to avoid clutter
                return any(k in low_file for k in settings_keywords)
                
            return False

        def is_folder_match(folder_name: str, terms: list) -> bool:
            clean_folder = re.sub(r"[^\w]", "", folder_name).lower()
            if not clean_folder:
                return False
                
            for term in terms:
                clean_term = re.sub(r"[^\w]", "", term).lower()
                if not clean_term or len(clean_term) <= 3:
                    continue
                if clean_term in clean_folder or clean_folder in clean_term:
                    return True
                # Keyword matching excluding short common words
                game_words = re.sub(r"[^\w\s]", "", term).strip().lower().split()
                ignored_words = {"the", "of", "and", "edition", "a", "an", "or", "in", "on", "at", "to", "for", "with", "by", "game"}
                meaningful_words = [w for w in game_words if w not in ignored_words and len(w) > 1]
                if meaningful_words and all(w in clean_folder for w in meaningful_words):
                    return True
            return False
        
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
                    full_p = os.path.join(root, file)
                    if is_valid_config_file(file, full_p):
                        ini_paths.add(full_p)
        except Exception:
            pass

        # 2. Search common user directories for config files (up to 2 levels deep)
        user_dirs = {
            "Documents": get_documents_path(),
            "My Games": os.path.join(get_documents_path(), "My Games"),
            "Local AppData": os.environ.get("LOCALAPPDATA", ""),
            "Roaming AppData": os.environ.get("APPDATA", ""),
            "Saved Games": os.path.join(os.path.expanduser("~"), "Saved Games"),
            "User Home": os.path.expanduser("~")
        }
        
        for dir_label, base_dir in user_dirs.items():
            if not base_dir or not os.path.exists(base_dir):
                continue
                
            try:
                # Level 1 traversal
                for item in os.listdir(base_dir):
                    l1_path = os.path.join(base_dir, item)
                    if os.path.isdir(l1_path):
                        if is_folder_match(item, game_terms):
                            # Match found at Level 1, scan recursively
                            for root, _, files in os.walk(l1_path):
                                for file in files:
                                    full_p = os.path.join(root, file)
                                    if is_valid_config_file(file, full_p):
                                        ini_paths.add(full_p)
                        else:
                            # Check Level 2 subdirectories (e.g. AppData/Local/Publisher/Game)
                            try:
                                for sub_item in os.listdir(l1_path):
                                    l2_path = os.path.join(l1_path, sub_item)
                                    if os.path.isdir(l2_path):
                                        if is_folder_match(sub_item, game_terms):
                                            # Match found at Level 2, scan recursively
                                            for root, _, files in os.walk(l2_path):
                                                for file in files:
                                                    full_p = os.path.join(root, file)
                                                    if is_valid_config_file(file, full_p):
                                                        ini_paths.add(full_p)
                            except Exception:
                                pass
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

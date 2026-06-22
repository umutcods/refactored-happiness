import os
import sys
import platform
import re

def get_documents_path() -> str:
    """
    Retrieves the actual path to the user's Documents folder.
    Handles redirected/OneDrive documents folders on Windows via registry lookup.
    """
    if platform.system() == "Windows":
        try:
            import winreg
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders"
            ) as key:
                val, _ = winreg.QueryValueEx(key, "Personal")
                # Expand variables since registry values can contain environment variables like %USERPROFILE%
                return os.path.expandvars(str(val))
        except Exception:
            pass
        
        # Fallbacks for Windows if registry lookup fails
        user_profile = os.environ.get("USERPROFILE")
        if user_profile:
            # Check OneDrive Documents
            onedrive_docs = os.path.join(user_profile, "OneDrive", "Documents")
            if os.path.exists(onedrive_docs):
                return onedrive_docs
            # Check standard Documents
            standard_docs = os.path.join(user_profile, "Documents")
            if os.path.exists(standard_docs):
                return standard_docs
            
    # For macOS/Linux or Windows absolute fallback
    return os.path.expanduser("~/Documents")

def expand_path_vars(path_str: str) -> str:
    """
    Expands custom placeholders and OS environment variables in path string.
    """
    if not path_str:
        return ""
    
    # 1. Expand %DOCUMENTS% custom placeholder
    if "%DOCUMENTS%" in path_str:
        docs = get_documents_path()
        path_str = path_str.replace("%DOCUMENTS%", docs)
        
    # 2. Expand general Windows-style environment variables like %LOCALAPPDATA%
    if platform.system() == "Windows":
        path_str = os.path.expandvars(path_str)
    else:
        # On Linux/macOS, map common Windows environment variables to standard Linux directories
        def repl(match):
            var_name = match.group(1).upper()
            env_map = {
                "LOCALAPPDATA": os.path.expanduser("~/.config"),
                "APPDATA": os.path.expanduser("~/.config"),
                "USERPROFILE": os.path.expanduser("~"),
                "HOMEPATH": os.path.expanduser("~"),
                "HOMEDRIVE": "/",
            }
            val = os.environ.get(var_name)
            if val is not None:
                return val
            return env_map.get(var_name, "")
        
        path_str = re.sub(r"%([^%]+)%", repl, path_str)
        
    # 3. Expand Unix-style environment variables (e.g. $HOME or $XDG_CONFIG_HOME)
    path_str = os.path.expandvars(path_str)
    
    # 4. Expand tilde (~) to user home directory
    path_str = os.path.expanduser(path_str)
    
    # 5. Normalize path separators for the current OS
    path_str = os.path.normpath(path_str)
    
    return path_str

def find_proton_path(steam_appid: int, relative_proton_path: str) -> str:
    """
    On Linux, searches common Steam installation directories to find the Proton compatdata
    prefix folder for the given Steam app ID.
    """
    if platform.system() != "Linux" or not steam_appid or not relative_proton_path:
        return ""
        
    # Standard locations for Steam installations on Linux
    steam_roots = [
        os.path.expanduser("~/.steam/steam"),
        os.path.expanduser("~/.steam/root"),
        os.path.expanduser("~/.local/share/Steam"),
        os.path.expanduser("~/.var/app/com.valvesoftware.Steam/data/Steam")  # Flatpak Steam
    ]
    
    for root in steam_roots:
        # Check if the compatdata directory for the App ID exists
        compat_path = os.path.join(root, "steamapps", "compatdata", str(steam_appid), "pfx", "drive_c")
        if os.path.exists(compat_path):
            # Proton uses backslashes in Windows paths; replace them with forward slashes for Linux
            normalized_rel_path = relative_proton_path.replace("\\", "/")
            target_path = os.path.join(compat_path, normalized_rel_path)
            # If the file exists, or even if the directory exists (so we can create the file), return it
            if os.path.exists(target_path) or os.path.exists(os.path.dirname(target_path)):
                return os.path.normpath(target_path)
                
    return ""

def resolve_game_config_path(file_spec: dict, steam_appid: int = None) -> str:
    """
    Resolves the config path based on the current OS and file specification from games.json.
    """
    current_os = platform.system().lower()
    if current_os == "darwin":
        current_os = "macos"
        
    # On Linux, try Proton resolution first if we have a Steam App ID and relative path
    if current_os == "linux" and steam_appid and file_spec.get("relative_proton_path"):
        proton_path = find_proton_path(steam_appid, file_spec["relative_proton_path"])
        if proton_path:
            return proton_path
            
    # Retrieve path for current platform
    paths = file_spec.get("paths", {})
    raw_path = paths.get(current_os, "")
    
    # If no path is mapped, try to expand windows path as a fallback
    if not raw_path:
        return ""
        
    return expand_path_vars(raw_path)

def get_steam_install_path():
    """Retrieves the Steam installation directory."""
    if platform.system() == "Windows":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as key:
                val, _ = winreg.QueryValueEx(key, "InstallPath")
                return os.path.normpath(str(val))
        except Exception:
            pass
        
        fallbacks = [
            r"C:\Program Files (x86)\Steam",
            r"C:\Program Files\Steam"
        ]
        for fb in fallbacks:
            if os.path.exists(fb):
                return fb
    else: # Linux / macOS common paths
        fallbacks = [
            os.path.expanduser("~/.steam/steam"),
            os.path.expanduser("~/.steam/root"),
            os.path.expanduser("~/.local/share/Steam"),
            os.path.expanduser("~/.var/app/com.valvesoftware.Steam/data/Steam") # Flatpak
        ]
        for fb in fallbacks:
            if os.path.exists(fb):
                return fb
    return None

def get_steam_launch_options(appid: int) -> dict:
    """
    Finds launch options for a given appid in all Steam user profiles.
    Returns a dict: { localconfig_path: launch_options_string }
    """
    steam_path = get_steam_install_path()
    if not steam_path:
        return {}
        
    userdata_path = os.path.join(steam_path, "userdata")
    if not os.path.exists(userdata_path):
        return {}
        
    options = {}
    
    try:
        for user_dir in os.listdir(userdata_path):
            config_file = os.path.join(userdata_path, user_dir, "config", "localconfig.vdf")
            if os.path.exists(config_file):
                try:
                    with open(config_file, "r", encoding="utf-8", errors="ignore") as f:
                        content = f.read()
                    
                    pattern = rf'"{appid}"\s*\{{[^{{}}]*"LaunchOptions"\s*"([^"]*)"[^{{}}]*\}}'
                    match = re.search(pattern, content, re.DOTALL | re.IGNORECASE)
                    
                    if match:
                        options[config_file] = match.group(1)
                    else:
                        options[config_file] = ""
                except Exception as e:
                    print(f"Error reading {config_file}: {e}", file=sys.stderr)
    except Exception as e:
        print(f"Error scanning userdata: {e}", file=sys.stderr)
        
    return options

def set_steam_launch_options_for_path(config_path: str, appid: int, launch_opts: str) -> bool:
    """
    Sets launch options for a given appid in the specified localconfig.vdf file.
    """
    if not config_path or not os.path.exists(config_path):
        return False
        
    try:
        with open(config_path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
            
        appid_pattern = rf'"{appid}"\s*\{{[^{{}}]*\}}'
        appid_match = re.search(appid_pattern, content, re.DOTALL | re.IGNORECASE)
        
        if appid_match:
            section_content = appid_match.group(0)
            if "LaunchOptions" in section_content:
                new_section = re.sub(
                    r'("LaunchOptions"\s*)"([^"]*)"', 
                    rf'\1"{launch_opts}"', 
                    section_content, 
                    flags=re.IGNORECASE
                )
                content = content.replace(section_content, new_section)
            else:
                closing_brace_idx = section_content.rfind("}")
                if closing_brace_idx != -1:
                    inserted = f'\n\t\t\t\t"LaunchOptions"\t\t"{launch_opts}"' + section_content[closing_brace_idx:]
                    new_section = section_content[:closing_brace_idx] + inserted
                    content = content.replace(section_content, new_section)
        else:
            apps_match = re.search(r'"apps"\s*\{', content, re.IGNORECASE)
            if apps_match:
                insert_idx = apps_match.end()
                new_block = f'\n\t\t\t"{appid}"\n\t\t\t{{\n\t\t\t\t"LaunchOptions"\t\t"{launch_opts}"\n\t\t\t}}'
                content = content[:insert_idx] + new_block + content[insert_idx:]
                
        with open(config_path, "w", encoding="utf-8") as f:
            f.write(content)
        return True
    except Exception as e:
        print(f"Error modifying {config_path}: {e}", file=sys.stderr)
        return False


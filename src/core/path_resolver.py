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

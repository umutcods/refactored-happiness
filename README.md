# Refactored Happiness (Game Config Scanner & Optimizer)

A modern, cross-platform Python desktop application designed to scan, safely modify, and optimize game configuration (`.ini`) files. Built using **CustomTkinter** for a premium dark-themed interface and powered by **ConfigUpdater** to guarantee comment and spacing preservation.

---

## Key Features

1. **Modern Dark GUI**: Built with a custom, high-contrast dark theme utilizing `customtkinter` with a mode switcher (Presets vs System Auto-Scan), search filtering, segmented config switches, and highlighted edit indicators.
2. **Graphics & FPS Tuning Dashboard**: Dynamically scans any loaded INI configuration and automatically categorizes graphical settings (Shadows, Light, Textures, Post-Processing, AA, Frame Rate Limits, and VSync) into a simplified tuning interface.
3. **Safety Validation Warnings**: Real-time inputs validation check that prints amber alerts directly under fields when setting unsafe parameters (e.g. shadow map size > 8192, grids to load > 9, VSync disabled physics issues, or FPS caps outside limits) and prompts the user for double-confirmation before saving changes to avoid crashing game engines.
4. **Universal System Auto-Scanner**: Automatically scans local computer registries and filesystems for installed Steam, Epic Games, and GOG Galaxy games.
5. **Fuzzy Config Scanner**: Searches game directories and user profile folders (Documents, AppData, Saved Games) for related `.ini` files using smart, fuzzy keyword name matching.
6. **Safe Comment-Preserving INI Parser**: Powered by `configupdater` with case-preservation options (`optionxform = str`) to ensure that every comment, section block, and formatting whitespace is kept completely intact.
7. **Automated Backup & Restoration**: Automatically creates a `.bak` backup of the original configuration file before making any changes. A "Restore Backup" button allows reverting the file instantly.
8. **Cross-Platform Path Resolver**:
   - **Windows**: Queries the Windows Registry (User Shell Folders) to locate the user's actual Documents folder, resolving redirections and OneDrive paths.
   - **Linux**: Scans common Steam installation paths (Flatpak, system-wide, and local directories) for Proton compatdata folders matching the game's Steam App ID.
9. **Data-Driven Profile Architecture**: A simple `games.json` database maps preset paths and community-curated recommended optimization settings.

---

## Project Structure

```text
├── games.json                 # Data-driven game configuration profiles
├── main.py                    # Application launcher / entrypoint
├── requirements.txt           # Python dependencies
├── src/
│   ├── __init__.py
│   ├── core/
│   │   ├── __init__.py
│   │   ├── auto_scanner.py    # Steam, Epic, GOG installed game registry scanner
│   │   ├── config_manager.py  # Comment-safe parser, backup, and restore logic
│   │   ├── path_resolver.py   # Windows registry & Proton compatibility resolver
│   │   ├── profile_manager.py # JSON profile parser and query interface
│   │   └── validator.py       # Configuration safety validations and graphics classifier
│   └── gui/
│       ├── __init__.py
│       └── app_gui.py         # Modern dark GUI implementation
└── tests/
    ├── __init__.py
    ├── test_config.py         # Unit tests for ConfigManager
    ├── test_resolver.py       # Unit tests for PathResolver
    ├── test_scanner.py        # Unit tests for AutoScanner
    └── test_validator.py      # Unit tests for ConfigValidator
```

---

## Installation & Running Locally

### Prerequisites

- Python 3.10 or higher.

### Steps

1. **Clone the Repository**:
   ```bash
   git clone https://github.com/<your-username>/universal-game-config-optimizer.git
   cd universal-game-config-optimizer
   ```

2. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Run the Application**:
   ```bash
   python main.py
   ```

4. **Run Unit Tests**:
   ```bash
   python -m unittest discover -s tests
   ```

---

## Compiling to a Standalone Executable (.exe)

You can compile the application into a standalone executable (no Python installation required on the client side) using `PyInstaller`.

Run the following command in the project root directory:

### Windows Command Prompt / PowerShell
```bash
pyinstaller --noconfirm --onedir --windowed --name="GameConfigOptimizer" --add-data "games.json;." main.py
```

### Linux Terminal
```bash
pyinstaller --noconfirm --onedir --windowed --name="GameConfigOptimizer" --add-data "games.json:." main.py
```

### Explanation of flags:
- `--windowed` / `-w`: Hides the console terminal window when launching the GUI application.
- `--onedir` / `-D`: Creates a single-directory bundle containing the executable and all shared libraries (recommended for customtkinter to load assets cleanly).
- `--add-data`: Copies `games.json` to the build output directory so the executable can read profiles.
- Compiled outputs will be created under the `dist/GameConfigOptimizer/` directory. Simply run `GameConfigOptimizer.exe` (or the Linux equivalent) to launch the app.

---

## How to Contribute: Adding New Games to `games.json`

The profile system is entirely data-driven. To add support for a new game, edit the `games.json` file. Here is the structure of a game profile:

```json
  {
    "id": "skyrim_se",
    "name": "The Elder Scrolls V: Skyrim Special Edition",
    "steam_appid": 489830,
    "files": [
      {
        "label": "Skyrim Prefs INI",
        "filename": "SkyrimPrefs.ini",
        "relative_proton_path": "users/steamuser/Documents/My Games/Skyrim Special Edition/SkyrimPrefs.ini",
        "paths": {
          "windows": "%DOCUMENTS%\\My Games\\Skyrim Special Edition\\SkyrimPrefs.ini",
          "linux": "~/.steam/steam/steamapps/compatdata/489830/pfx/drive_c/users/steamuser/Documents/My Games/Skyrim Special Edition/SkyrimPrefs.ini",
          "macos": "~/Library/Application Support/Skyrim Special Edition/SkyrimPrefs.ini"
        },
        "recommended_tweaks": [
          {
            "section": "Display",
            "key": "iVSyncPresentInterval",
            "value": "0",
            "description": "Disable VSync to unlock framerate. Set to 1 to lock.",
            "type": "int",
            "options": ["0", "1"]
          }
        ]
      }
    ]
  }
```

### Field Definitions

1. **`id`**: A unique string identifier representing the game (e.g. `fallout_4`).
2. **`name`**: The display name of the game in the sidebar list.
3. **`steam_appid`** *(Optional)*: The Steam App ID. Used on Linux/Steam Deck to dynamically resolve the Proton prefix path even if installed in custom locations.
4. **`files`**: A list of configuration files associated with the game.
   - **`label`**: A friendly label for the file shown in the UI tabs/segmented controls.
   - **`filename`**: The exact target filename (e.g., `user.ini`).
   - **`relative_proton_path`** *(Optional)*: The relative path inside Proton's simulated `C:` drive (i.e. `drive_c/`) starting from the home directories. Common format: `users/steamuser/Documents/...` or `users/steamuser/AppData/Local/...`.
   - **`paths`**: Hardcoded fallbacks/standard locations:
     - `%DOCUMENTS%` maps to the user's active Documents folder.
     - `%LOCALAPPDATA%` maps to the local app data folder.
     - `%APPDATA%` maps to roaming app data folder.
     - `~` maps to the user's home folder.
   - **`recommended_tweaks`** *(Optional)*: A list of community-curated performance or quality tweaks that show up as toggle cards in the UI:
     - **`section`**: The INI section block (e.g., `Display`).
     - **`key`**: The INI option key (e.g., `bBorderLess`).
     - **`value`**: The recommended value to toggle/suggest.
     - **`description`**: A short explanation of what the setting does.
     - **`type`**: The setting type (`bool`, `int`, `float`, or `str`).
     - **`options`** *(Optional)*: An array of values to populate a dropdown menu. If `type` is `bool` and options is omitted or is `["0", "1"]`, the UI renders a sleek Toggle Switch.

---

## License

This project is licensed under the MIT License. Feel free to use, modify, and distribute it.

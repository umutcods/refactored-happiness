import os
import unittest
import shutil
import tempfile
from src.core.auto_scanner import AutoScanner

class TestAutoScanner(unittest.TestCase):
    def setUp(self):
        # Create temp folder structures representing Steam/Epic directories for mocking
        self.test_dir = tempfile.mkdtemp()
        
        # Patch load_profiles to only load local json, avoiding network requests during tests
        from unittest.mock import patch
        import json
        def mock_load_profiles(instance):
            instance.cloud_sync_success = False
            if os.path.exists(instance.json_path):
                try:
                    with open(instance.json_path, "r", encoding="utf-8") as f:
                        instance.profiles = json.load(f)
                except Exception:
                    instance.profiles = []
            else:
                instance.profiles = []
        self.patcher = patch('src.core.profile_manager.ProfileManager.load_profiles', mock_load_profiles)
        self.patcher.start()
        
        # 1. Create Mock Steam library structure
        self.steam_dir = os.path.join(self.test_dir, "Steam")
        self.steamapps = os.path.join(self.steam_dir, "steamapps")
        self.common = os.path.join(self.steamapps, "common")
        self.skyrim_install = os.path.join(self.common, "Skyrim")
        
        os.makedirs(self.skyrim_install, exist_ok=True)
        
        # Write libraryfolders.vdf
        vdf_content = (
            '"libraryfolders"\n'
            '{\n'
            '\t"0"\n'
            '\t{\n'
            f'\t\t"path"\t\t"{self.steam_dir.replace("\\", "\\\\")}"\n'
            '\t}\n'
            '}\n'
        )
        with open(os.path.join(self.steamapps, "libraryfolders.vdf"), "w", encoding="utf-8") as f:
            f.write(vdf_content)
            
        # Write appmanifest_489830.acf
        acf_content = (
            '"AppState"\n'
            '{\n'
            '\t"appid"\t\t"489830"\n'
            '\t"name"\t\t"The Elder Scrolls V: Skyrim Special Edition"\n'
            '\t"installdir"\t\t"Skyrim"\n'
            '}\n'
        )
        with open(os.path.join(self.steamapps, "appmanifest_489830.acf"), "w", encoding="utf-8") as f:
            f.write(acf_content)
            
        # Create mock Skyrim INIs inside installation
        with open(os.path.join(self.skyrim_install, "Skyrim_default.ini"), "w") as f:
            f.write("[General]\nsLanguage=ENGLISH\n")
            
        # 2. Create Mock user Documents directory
        self.docs_dir = os.path.join(self.test_dir, "Documents")
        self.my_games = os.path.join(self.docs_dir, "My Games")
        self.skyrim_user_dir = os.path.join(self.my_games, "Skyrim Special Edition")
        
        os.makedirs(self.skyrim_user_dir, exist_ok=True)
        
        with open(os.path.join(self.skyrim_user_dir, "SkyrimPrefs.ini"), "w") as f:
            f.write("[Display]\nbFull Screen=1\n")

    def tearDown(self):
        self.patcher.stop()
        shutil.rmtree(self.test_dir)

    def test_vdf_parser(self):
        # Verify the regex VDF parser works
        vdf_path = os.path.join(self.steamapps, "libraryfolders.vdf")
        libraries = AutoScanner._parse_libraryfolders_vdf(vdf_path)
        self.assertEqual(len(libraries), 1)
        self.assertEqual(os.path.normpath(libraries[0]), os.path.normpath(self.steam_dir))

    def test_acf_parser(self):
        # Verify parser extracts app metadata correctly
        acf_path = os.path.join(self.steamapps, "appmanifest_489830.acf")
        game_info = AutoScanner._parse_acf(acf_path, self.steamapps)
        self.assertIsNotNone(game_info)
        self.assertEqual(game_info["name"], "The Elder Scrolls V: Skyrim Special Edition")
        self.assertEqual(game_info["appid"], 489830)
        self.assertEqual(os.path.normpath(game_info["install_path"]), os.path.normpath(self.skyrim_install))

    def test_find_ini_files(self):
        # Mock Documents path resolution by monkey patching get_documents_path
        import src.core.auto_scanner as auto_scanner
        original_docs_fn = auto_scanner.get_documents_path
        auto_scanner.get_documents_path = lambda: self.docs_dir
        
        try:
            # Should scan both Skyrim install dir and Documents/My Games/Skyrim Special Edition
            ini_files = AutoScanner.find_ini_files("The Elder Scrolls V: Skyrim Special Edition", self.skyrim_install)
            
            # Map paths to base names for verification
            basenames = [os.path.basename(p) for p in ini_files]
            self.assertIn("Skyrim_default.ini", basenames)
            self.assertIn("SkyrimPrefs.ini", basenames)
        finally:
            auto_scanner.get_documents_path = original_docs_fn

    def test_scanned_game_label_deduplication(self):
        # Mock GUI elements to test label deduplication in select_scanned_game without launching window
        from src.gui.app_gui import GameConfigApp
        from unittest.mock import patch
        
        with patch.object(GameConfigApp, 'setup_layout'), \
             patch.object(GameConfigApp, 'populate_game_list'), \
             patch.object(GameConfigApp, 'show_welcome_view'), \
             patch.object(GameConfigApp, 'select_game') as mock_select_game:
             
            app = GameConfigApp()
            app.withdraw() # Withdraw window if initialized
            
            # Scanned game with identical filenames in different paths
            mock_game = {
                "name": "Test Game",
                "ini_files": [
                    "C:/games/TestGame/Engine.ini",
                    "C:/games/TestGame/Config/Engine.ini",
                    "C:/games/TestGame/Saved/Config/Engine.ini"
                ]
            }
            
            app.select_scanned_game(mock_game)
            
            self.assertTrue(mock_select_game.called)
            profile = mock_select_game.call_args[0][0]
            
            files = profile["files"]
            self.assertEqual(len(files), 3)
            
            labels = [f["label"] for f in files]
            
            # Verify they are unique and descriptive
            self.assertEqual(len(set(labels)), 3)
            self.assertTrue(any("Engine.ini (TestGame)" in l for l in labels))
            self.assertTrue(any("Engine.ini (Config)" in l for l in labels))
            self.assertTrue(any("Engine.ini (Saved/Config)" in l for l in labels))

if __name__ == "__main__":
    unittest.main()

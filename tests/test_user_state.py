import os
import unittest
from unittest.mock import patch
import tempfile
import shutil
import json

from src.gui.app_gui import GameConfigApp

class TestUserState(unittest.TestCase):
    def setUp(self):
        # Create a temp folder for state testing
        self.test_dir = tempfile.mkdtemp()
        
        # Patch load_profiles to only load local json, avoiding network requests during tests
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
        
    def tearDown(self):
        self.patcher.stop()
        shutil.rmtree(self.test_dir)

    @patch("src.gui.app_gui.GameConfigApp.get_user_state_path")
    @patch("src.gui.app_gui.GameConfigApp.setup_layout")
    @patch("src.gui.app_gui.GameConfigApp.populate_game_list")
    @patch("src.gui.app_gui.GameConfigApp.show_welcome_view")
    def test_save_and_load_user_state(self, mock_welcome, mock_populate, mock_setup, mock_get_path):
        # Setup mock user state file path
        state_file = os.path.join(self.test_dir, "user_state.json")
        mock_get_path.return_value = state_file
        
        # Initialize app
        app = GameConfigApp()
        app.withdraw()
        
        # Initial values (no state file exists yet)
        self.assertTrue(app.show_intro)
        self.assertEqual(app.custom_paths, {})
        
        # Modify preferences and custom paths
        app.show_intro = False
        app.custom_paths = {
            "cyberpunk_2077": {
                0: "C:/path/to/gameUserSettings.ini"
            }
        }
        
        # Save state
        app.save_user_state()
        self.assertTrue(os.path.exists(state_file))
        
        # Verify JSON content
        with open(state_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        self.assertFalse(data["show_intro"])
        self.assertIn("cyberpunk_2077", data["custom_paths"])
        self.assertEqual(data["custom_paths"]["cyberpunk_2077"]["0"], "C:/path/to/gameUserSettings.ini")
        
        # Re-initialize another app instance and load state
        app2 = GameConfigApp()
        app2.withdraw()
        
        # Verify that it loaded correctly
        self.assertFalse(app2.show_intro)
        # Verify custom_paths key is integer (not string "0" from JSON serialization)
        self.assertIn("cyberpunk_2077", app2.custom_paths)
        self.assertIn(0, app2.custom_paths["cyberpunk_2077"])
        self.assertEqual(app2.custom_paths["cyberpunk_2077"][0], "C:/path/to/gameUserSettings.ini")

if __name__ == "__main__":
    unittest.main()

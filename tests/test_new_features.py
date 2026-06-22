import unittest
from unittest.mock import patch, MagicMock
import os
from src.core.validator import ConfigValidator
from src.gui.app_gui import GameConfigApp

class TestNewFeatures(unittest.TestCase):
    
    def test_dynamic_key_metadata_descriptions(self):
        # 1. Test key in hardcoded VALIDATION_RULES
        meta_grid = ConfigValidator.get_key_metadata("uGridsToLoad")
        self.assertEqual(meta_grid["label"], "Grids To Load")
        self.assertIn("distance of active world cells", meta_grid["description"])
        
        # 2. Test unknown toggle setting starting with 'b'
        meta_blur = ConfigValidator.get_key_metadata("bUseMotionBlur")
        self.assertEqual(meta_blur["label"], "Use Motion Blur")
        self.assertIn("Applies blur to screen movement", meta_blur["description"])
        self.assertIn("Toggle setting", meta_blur["description"])
        
        # 3. Test unknown float setting starting with 'f' and matching FOV keyword
        meta_fov = ConfigValidator.get_key_metadata("fRenderFov")
        self.assertEqual(meta_fov["label"], "Render Fov")
        self.assertIn("Field of View", meta_fov["description"])
        self.assertIn("Floating-point", meta_fov["description"])
        
        # 4. Test completely unrecognized setting with no keywords or prefixes
        meta_unknown = ConfigValidator.get_key_metadata("customSecretConfigOption")
        self.assertEqual(meta_unknown["label"], "Custom Secret Config Option")
        self.assertEqual(meta_unknown["description"], "General configuration setting for 'Custom Secret Config Option'.")

    @patch("platform.system")
    def test_scan_shader_caches_windows(self, mock_system):
        mock_system.return_value = "Windows"
        
        with patch.dict(os.environ, {"LOCALAPPDATA": "C:\\MockLocal", "APPDATA": "C:\\MockRoaming"}):
            with patch("os.path.exists") as mock_exists, \
                 patch("os.walk") as mock_walk:
                 
                mock_exists.return_value = True
                # Mock walk to return an empty folder list to avoid real FS scan
                mock_walk.return_value = [("C:\\MockLocal\\Microsoft\\D3DSCache", [], [])]
                
                with patch('src.core.profile_manager.ProfileManager.load_profiles'):
                    app = GameConfigApp()
                    app.withdraw()
                    
                    stats = app.scan_shader_caches()
                    
                    # Verify structure has scanned DirectX and GPU cache entries
                    self.assertIn("DirectX Shader Cache", stats)
                    self.assertEqual(stats["DirectX Shader Cache"]["path"], "C:\\MockLocal\\Microsoft\\D3DSCache")
                    self.assertEqual(stats["DirectX Shader Cache"]["size_bytes"], 0)
                    self.assertEqual(stats["DirectX Shader Cache"]["files"], 0)

    @patch("src.core.profile_manager.ProfileManager.load_profiles")
    def test_scanned_game_preset_and_tweaks_merge(self, mock_load):
        from src.gui.app_gui import GameConfigApp
        
        app = GameConfigApp()
        app.withdraw()
        
        # Populate profiles manually to ensure consistency
        app.profile_manager.profiles = [
            {
                "id": "witcher_3",
                "name": "The Witcher 3: Wild Hunt",
                "steam_appid": 292030,
                "presets": {
                    "Max Performance": [{"section": "Graphics", "key": "LimitFPS", "value": "60"}]
                },
                "files": [
                    {
                        "label": "Witcher 3 Settings",
                        "filename": "user.settings",
                        "recommended_tweaks": [
                            {
                                "section": "Graphics",
                                "key": "LimitFPS",
                                "value": "60",
                                "description": "Sets the cap",
                                "type": "int",
                                "options": ["0", "60"]
                            }
                        ]
                    }
                ]
            }
        ]
        
        # Scenario 1: Select scanned game matching Steam App ID
        game_scan = {
            "name": "Witcher 3",
            "appid": 292030,
            "install_path": "C:\\Games\\Witcher3",
            "source": "Steam",
            "ini_files": ["C:\\Users\\Mock\\Documents\\The Witcher 3\\user.settings"]
        }
        
        app.select_scanned_game(game_scan)
        
        self.assertIsNotNone(app.current_game)
        self.assertEqual(app.current_game["name"], "Witcher 3")
        self.assertEqual(app.current_game["presets"], {
            "Max Performance": [{"section": "Graphics", "key": "LimitFPS", "value": "60"}]
        })
        self.assertEqual(len(app.current_game["files"]), 1)
        self.assertEqual(app.current_game["files"][0]["recommended_tweaks"], [
            {
                "section": "Graphics",
                "key": "LimitFPS",
                "value": "60",
                "description": "Sets the cap",
                "type": "int",
                "options": ["0", "60"]
            }
        ])

if __name__ == "__main__":
    unittest.main()

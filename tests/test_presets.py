import unittest
from unittest.mock import patch, MagicMock
from src.gui.app_gui import GameConfigApp

class TestPresetFormatting(unittest.TestCase):
    
    @patch("src.gui.app_gui.GameConfigApp.setup_layout")
    @patch("src.gui.app_gui.GameConfigApp.populate_game_list")
    @patch("src.gui.app_gui.GameConfigApp.show_welcome_view")
    @patch("src.gui.app_gui.GameConfigApp.load_user_state")
    @patch("src.gui.app_gui.GameConfigApp.refresh_tweaks_view")
    @patch("src.gui.app_gui.GameConfigApp.refresh_graphics_view")
    @patch("src.gui.app_gui.GameConfigApp.refresh_advanced_view")
    @patch("src.gui.app_gui.GameConfigApp.check_save_button_state")
    @patch("src.gui.app_gui.messagebox.askyesno")
    def test_apply_preset_boolean_formatting(self, mock_askyesno, mock_check_save, mock_ref_adv, mock_ref_graph, mock_ref_tweak, mock_load_state, mock_welcome, mock_populate, mock_setup):
        # We want to check that boolean strings (true/false, yes/no, on/off) are formatted
        # correctly based on the target value, without being inverted.
        
        # Patch load_profiles to avoid network calls
        with patch('src.core.profile_manager.ProfileManager.load_profiles') as mock_load_profiles:
            app = GameConfigApp()
            app.withdraw()
            
            app.current_game = {"name": "Test Game"}
            app.config_data = {
                "Display": {
                    "bmotionblur": "false",       # Should change to "True" when target is true, "False" when target is false
                    "bdo_depth_of_field": "off",   # Should change to "On" when target is true, "Off" when target is false
                    "busevsync": "no",            # Should change to "Yes" when target is true, "No" when target is false
                    "iVSyncPresentInterval": "0"  # Unrecognized format, should change directly to target string ("1" or "0")
                }
            }
            app.pending_changes = {}
            
            # Mock confirmation to return True
            mock_askyesno.return_value = True
            
            # --- Test 1: Apply "Visual Quality" Preset (Motion blur target "1" = True, VSync target "1" = True) ---
            app.apply_preset("Visual Quality")
            
            # Check results
            display_config = app.config_data["Display"]
            self.assertEqual(display_config["bmotionblur"], "True")
            self.assertEqual(display_config["bdo_depth_of_field"], "On")
            self.assertEqual(display_config["busevsync"], "Yes")
            self.assertEqual(display_config["iVSyncPresentInterval"], "1")
            
            # --- Test 2: Apply "Max Performance" Preset (Motion blur target "0" = False, VSync target "0" = False) ---
            app.config_data = {
                "Display": {
                    "bmotionblur": "True",
                    "bdo_depth_of_field": "On",
                    "busevsync": "Yes",
                    "iVSyncPresentInterval": "1"
                }
            }
            app.pending_changes = {}
            app.apply_preset("Max Performance")
            
            display_config = app.config_data["Display"]
            self.assertEqual(display_config["bmotionblur"], "False")
            self.assertEqual(display_config["bdo_depth_of_field"], "Off")
            self.assertEqual(display_config["busevsync"], "No")
            self.assertEqual(display_config["iVSyncPresentInterval"], "0")

if __name__ == "__main__":
    unittest.main()

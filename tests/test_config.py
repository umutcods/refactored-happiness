import os
import unittest
import shutil
from src.core.config_manager import ConfigManager

class TestConfigOperations(unittest.TestCase):
    def setUp(self):
        # Create a temp directory for test files
        self.test_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "temp_test")
        os.makedirs(self.test_dir, exist_ok=True)
        
        self.source_ini = os.path.join(self.test_dir, "test.ini")
        self.content = (
            "# Top level comment\n"
            "\n"
            "[Display]\n"
            "# VSync controls\n"
            "iVSyncPresentInterval = 1\n"
            "bBorderLess = 0\n"
            "\n"
            "[Gameplay]\n"
            "bShowFloatingQuestMarkers = 1\n"
        )
        with open(self.source_ini, "w", encoding="utf-8") as f:
            f.write(self.content)

    def tearDown(self):
        # Clean up temp files
        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir)

    def test_read_config(self):
        config = ConfigManager.load_config_dict(self.source_ini)
        self.assertIn("Display", config)
        self.assertEqual(config["Display"]["iVSyncPresentInterval"], "1")
        self.assertEqual(config["Display"]["bBorderLess"], "0")
        self.assertEqual(config["Gameplay"]["bShowFloatingQuestMarkers"], "1")

    def test_apply_changes_and_comment_preservation(self):
        changes = {
            "Display": {
                "iVSyncPresentInterval": "0",
                "new_key": "42"
            },
            "General": {
                "uGridsToLoad": "7"
            }
        }
        
        # Apply changes
        success = ConfigManager.apply_changes(self.source_ini, changes)
        self.assertTrue(success)
        
        # Verify backup was created
        self.assertTrue(ConfigManager.backup_exists(self.source_ini))
        
        # Load modified content as raw text to inspect comments
        with open(self.source_ini, "r", encoding="utf-8") as f:
            raw_text = f.read()
            
        # Verify comments are preserved
        self.assertIn("# Top level comment", raw_text)
        self.assertIn("# VSync controls", raw_text)
        
        # Verify new keys and updated keys
        self.assertIn("iVSyncPresentInterval = 0", raw_text)
        self.assertIn("new_key = 42", raw_text)
        self.assertIn("[General]", raw_text)
        self.assertIn("uGridsToLoad = 7", raw_text)

    def test_restore_backup(self):
        # 1. Modify file (which triggers backup)
        changes = {"Display": {"iVSyncPresentInterval": "0"}}
        ConfigManager.apply_changes(self.source_ini, changes)
        
        self.assertTrue(ConfigManager.backup_exists(self.source_ini))
        
        # 2. Verify it was modified
        config = ConfigManager.load_config_dict(self.source_ini)
        self.assertEqual(config["Display"]["iVSyncPresentInterval"], "0")
        
        # 3. Restore backup
        success = ConfigManager.restore_backup(self.source_ini)
        self.assertTrue(success)
        
        # 4. Verify file reverted to original state
        with open(self.source_ini, "r", encoding="utf-8") as f:
            restored_text = f.read()
        self.assertEqual(restored_text, self.content)
        
        # 5. Verify backup file was removed
        self.assertFalse(ConfigManager.backup_exists(self.source_ini))

    def test_headerless_config(self):
        headerless_ini = os.path.join(self.test_dir, "headerless.ini")
        content = (
            "# This is a headerless config\n"
            "ApplicationPath=ReadyOrNot.exe\n"
            "bUseSteam=1\n"
        )
        with open(headerless_ini, "w", encoding="utf-8") as f:
            f.write(content)
            
        # 1. Read it
        config = ConfigManager.load_config_dict(headerless_ini)
        self.assertIn("root", config)
        self.assertEqual(config["root"]["ApplicationPath"], "ReadyOrNot.exe")
        self.assertEqual(config["root"]["bUseSteam"], "1")
        
        # 2. Modify it
        changes = {
            "root": {
                "bUseSteam": "0",
                "NewOption": "Enabled"
            }
        }
        success = ConfigManager.apply_changes(headerless_ini, changes)
        self.assertTrue(success)
        
        # 3. Read raw file and check that no [root] section header exists
        with open(headerless_ini, "r", encoding="utf-8") as f:
            raw_text = f.read()
            
        self.assertNotIn("[root]", raw_text)
        self.assertIn("# This is a headerless config", raw_text)
        self.assertIn("ApplicationPath=ReadyOrNot.exe", raw_text)
        self.assertIn("bUseSteam = 0", raw_text)
        self.assertIn("NewOption = Enabled", raw_text)

    def test_json_config(self):
        json_file = os.path.join(self.test_dir, "test.json")
        content = {
            "GRAPHICS": {
                "VSYNC": True,
                "SHADOW_QUALITY": 3
            },
            "USER": {
                "NAME": "test_player"
            }
        }
        import json
        with open(json_file, "w", encoding="utf-8") as f:
            json.dump(content, f)
            
        # 1. Load config
        config = ConfigManager.load_config_dict(json_file)
        self.assertIn("GRAPHICS", config)
        self.assertEqual(config["GRAPHICS"]["VSYNC"], "True")
        self.assertEqual(config["GRAPHICS"]["SHADOW_QUALITY"], "3")
        self.assertEqual(config["USER"]["NAME"], "test_player")
        
        # 2. Modify config
        changes = {
            "GRAPHICS": {
                "VSYNC": "false",
                "SHADOW_QUALITY": "1"
            },
            "USER": {
                "NAME": "new_player"
            }
        }
        success = ConfigManager.apply_changes(json_file, changes)
        self.assertTrue(success)
        
        # 3. Read back and check types
        with open(json_file, "r", encoding="utf-8") as f:
            data = json.load(f)
            
        self.assertEqual(data["GRAPHICS"]["VSYNC"], False)
        self.assertEqual(data["GRAPHICS"]["SHADOW_QUALITY"], 1)
        self.assertEqual(data["USER"]["NAME"], "new_player")

if __name__ == "__main__":
    unittest.main()

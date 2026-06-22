import os
import unittest
import tempfile
import shutil
from src.core.path_resolver import get_steam_launch_options, set_steam_launch_options_for_path

class TestSteamLaunchOptions(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        
    def tearDown(self):
        shutil.rmtree(self.test_dir)

    def test_get_launch_options(self):
        # 1. Mock localconfig.vdf content
        content = (
            '"UserLocalConfigStore"\n'
            '{\n'
            '\t"Software"\n'
            '\t{\n'
            '\t\t"Valve"\n'
            '\t\t{\n'
            '\t\t\t"Steam"\n'
            '\t\t\t{\n'
            '\t\t\t\t"apps"\n'
            '\t\t\t\t{\n'
            '\t\t\t\t\t"489830"\n'
            '\t\t\t\t\t{\n'
            '\t\t\t\t\t\t"PlayTime"\t\t"12345"\n'
            '\t\t\t\t\t\t"LaunchOptions"\t\t"-high -novid"\n'
            '\t\t\t\t\t}\n'
            '\t\t\t\t\t"292030"\n'
            '\t\t\t\t\t{\n'
            '\t\t\t\t\t\t"PlayTime"\t\t"54321"\n'
            '\t\t\t\t\t}\n'
            '\t\t\t\t}\n'
            '\t\t\t}\n'
            '\t\t}\n'
            '\t}\n'
            '}\n'
        )
        
        # We need to simulate the directory structure of Steam userdata
        # userdata/<user_id>/config/localconfig.vdf
        user_dir = os.path.join(self.test_dir, "userdata", "12345678")
        config_dir = os.path.join(user_dir, "config")
        os.makedirs(config_dir, exist_ok=True)
        
        vdf_path = os.path.join(config_dir, "localconfig.vdf")
        with open(vdf_path, "w", encoding="utf-8") as f:
            f.write(content)
            
        # Mock get_steam_install_path to return self.test_dir
        import src.core.path_resolver as path_resolver
        original_get_steam_path = path_resolver.get_steam_install_path
        path_resolver.get_steam_install_path = lambda: self.test_dir
        
        try:
            # Test getting launch options for Skyrim (489830)
            opts = get_steam_launch_options(489830)
            self.assertIn(vdf_path, opts)
            self.assertEqual(opts[vdf_path], "-high -novid")
            
            # Test getting launch options for Witcher 3 (292030), which has no LaunchOptions
            opts_none = get_steam_launch_options(292030)
            self.assertIn(vdf_path, opts_none)
            self.assertEqual(opts_none[vdf_path], "")
            
            # Test getting launch options for non-existent app ID
            opts_missing = get_steam_launch_options(999999)
            self.assertIn(vdf_path, opts_missing)
            self.assertEqual(opts_missing[vdf_path], "")
            
        finally:
            path_resolver.get_steam_install_path = original_get_steam_path

    def test_set_launch_options_existing(self):
        content = (
            '"UserLocalConfigStore"\n'
            '{\n'
            '\t"apps"\n'
            '\t{\n'
            '\t\t"489830"\n'
            '\t\t{\n'
            '\t\t\t"LaunchOptions"\t\t"-high"\n'
            '\t\t}\n'
            '\t}\n'
            '}\n'
        )
        vdf_path = os.path.join(self.test_dir, "localconfig.vdf")
        with open(vdf_path, "w", encoding="utf-8") as f:
            f.write(content)
            
        # Update existing options
        success = set_steam_launch_options_for_path(vdf_path, 489830, "-high -novid -fullscreen")
        self.assertTrue(success)
        
        with open(vdf_path, "r", encoding="utf-8") as f:
            new_content = f.read()
            
        self.assertIn('"-high -novid -fullscreen"', new_content)
        self.assertNotIn('"-high"', new_content.replace('"-high -novid -fullscreen"', ""))

    def test_set_launch_options_new_key_in_existing_app(self):
        content = (
            '"UserLocalConfigStore"\n'
            '{\n'
            '\t"apps"\n'
            '\t{\n'
            '\t\t"489830"\n'
            '\t\t{\n'
            '\t\t\t"PlayTime"\t\t"12345"\n'
            '\t\t}\n'
            '\t}\n'
            '}\n'
        )
        vdf_path = os.path.join(self.test_dir, "localconfig.vdf")
        with open(vdf_path, "w", encoding="utf-8") as f:
            f.write(content)
            
        success = set_steam_launch_options_for_path(vdf_path, 489830, "-novid")
        self.assertTrue(success)
        
        with open(vdf_path, "r", encoding="utf-8") as f:
            new_content = f.read()
            
        self.assertIn('"LaunchOptions"', new_content)
        self.assertIn('"-novid"', new_content)

    def test_set_launch_options_new_app_block(self):
        content = (
            '"UserLocalConfigStore"\n'
            '{\n'
            '\t"apps"\n'
            '\t{\n'
            '\t}\n'
            '}\n'
        )
        vdf_path = os.path.join(self.test_dir, "localconfig.vdf")
        with open(vdf_path, "w", encoding="utf-8") as f:
            f.write(content)
            
        success = set_steam_launch_options_for_path(vdf_path, 489830, "-novid")
        self.assertTrue(success)
        
        with open(vdf_path, "r", encoding="utf-8") as f:
            new_content = f.read()
            
        self.assertIn('"489830"', new_content)
        self.assertIn('"LaunchOptions"', new_content)
        self.assertIn('"-novid"', new_content)

if __name__ == "__main__":
    unittest.main()

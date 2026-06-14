import unittest
from src.core.validator import ConfigValidator

class TestConfigValidator(unittest.TestCase):
    def test_friendly_label(self):
        self.assertEqual(ConfigValidator.get_friendly_label("bFullScreen"), "Full Screen")
        self.assertEqual(ConfigValidator.get_friendly_label("iVSyncPresentInterval"), "Vsync Present Interval")
        self.assertEqual(ConfigValidator.get_friendly_label("shadow_resolution"), "Shadow Resolution")

    def test_classify_key(self):
        # Category classification checks
        self.assertEqual(ConfigValidator.classify_key("iVSyncPresentInterval"), "FPS & Display")
        self.assertEqual(ConfigValidator.classify_key("fMaxFps"), "FPS & Display")
        self.assertEqual(ConfigValidator.classify_key("iShadowMapResolution"), "Shadows & Light")
        self.assertEqual(ConfigValidator.classify_key("uGridsToLoad"), "Textures & Details")
        self.assertEqual(ConfigValidator.classify_key("bMotionBlur"), "Post-Process & AA")
        self.assertIsNone(ConfigValidator.classify_key("someRandomGameOption"))

    def test_validate_value_warnings(self):
        # 1. Grids to load checks
        # Valid
        self.assertEqual(ConfigValidator.validate_value("uGridsToLoad", "5"), "")
        # Too low
        self.assertNotEqual(ConfigValidator.validate_value("uGridsToLoad", "4"), "")
        # Too high
        self.assertNotEqual(ConfigValidator.validate_value("uGridsToLoad", "11"), "")
        # Non-numeric
        self.assertEqual(ConfigValidator.validate_value("uGridsToLoad", "abc"), "Invalid: Value must be a number.")
        
        # 2. VSync options checks
        self.assertEqual(ConfigValidator.validate_value("iVSyncPresentInterval", "1"), "")
        self.assertNotEqual(ConfigValidator.validate_value("iVSyncPresentInterval", "3"), "")

        # 3. Shadow resolution checks
        self.assertEqual(ConfigValidator.validate_value("iShadowMapResolution", "2048"), "")
        self.assertNotEqual(ConfigValidator.validate_value("iShadowMapResolution", "16384"), "")

if __name__ == "__main__":
    unittest.main()

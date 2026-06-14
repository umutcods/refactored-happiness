import os
import unittest
import platform
from src.core.path_resolver import get_documents_path, expand_path_vars, resolve_game_config_path

class TestPathResolver(unittest.TestCase):
    def test_get_documents_path(self):
        docs_path = get_documents_path()
        self.assertIsNotNone(docs_path)
        self.assertTrue(isinstance(docs_path, str))
        self.assertTrue(len(docs_path) > 0)
        
        # On Windows, verify it points to a directory that exists
        if platform.system() == "Windows":
            self.assertTrue(os.path.isdir(docs_path))

    def test_expand_path_vars(self):
        # Test %DOCUMENTS% expansion
        expanded_doc = expand_path_vars("%DOCUMENTS%/test_file.ini")
        docs_path = get_documents_path()
        self.assertEqual(expanded_doc, os.path.normpath(os.path.join(docs_path, "test_file.ini")))
        
        # Test environment expansion on current OS
        if platform.system() == "Windows":
            test_path = "%USERPROFILE%\\test_subdir"
            expanded = expand_path_vars(test_path)
            expected = os.path.normpath(os.path.expandvars(test_path))
            self.assertEqual(expanded, expected)
        else:
            test_path = "~/.config/test_subdir"
            expanded = expand_path_vars(test_path)
            expected = os.path.normpath(os.path.expanduser(test_path))
            self.assertEqual(expanded, expected)

    def test_resolve_game_config_path(self):
        # Mock a file spec from games.json
        file_spec = {
            "label": "Test INI",
            "filename": "test.ini",
            "paths": {
                "windows": "%DOCUMENTS%\\My Games\\TestGame\\test.ini",
                "linux": "~/.config/TestGame/test.ini",
                "macos": "~/Library/Application Support/TestGame/test.ini"
            }
        }
        
        resolved = resolve_game_config_path(file_spec)
        self.assertTrue(isinstance(resolved, str))
        
        # Verify it expanded correctly depending on system
        current_os = platform.system().lower()
        if current_os == "windows":
            self.assertIn("My Games", resolved)
            self.assertIn("TestGame", resolved)
        elif current_os == "linux":
            self.assertIn(".config", resolved)

if __name__ == "__main__":
    unittest.main()

import unittest
from unittest.mock import patch, MagicMock
from src.core.hardware_detector import HardwareDetector

class TestHardwareDetector(unittest.TestCase):
    
    @patch("platform.system")
    @patch("os.cpu_count")
    def test_get_system_specs_windows(self, mock_cpu_count, mock_system):
        mock_system.return_value = "Windows"
        mock_cpu_count.return_value = 8
        
        mock_winreg = MagicMock()
        with patch.dict("sys.modules", {"winreg": mock_winreg}):
            cpu_key = MagicMock()
            cpu_key.__enter__.return_value = "cpu_key"
            
            gpu_key = MagicMock()
            gpu_key.__enter__.return_value = "class_key"
            
            subkey_mock = MagicMock()
            subkey_mock.__enter__.return_value = "0000_key"
            
            # Setup OpenKey to return appropriate mock key context managers
            def open_key_side_effect(hkey, path):
                if "CentralProcessor" in path:
                    return cpu_key
                elif "Class" in path:
                    return gpu_key
                elif path == "0000":
                    return subkey_mock
                raise FileNotFoundError()
                
            mock_winreg.OpenKey.side_effect = open_key_side_effect
            
            # EnumKey returns subkeys, we will return '0000' on first iteration, then raise OSError to break the loop
            mock_winreg.EnumKey.side_effect = ["0000", OSError("No more keys")]
            
            # QueryValueEx behavior for CPU and GPU keys:
            def query_side_effect(key, value_name):
                if key == "cpu_key" and value_name == "ProcessorNameString":
                    return ("Intel Core i7-10700K CPU @ 3.80GHz", None)
                elif key == "0000_key":
                    if value_name == "DriverDesc":
                        return ("NVIDIA GeForce RTX 3080", None)
                    if value_name == "HardwareInformation.qwMemorySize":
                        return (10 * (1024**3), None)
                raise FileNotFoundError()
                
            mock_winreg.QueryValueEx.side_effect = query_side_effect
            
            cores, cpu, gpu, vram = HardwareDetector.get_system_specs()
            
            self.assertEqual(cores, 8)
            self.assertEqual(cpu, "Intel Core i7-10700K CPU @ 3.80GHz")
            self.assertEqual(gpu, "NVIDIA GeForce RTX 3080")
            self.assertAlmostEqual(vram, 10.0)

    @patch("platform.system")
    @patch("subprocess.check_output")
    @patch("os.cpu_count")
    def test_get_system_specs_darwin(self, mock_cpu_count, mock_check_output, mock_system):
        mock_system.return_value = "Darwin"
        mock_cpu_count.return_value = 10
        
        # Mock sysctl and system_profiler commands
        def check_output_side_effect(cmd, *args, **kwargs):
            if "sysctl" in cmd:
                return "Apple M1 Pro"
            elif "SPDisplaysDataType" in cmd:
                return (
                    "Graphics/Displays:\n"
                    "    Apple M1 Pro:\n"
                    "      Chipset Model: Apple M1 Pro\n"
                    "      VRAM (Total): 16 GB\n"
                )
            return ""
            
        mock_check_output.side_effect = check_output_side_effect
        
        cores, cpu, gpu, vram = HardwareDetector.get_system_specs()
        
        self.assertEqual(cores, 10)
        self.assertEqual(cpu, "Apple M1 Pro")
        self.assertEqual(gpu, "Apple M1 Pro")
        self.assertEqual(vram, 16.0)

    @patch("platform.system")
    @patch("subprocess.check_output")
    @patch("os.cpu_count")
    def test_get_system_specs_linux(self, mock_cpu_count, mock_check_output, mock_system):
        mock_system.return_value = "Linux"
        mock_cpu_count.return_value = 12
        
        # Mock /proc/cpuinfo file reading
        cpuinfo_content = "processor\t: 0\nmodel name\t: AMD Ryzen 5 5600X 6-Core Processor\n"
        with patch("builtins.open", unittest.mock.mock_open(read_data=cpuinfo_content)):
            
            # Mock lspci output
            def check_output_side_effect(cmd, *args, **kwargs):
                if "prefetchable" in cmd:
                    return "Memory at d0000000 (64-bit, prefetchable) [size=256M]\nMemory at e0000000 (64-bit, prefetchable) [size=12G]"
                elif "lspci" in cmd:
                    return "01:00.0 VGA compatible controller: Advanced Micro Devices, Inc. [AMD/ATI] Navi 22 [Radeon RX 6700 XT]"
                return ""
                
            mock_check_output.side_effect = check_output_side_effect
            
            cores, cpu, gpu, vram = HardwareDetector.get_system_specs()
            
            self.assertEqual(cores, 12)
            self.assertEqual(cpu, "AMD Ryzen 5 5600X 6-Core Processor")
            self.assertIn("Radeon RX 6700 XT", gpu)
            # 12G size in prefetchable maps to 12.0 GB VRAM (plus 256M = 12.25 GB)
            self.assertTrue(vram >= 12.0)

if __name__ == "__main__":
    unittest.main()

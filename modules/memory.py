"""
Memory (RAM) information collector for cross-platform hardware detection.
"""
import platform
import os
import re
from typing import Dict, Optional

try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False

from core.models import MemoryInfo
from core.permissions import PermissionManager, RequiredPermission


class MemoryCollector:
    """Collects memory information across different platforms."""
    
    def __init__(self, permission_manager: PermissionManager):
        self.permission_manager = permission_manager
        self.system = platform.system().lower()
    
    def get_memory_info(self) -> MemoryInfo:
        """Get comprehensive memory information."""
        if self.system == "windows":
            return self._get_windows_memory_info()
        elif self.system == "linux":
            return self._get_linux_memory_info()
        elif self.system == "darwin":
            return self._get_macos_memory_info()
        else:
            return self._get_fallback_memory_info()
    
    def _get_windows_memory_info(self) -> MemoryInfo:
        """Get memory info on Windows."""
        if PSUTIL_AVAILABLE:
            # Get virtual memory info
            svmem = psutil.virtual_memory()
            total_capacity = svmem.total // (1024 * 1024)  # Convert to MB
            current_usage = svmem.used // (1024 * 1024)
            usage_percentage = svmem.percent
            
            # Get swap info
            swap = psutil.swap_memory()
            swap_total = swap.total // (1024 * 1024) if swap.total > 0 else None
            swap_used = swap.used // (1024 * 1024) if swap.total > 0 else None
            swap_percentage = swap.percent if swap.total > 0 else 0.0
            
            # Get detailed memory info using WMI
            memory_type, speed, slots = self._get_windows_memory_details()
            
            # Calculate memory pressure
            memory_pressure = self._calculate_memory_pressure(svmem)
            
            return MemoryInfo(
                total_capacity=total_capacity,
                speed=speed,
                memory_type=memory_type,
                slots_used=slots[0] if slots else 1,
                slots_total=slots[1] if slots else 1,
                current_usage=current_usage,
                usage_percentage=usage_percentage,
                swap_total=swap_total,
                swap_used=swap_used,
                swap_percentage=swap_percentage,
                memory_pressure=memory_pressure
            )
        else:
            return self._get_fallback_memory_info()
    
    def _get_linux_memory_info(self) -> MemoryInfo:
        """Get memory info on Linux."""
        # Parse /proc/meminfo
        meminfo = self._parse_proc_meminfo()
        
        total_capacity = int(meminfo.get('MemTotal', '0')) // 1024  # KB to MB
        available = int(meminfo.get('MemAvailable', '0')) // 1024
        current_usage = total_capacity - available
        usage_percentage = (current_usage / total_capacity * 100) if total_capacity > 0 else 0
        
        # Get swap info
        swap_total = int(meminfo.get('SwapTotal', '0')) // 1024
        swap_used = int(meminfo.get('SwapUsed', '0')) // 1024
        swap_percentage = (swap_used / swap_total * 100) if swap_total > 0 else 0
        
        # Get detailed memory info
        memory_type, speed, slots = self._get_linux_memory_details()
        
        # Calculate memory pressure
        memory_pressure = self._calculate_linux_memory_pressure(meminfo)
        
        return MemoryInfo(
            total_capacity=total_capacity,
            speed=speed,
            memory_type=memory_type,
            slots_used=slots[0] if slots else 1,
            slots_total=slots[1] if slots else 1,
            current_usage=current_usage,
            usage_percentage=usage_percentage,
            swap_total=swap_total if swap_total > 0 else None,
            swap_used=swap_used if swap_total > 0 else None,
            swap_percentage=swap_percentage if swap_total > 0 else 0,
            memory_pressure=memory_pressure
        )
    
    def _get_macos_memory_info(self) -> MemoryInfo:
        """Get memory info on macOS."""
        # Use system_profiler to get memory info
        memory_type, speed, size, slots = self._get_macos_memory_details()
        
        total_capacity = size // (1024 * 1024) if size else 0  # Bytes to MB
        
        if PSUTIL_AVAILABLE:
            svmem = psutil.virtual_memory()
            current_usage = svmem.used // (1024 * 1024)
            usage_percentage = svmem.percent
            
            swap = psutil.swap_memory()
            swap_total = swap.total // (1024 * 1024) if swap.total > 0 else None
            swap_used = swap.used // (1024 * 1024) if swap.total > 0 else None
            swap_percentage = swap.percent if swap.total > 0 else 0
        else:
            current_usage = 0
            usage_percentage = 0
            swap_total = None
            swap_used = None
            swap_percentage = 0
        
        memory_pressure = self._calculate_macos_memory_pressure()
        
        return MemoryInfo(
            total_capacity=total_capacity,
            speed=speed,
            memory_type=memory_type,
            slots_used=slots[0] if slots else 1,
            slots_total=slots[1] if slots else 1,
            current_usage=current_usage,
            usage_percentage=usage_percentage,
            swap_total=swap_total,
            swap_used=swap_used,
            swap_percentage=swap_percentage,
            memory_pressure=memory_pressure
        )
    
    def _get_fallback_memory_info(self) -> MemoryInfo:
        """Fallback memory info for unsupported platforms."""
        return MemoryInfo(
            total_capacity=0,
            speed=None,
            memory_type=None,
            slots_used=1,
            slots_total=1,
            current_usage=0,
            usage_percentage=0,
            swap_total=None,
            swap_used=None,
            swap_percentage=0,
            memory_pressure=0
        )
    
    def _get_windows_memory_details(self) -> tuple[Optional[str], Optional[int], Optional[tuple[int, int]]]:
        """Get detailed memory info on Windows."""
        memory_type = None
        speed = None
        slots = None
        
        try:
            import wmi
            c = wmi.WMI()
            
            # Get memory modules info
            memory_modules = []
            for module in c.Win32_PhysicalMemory():
                memory_modules.append({
                    'capacity': module.Capacity,
                    'speed': module.Speed,
                    'memory_type': module.MemoryType,
                    'device_locator': module.DeviceLocator
                })
            
            if memory_modules:
                # Determine memory type
                type_map = {
                    0: 'Unknown',
                    1: 'Other',
                    2: 'DRAM',
                    3: 'Synchronous DRAM',
                    4: 'Cache DRAM',
                    5: 'EDO',
                    6: 'EDRAM',
                    7: 'VRAM',
                    8: 'SRAM',
                    9: 'RAM',
                    10: 'ROM',
                    11: 'Flash',
                    12: 'EEPROM',
                    13: 'FEPROM',
                    14: 'EPROM',
                    15: 'CDRAM',
                    16: '3DRAM',
                    17: 'SDRAM',
                    18: 'SGRAM',
                    19: 'RDRAM',
                    20: 'DDR',
                    21: 'DDR2',
                    22: 'DDR2 FB-DIMM',
                    23: 'DDR3',
                    24: 'FBD2',
                    25: 'DDR4',
                    26: 'LPDDR',
                    27: 'LPDDR2',
                    28: 'LPDDR3',
                    29: 'LPDDR4',
                    30: 'DDR5',
                    31: 'LPDDR5'
                }
                
                # Get most common memory type and speed
                types = [module['memory_type'] for module in memory_modules]
                if types:
                    most_common_type = max(set(types), key=types.count)
                    memory_type = type_map.get(most_common_type, 'Unknown')
                
                speeds = [module['speed'] for module in memory_modules if module['speed']]
                if speeds:
                    speed = max(set(speeds), key=speeds.count)
                
                slots_used = len(memory_modules)
                slots_total = slots_used  # Could be enhanced with motherboard info
                
                slots = (slots_used, slots_total)
                
        except ImportError:
            pass
        
        return memory_type, speed, slots
    
    def _get_linux_memory_details(self) -> tuple[Optional[str], Optional[int], Optional[tuple[int, int]]]:
        """Get detailed memory info on Linux."""
        memory_type = None
        speed = None
        slots = None
        
        # Try to read from DMI data (requires root)
        try:
            result = os.popen('sudo dmidecode -t memory 2>/dev/null').read()
            if result:
                memory_modules = []
                current_module = {}
                
                for line in result.split('\n'):
                    line = line.strip()
                    if line.startswith('Memory Device'):
                        if current_module:
                            memory_modules.append(current_module)
                        current_module = {}
                    elif ':' in line:
                        key, value = line.split(':', 1)
                        current_module[key.strip()] = value.strip()
                
                if current_module:
                    memory_modules.append(current_module)
                
                # Extract info from modules
                types = []
                speeds = []
                for module in memory_modules:
                    if module.get('Size') and 'No Module Installed' not in module.get('Size'):
                        if 'Type:' in module:
                            types.append(module['Type'])
                        if 'Speed:' in module:
                            speed_str = module['Speed'].replace('MHz', '').strip()
                            try:
                                speeds.append(int(speed_str))
                            except ValueError:
                                pass
                
                if types:
                    memory_type = max(set(types), key=types.count)
                
                if speeds:
                    speed = max(set(speeds), key=speeds.count)
                
                slots_used = len([m for m in memory_modules if m.get('Size') and 'No Module Installed' not in m.get('Size')])
                slots_total = len(memory_modules)
                slots = (slots_used, slots_total)
                
        except Exception:
            pass
        
        # Fallback to /sys/devices/system/memory
        try:
            if not memory_type:
                # Try to detect memory type from kernel info
                if os.path.exists('/sys/devices/system/memory'):
                    memory_type = 'Unknown'  # Would need more complex parsing
        except Exception:
            pass
        
        return memory_type, speed, slots
    
    def _get_macos_memory_details(self) -> tuple[Optional[str], Optional[int], Optional[int], Optional[tuple[int, int]]]:
        """Get detailed memory info on macOS."""
        import subprocess
        
        memory_type = None
        speed = None
        size = None
        slots = None
        
        try:
            result = subprocess.run(['system_profiler', 'SPHardwareDataType'], 
                                  capture_output=True, text=True)
            if result.returncode == 0:
                for line in result.stdout.split('\n'):
                    if 'Memory:' in line:
                        # Parse memory line like "Memory: 16 GB 2133 MHz LPDDR3"
                        memory_match = re.search(r'(\d+)\s*(GB|MB)\s*(\d+)\s*MHz\s*(\w+)', line)
                        if memory_match:
                            amount, unit, speed_mhz, mem_type = memory_match.groups()
                            size = int(amount) * (1024 if unit == 'GB' else 1) * 1024 * 1024  # Convert to bytes
                            speed = int(speed_mhz)
                            memory_type = mem_type
                            break
        except Exception:
            pass
        
        # macOS typically has soldered memory
        slots = (1, 1) if size else (0, 0)
        
        return memory_type, speed, size, slots
    
    def _parse_proc_meminfo(self) -> Dict[str, str]:
        """Parse /proc/meminfo on Linux."""
        meminfo = {}
        
        try:
            with open('/proc/meminfo', 'r') as f:
                for line in f:
                    if ':' in line:
                        key, value = line.split(':', 1)
                        # Remove kB suffix and whitespace
                        value = value.replace('kB', '').strip()
                        meminfo[key] = value
        except (IOError, PermissionError):
            pass
        
        return meminfo
    
    def _calculate_memory_pressure(self, svmem) -> float:
        """Calculate memory pressure score (0-100)."""
        # Simple pressure calculation based on available memory
        if svmem.total > 0:
            available_ratio = svmem.available / svmem.total
            
            if available_ratio > 0.5:
                return 0.0
            elif available_ratio > 0.3:
                return (0.5 - available_ratio) * 200  # 0-40
            elif available_ratio > 0.1:
                return 40 + (0.3 - available_ratio) * 150  # 40-70
            else:
                return 70 + (0.1 - available_ratio) * 300  # 70-100
        
        return 0.0
    
    def _calculate_linux_memory_pressure(self, meminfo: Dict[str, str]) -> float:
        """Calculate memory pressure on Linux."""
        try:
            total = int(meminfo.get('MemTotal', '0'))
            available = int(meminfo.get('MemAvailable', '0'))
            
            if total > 0:
                available_ratio = available / total
                
                if available_ratio > 0.5:
                    return 0.0
                elif available_ratio > 0.3:
                    return (0.5 - available_ratio) * 200
                elif available_ratio > 0.1:
                    return 40 + (0.3 - available_ratio) * 150
                else:
                    return 70 + (0.1 - available_ratio) * 300
                    
        except (ValueError, KeyError):
            pass
        
        return 0.0
    
    def _calculate_macos_memory_pressure(self) -> float:
        """Calculate memory pressure on macOS."""
        try:
            import subprocess
            result = subprocess.run(['memory_pressure'], capture_output=True, text=True)
            if result.returncode == 0:
                # Parse memory_pressure output
                for line in result.stdout.split('\n'):
                    if 'System-wide memory free percentage:' in line:
                        percentage_match = re.search(r'(\d+)%', line)
                        if percentage_match:
                            free_percentage = int(percentage_match.group(1))
                            return max(0, 100 - free_percentage)
        except Exception:
            pass
        
        # Fallback using psutil
        if PSUTIL_AVAILABLE:
            svmem = psutil.virtual_memory()
            return self._calculate_memory_pressure(svmem)
        
        return 0.0
    
    def get_realtime_metrics(self) -> Dict:
        """Get real-time memory metrics."""
        metrics = {}
        
        if PSUTIL_AVAILABLE:
            svmem = psutil.virtual_memory()
            swap = psutil.swap_memory()
            
            metrics['memory_usage'] = svmem.used // (1024 * 1024)  # MB
            metrics['memory_percentage'] = svmem.percent
            metrics['memory_available'] = svmem.available // (1024 * 1024)  # MB
            metrics['memory_pressure'] = self._calculate_memory_pressure(svmem)
            
            metrics['swap_usage'] = swap.used // (1024 * 1024) if swap.total > 0 else 0
            metrics['swap_percentage'] = swap.percent if swap.total > 0 else 0
        
        return metrics

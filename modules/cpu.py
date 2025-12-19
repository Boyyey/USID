"""
CPU information collector for cross-platform hardware detection.
"""
import platform
import os
import re
from typing import Dict, List, Optional, Tuple

try:
    import cpuinfo
    CPUINFO_AVAILABLE = True
except ImportError:
    CPUINFO_AVAILABLE = False

try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False

from core.models import CPUInfo, Architecture
from core.permissions import PermissionManager, RequiredPermission


class CPUCollector:
    """Collects CPU information across different platforms."""
    
    def __init__(self, permission_manager: PermissionManager):
        self.permission_manager = permission_manager
        self.system = platform.system().lower()
    
    def get_cpu_info(self) -> CPUInfo:
        """Get comprehensive CPU information."""
        if self.system == "windows":
            return self._get_windows_cpu_info()
        elif self.system == "linux":
            return self._get_linux_cpu_info()
        elif self.system == "darwin":
            return self._get_macos_cpu_info()
        else:
            return self._get_fallback_cpu_info()
    
    def _get_windows_cpu_info(self) -> CPUInfo:
        """Get CPU info on Windows."""
        if CPUINFO_AVAILABLE:
            info = cpuinfo.get_cpu_info()
            model = info.get('brand_raw', 'Unknown CPU')
        else:
            model = platform.processor() or 'Unknown CPU'
        
        # Get core/thread count
        if PSUTIL_AVAILABLE:
            cores = psutil.cpu_count(logical=False) or 1
            threads = psutil.cpu_count(logical=True) or 1
        else:
            cores = os.cpu_count() or 1
            threads = os.cpu_count() or 1
        
        # Get architecture
        arch = self._detect_architecture()
        
        # Get clock speeds
        base_clock, boost_clock = self._get_windows_clock_speeds()
        
        # Get cache info
        cache_info = self._get_windows_cache_info()
        
        # Get instruction sets
        instruction_sets = self._get_windows_instruction_sets()
        
        # Get power limits
        power_limits = self._get_windows_power_limits()
        
        return CPUInfo(
            model=model,
            architecture=arch,
            cores=cores,
            threads=threads,
            base_clock=base_clock,
            boost_clock=boost_clock,
            cache_l1=cache_info.get('l1'),
            cache_l2=cache_info.get('l2'),
            cache_l3=cache_info.get('l3'),
            instruction_sets=instruction_sets,
            power_limits=power_limits
        )
    
    def _get_linux_cpu_info(self) -> CPUInfo:
        """Get CPU info on Linux."""
        cpu_info = self._parse_proc_cpuinfo()
        
        model = cpu_info.get('model_name', 'Unknown CPU')
        cores = int(cpu_info.get('cpu_cores', 1))
        threads = int(cpu_info.get('siblings', cores))
        
        arch = self._detect_architecture()
        
        # Get clock speeds from /proc/cpuinfo
        base_clock = self._extract_linux_clock_speed(cpu_info)
        boost_clock = None  # Would need more complex detection
        
        # Get cache info
        cache_info = self._get_linux_cache_info()
        
        # Get instruction sets
        instruction_sets = self._get_linux_instruction_sets(cpu_info)
        
        return CPUInfo(
            model=model,
            architecture=arch,
            cores=cores,
            threads=threads,
            base_clock=base_clock,
            boost_clock=boost_clock,
            cache_l1=cache_info.get('l1'),
            cache_l2=cache_info.get('l2'),
            cache_l3=cache_info.get('l3'),
            instruction_sets=instruction_sets
        )
    
    def _get_macos_cpu_info(self) -> CPUInfo:
        """Get CPU info on macOS."""
        # Use sysctl to get CPU info
        model = self._get_macos_cpu_model()
        cores = self._get_macos_cpu_cores()
        threads = self._get_macos_cpu_threads()
        arch = self._detect_architecture()
        
        # Get clock speeds
        base_clock = self._get_macos_clock_speed()
        
        return CPUInfo(
            model=model,
            architecture=arch,
            cores=cores,
            threads=threads,
            base_clock=base_clock
        )
    
    def _get_fallback_cpu_info(self) -> CPUInfo:
        """Fallback CPU info for unsupported platforms."""
        return CPUInfo(
            model=platform.processor() or 'Unknown CPU',
            architecture=self._detect_architecture(),
            cores=os.cpu_count() or 1,
            threads=os.cpu_count() or 1,
            base_clock=0.0
        )
    
    def _detect_architecture(self) -> Architecture:
        """Detect CPU architecture."""
        machine = platform.machine().lower()
        
        if machine in ('x86_64', 'amd64'):
            return Architecture.X86_64
        elif machine in ('aarch64', 'arm64'):
            return Architecture.ARM64
        elif machine in ('i386', 'i686'):
            return Architecture.X86
        else:
            return Architecture.UNKNOWN
    
    def _get_windows_clock_speeds(self) -> Tuple[float, Optional[float]]:
        """Get CPU clock speeds on Windows."""
        try:
            import wmi
            c = wmi.WMI()
            for processor in c.Win32_Processor():
                base_clock = float(processor.MaxClockSpeed) / 1000  # MHz to GHz
                return base_clock, None
        except ImportError:
            pass
        
        # Fallback using cpuinfo
        if CPUINFO_AVAILABLE:
            info = cpuinfo.get_cpu_info()
            mhz = info.get('hz_advertised_friendly', '').replace('MHz', '').replace('GHz', '000')
            try:
                mhz_value = float(mhz)
                return mhz_value / 1000, None
            except ValueError:
                pass
        
        return 0.0, None
    
    def _get_windows_cache_info(self) -> Dict[str, Optional[str]]:
        """Get CPU cache info on Windows."""
        cache_info = {}
        
        try:
            import wmi
            c = wmi.WMI()
            for cache in c.Win32_CacheMemory():
                cache_size = f"{cache.CacheSize} KB"
                cache_level = cache.Level
                cache_info[f'l{cache_level}'] = cache_size
        except ImportError:
            pass
        
        return cache_info
    
    def _get_windows_instruction_sets(self) -> List[str]:
        """Get CPU instruction sets on Windows."""
        instruction_sets = []
        
        if CPUINFO_AVAILABLE:
            info = cpuinfo.get_cpu_info()
            flags = info.get('flags', [])
            
            # Map common flags to instruction sets
            flag_mapping = {
                'mmx': 'MMX',
                'sse': 'SSE',
                'sse2': 'SSE2',
                'sse3': 'SSE3',
                'ssse3': 'SSSE3',
                'sse4_1': 'SSE4.1',
                'sse4_2': 'SSE4.2',
                'avx': 'AVX',
                'avx2': 'AVX2',
                'avx512f': 'AVX512F',
                'fma3': 'FMA3'
            }
            
            for flag in flags:
                if flag in flag_mapping:
                    instruction_sets.append(flag_mapping[flag])
        
        return sorted(instruction_sets)
    
    def _get_windows_power_limits(self) -> Dict[str, float]:
        """Get CPU power limits on Windows."""
        power_limits = {}
        
        # This would require more advanced WMI queries or registry access
        # For now, return empty dict
        return power_limits
    
    def _parse_proc_cpuinfo(self) -> Dict[str, str]:
        """Parse /proc/cpuinfo on Linux."""
        cpu_info = {}
        
        try:
            with open('/proc/cpuinfo', 'r') as f:
                for line in f:
                    if ':' in line:
                        key, value = line.split(':', 1)
                        cpu_info[key.strip()] = value.strip()
        except (IOError, PermissionError):
            pass
        
        return cpu_info
    
    def _extract_linux_clock_speed(self, cpu_info: Dict[str, str]) -> float:
        """Extract CPU clock speed from Linux cpuinfo."""
        # Try to get CPU MHz
        if 'cpu MHz' in cpu_info:
            try:
                return float(cpu_info['cpu MHz']) / 1000  # MHz to GHz
            except ValueError:
                pass
        
        return 0.0
    
    def _get_linux_cache_info(self) -> Dict[str, Optional[str]]:
        """Get CPU cache info on Linux."""
        cache_info = {}
        
        # Try to read cache size from /sys/devices/system/cpu
        try:
            cpu_path = '/sys/devices/system/cpu/cpu0/cache'
            if os.path.exists(cpu_path):
                for level in range(1, 4):
                    level_path = f"{cpu_path}/index{level}"
                    if os.path.exists(level_path):
                        size_path = f"{level_path}/size"
                        if os.path.exists(size_path):
                            with open(size_path, 'r') as f:
                                cache_info[f'l{level}'] = f.read().strip()
        except (IOError, PermissionError):
            pass
        
        return cache_info
    
    def _get_linux_instruction_sets(self, cpu_info: Dict[str, str]) -> List[str]:
        """Get CPU instruction sets on Linux."""
        instruction_sets = []
        
        if 'flags' in cpu_info:
            flags = cpu_info['flags'].split()
            
            # Map common flags to instruction sets
            flag_mapping = {
                'mmx': 'MMX',
                'sse': 'SSE',
                'sse2': 'SSE2',
                'sse3': 'SSE3',
                'ssse3': 'SSSE3',
                'sse4_1': 'SSE4.1',
                'sse4_2': 'SSE4.2',
                'avx': 'AVX',
                'avx2': 'AVX2',
                'avx512f': 'AVX512F',
                'fma3': 'FMA3'
            }
            
            for flag in flags:
                if flag in flag_mapping:
                    instruction_sets.append(flag_mapping[flag])
        
        return sorted(instruction_sets)
    
    def _get_macos_cpu_model(self) -> str:
        """Get CPU model on macOS."""
        try:
            import subprocess
            result = subprocess.run(['sysctl', '-n', 'machdep.cpu.brand_string'], 
                                  capture_output=True, text=True)
            if result.returncode == 0:
                return result.stdout.strip()
        except Exception:
            pass
        
        return platform.processor() or 'Unknown CPU'
    
    def _get_macos_cpu_cores(self) -> int:
        """Get CPU core count on macOS."""
        try:
            import subprocess
            result = subprocess.run(['sysctl', '-n', 'hw.physicalcpu'], 
                                  capture_output=True, text=True)
            if result.returncode == 0:
                return int(result.stdout.strip())
        except Exception:
            pass
        
        return os.cpu_count() or 1
    
    def _get_macos_cpu_threads(self) -> int:
        """Get CPU thread count on macOS."""
        try:
            import subprocess
            result = subprocess.run(['sysctl', '-n', 'hw.logicalcpu'], 
                                  capture_output=True, text=True)
            if result.returncode == 0:
                return int(result.stdout.strip())
        except Exception:
            pass
        
        return os.cpu_count() or 1
    
    def _get_macos_clock_speed(self) -> float:
        """Get CPU clock speed on macOS."""
        try:
            import subprocess
            result = subprocess.run(['sysctl', '-n', 'hw.cpufrequency'], 
                                  capture_output=True, text=True)
            if result.returncode == 0:
                freq_hz = int(result.stdout.strip())
                return freq_hz / 1e9  # Hz to GHz
        except Exception:
            pass
        
        return 0.0
    
    def get_realtime_metrics(self) -> Dict:
        """Get real-time CPU metrics."""
        metrics = {}
        
        if PSUTIL_AVAILABLE:
            # CPU usage per core
            metrics['cpu_load_1min'] = psutil.getloadavg()[0] if hasattr(psutil, 'getloadavg') else 0.0
            metrics['cpu_load_5min'] = psutil.getloadavg()[1] if hasattr(psutil, 'getloadavg') else 0.0
            metrics['cpu_load_15min'] = psutil.getloadavg()[2] if hasattr(psutil, 'getloadavg') else 0.0
            
            # CPU utilization per core
            cpu_percent = psutil.cpu_percent(percpu=True)
            metrics['current_frequencies'] = cpu_percent  # This would be frequencies in a real implementation
            
            # CPU temperature (requires additional libraries)
            temperature = self._get_cpu_temperature()
            if temperature:
                metrics['temperature'] = temperature
        
        return metrics
    
    def _get_cpu_temperature(self) -> Optional[float]:
        """Get CPU temperature if available."""
        try:
            if self.system == "linux":
                return self._get_linux_cpu_temperature()
            elif self.system == "windows":
                return self._get_windows_cpu_temperature()
            elif self.system == "darwin":
                return self._get_macos_cpu_temperature()
        except Exception:
            pass
        
        return None
    
    def _get_linux_cpu_temperature(self) -> Optional[float]:
        """Get CPU temperature on Linux."""
        try:
            # Try to read from thermal zones
            thermal_path = '/sys/class/thermal'
            if os.path.exists(thermal_path):
                for zone in os.listdir(thermal_path):
                    if zone.startswith('thermal_zone'):
                        temp_path = f"{thermal_path}/{zone}/temp"
                        if os.path.exists(temp_path):
                            with open(temp_path, 'r') as f:
                                temp_millicelsius = int(f.read().strip())
                                return temp_millicelsius / 1000  # Convert to Celsius
        except Exception:
            pass
        
        return None
    
    def _get_windows_cpu_temperature(self) -> Optional[float]:
        """Get CPU temperature on Windows."""
        try:
            import wmi
            c = wmi.WMI()
            for temp in c.Win32_TemperatureProbe():
                if temp.CurrentReading:
                    return temp.CurrentReading / 10.0  # Convert to Celsius
        except Exception:
            pass
        
        return None
    
    def _get_macos_cpu_temperature(self) -> Optional[float]:
        """Get CPU temperature on macOS."""
        try:
            import subprocess
            result = subprocess.run(['sudo', 'powermetrics', '--samplers', 'cpu_power', '-n', '1'], 
                                  capture_output=True, text=True)
            if result.returncode == 0:
                # Parse temperature from powermetrics output
                for line in result.stdout.split('\n'):
                    if 'CPU die temperature' in line:
                        temp_match = re.search(r'(\d+\.\d+)C', line)
                        if temp_match:
                            return float(temp_match.group(1))
        except Exception:
            pass
        
        return None

"""
Operating System information collector for cross-platform detection.
"""
import platform
import os
import subprocess
import time
from typing import Dict, Optional

try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False

from core.permissions import PermissionManager, RequiredPermission


class OSCollector:
    """Collects operating system information across different platforms."""
    
    def __init__(self, permission_manager: PermissionManager = None):
        self.permission_manager = permission_manager
        self.system = platform.system().lower()
    
    def get_os_info(self) -> Dict[str, any]:
        """Get comprehensive OS information."""
        return {
            "name": self._get_os_name(),
            "version": self._get_os_version(),
            "architecture": self._get_os_architecture(),
            "uptime": self._get_uptime()
        }
    
    def _get_os_name(self) -> str:
        """Get OS name."""
        if self.system == "windows":
            return "Windows"
        elif self.system == "linux":
            return self._get_linux_distro_name()
        elif self.system == "darwin":
            return "macOS"
        else:
            return platform.system()
    
    def _get_linux_distro_name(self) -> str:
        """Get Linux distribution name."""
        try:
            # Try reading from /etc/os-release
            if os.path.exists('/etc/os-release'):
                with open('/etc/os-release', 'r') as f:
                    for line in f:
                        if line.startswith('PRETTY_NAME='):
                            return line.split('=')[1].strip('"')
            
            # Fallback to /etc/lsb-release
            if os.path.exists('/etc/lsb-release'):
                with open('/etc/lsb-release', 'r') as f:
                    for line in f:
                        if line.startswith('DISTRIB_DESCRIPTION='):
                            return line.split('=')[1].strip('"')
            
            # Try platform module
            distro_info = platform.platform()
            if distro_info and distro_info != "Linux":
                return distro_info
                
        except Exception:
            pass
        
        return "Linux"
    
    def _get_os_version(self) -> str:
        """Get OS version."""
        if self.system == "windows":
            return self._get_windows_version()
        elif self.system == "linux":
            return self._get_linux_version()
        elif self.system == "darwin":
            return self._get_macos_version()
        else:
            return platform.release()
    
    def _get_windows_version(self) -> str:
        """Get Windows version."""
        try:
            import wmi
            c = wmi.WMI()
            for os_info in c.Win32_OperatingSystem():
                return f"{os_info.Caption} {os_info.Version}"
        except ImportError:
            pass
        
        return platform.version()
    
    def _get_linux_version(self) -> str:
        """Get Linux version."""
        try:
            # Try reading from /etc/os-release
            if os.path.exists('/etc/os-release'):
                version = None
                with open('/etc/os-release', 'r') as f:
                    for line in f:
                        if line.startswith('VERSION_ID='):
                            version = line.split('=')[1].strip('"')
                        elif line.startswith('VERSION='):
                            version = line.split('=')[1].strip('"')
                
                if version:
                    return version
            
            # Try uname
            result = subprocess.run(['uname', '-r'], capture_output=True, text=True, timeout=5)
            if result.returncode == 0:
                return result.stdout.strip()
                
        except Exception:
            pass
        
        return platform.release()
    
    def _get_macos_version(self) -> str:
        """Get macOS version."""
        try:
            result = subprocess.run(['sw_vers', '-productVersion'], 
                                  capture_output=True, text=True, timeout=5)
            if result.returncode == 0:
                return result.stdout.strip()
        except subprocess.TimeoutExpired:
            pass
        
        return platform.release()
    
    def _get_os_architecture(self) -> str:
        """Get OS architecture."""
        return platform.machine()
    
    def _get_uptime(self) -> int:
        """Get system uptime in seconds."""
        if PSUTIL_AVAILABLE:
            try:
                boot_time = psutil.boot_time()
                uptime = time.time() - boot_time
                return int(uptime)
            except Exception:
                pass
        
        # Fallback methods
        if self.system == "linux":
            return self._get_linux_uptime()
        elif self.system == "darwin":
            return self._get_macos_uptime()
        elif self.system == "windows":
            return self._get_windows_uptime()
        
        return 0
    
    def _get_linux_uptime(self) -> int:
        """Get Linux uptime."""
        try:
            with open('/proc/uptime', 'r') as f:
                uptime_seconds = float(f.read().split()[0])
                return int(uptime_seconds)
        except Exception:
            pass
        
        return 0
    
    def _get_macos_uptime(self) -> int:
        """Get macOS uptime."""
        try:
            result = subprocess.run(['sysctl', '-n', 'kern.boottime'], 
                                  capture_output=True, text=True, timeout=5)
            if result.returncode == 0:
                # Parse boot time from output like "{ sec = 1672531200, usec = 0 }"
                import re
                match = re.search(r'sec\s*=\s*(\d+)', result.stdout)
                if match:
                    boot_time = int(match.group(1))
                    uptime = time.time() - boot_time
                    return int(uptime)
        except subprocess.TimeoutExpired:
            pass
        
        return 0
    
    def _get_windows_uptime(self) -> int:
        """Get Windows uptime."""
        try:
            import wmi
            c = wmi.WMI()
            for os_info in c.Win32_OperatingSystem():
                # Convert last boot up time to seconds
                boot_time = os_info.LastBootUpTime
                # WMI datetime format: YYYYMMDDHHMMSS.MMMMMM+UUU
                if len(boot_time) >= 14:
                    year = int(boot_time[:4])
                    month = int(boot_time[4:6])
                    day = int(boot_time[6:8])
                    hour = int(boot_time[8:10])
                    minute = int(boot_time[10:12])
                    second = int(boot_time[12:14])
                    
                    import datetime
                    boot_datetime = datetime.datetime(year, month, day, hour, minute, second)
                    uptime = (datetime.datetime.now() - boot_datetime).total_seconds()
                    return int(uptime)
        except Exception:
            pass
        
        return 0
    
    def get_realtime_metrics(self) -> Dict:
        """Get real-time OS metrics."""
        metrics = {}
        
        if PSUTIL_AVAILABLE:
            # Get load averages
            if hasattr(psutil, 'getloadavg'):
                load_avg = psutil.getloadavg()
                metrics['load_1min'] = load_avg[0]
                metrics['load_5min'] = load_avg[1]
                metrics['load_15min'] = load_avg[2]
            
            # Get process count
            metrics['process_count'] = len(psutil.pids())
            
            # Get boot time
            try:
                boot_time = psutil.boot_time()
                metrics['boot_time'] = boot_time
            except Exception:
                pass
            
            # Get context switches (Linux only)
            if self.system == "linux":
                metrics.update(self._get_linux_context_metrics())
            
            # Get memory pressure
            svmem = psutil.virtual_memory()
            metrics['memory_pressure'] = self._calculate_memory_pressure(svmem)
        
        return metrics
    
    def _get_linux_context_metrics(self) -> Dict:
        """Get Linux-specific context metrics."""
        metrics = {}
        
        try:
            # Read from /proc/stat
            with open('/proc/stat', 'r') as f:
                for line in f:
                    if line.startswith('ctxt'):
                        context_switches = int(line.split()[1])
                        metrics['context_switches'] = context_switches
                    elif line.startswith('processes'):
                        processes = int(line.split()[1])
                        metrics['total_processes'] = processes
                    elif line.startswith('procs_running'):
                        running = int(line.split()[1])
                        metrics['running_processes'] = running
                    elif line.startswith('procs_blocked'):
                        blocked = int(line.split()[1])
                        metrics['blocked_processes'] = blocked
        except Exception:
            pass
        
        return metrics
    
    def _calculate_memory_pressure(self, svmem) -> float:
        """Calculate memory pressure score (0-100)."""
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
    
    def get_system_performance_metrics(self) -> Dict:
        """Get detailed system performance metrics."""
        metrics = {}
        
        if PSUTIL_AVAILABLE:
            # CPU metrics
            cpu_percent = psutil.cpu_percent(interval=1, percpu=True)
            metrics['cpu_percent_per_core'] = cpu_percent
            metrics['cpu_percent_avg'] = sum(cpu_percent) / len(cpu_percent)
            
            # Memory metrics
            svmem = psutil.virtual_memory()
            metrics['memory_total'] = svmem.total
            metrics['memory_available'] = svmem.available
            metrics['memory_percent'] = svmem.percent
            metrics['memory_used'] = svmem.used
            metrics['memory_free'] = svmem.free
            
            # Disk metrics
            disk_io = psutil.disk_io_counters()
            if disk_io:
                metrics['disk_read_bytes'] = disk_io.read_bytes
                metrics['disk_write_bytes'] = disk_io.write_bytes
                metrics['disk_read_count'] = disk_io.read_count
                metrics['disk_write_count'] = disk_io.write_count
            
            # Network metrics
            net_io = psutil.net_io_counters()
            if net_io:
                metrics['net_bytes_sent'] = net_io.bytes_sent
                metrics['net_bytes_recv'] = net_io.bytes_recv
                metrics['net_packets_sent'] = net_io.packets_sent
                metrics['net_packets_recv'] = net_io.packets_recv
        
        return metrics
    
    def get_environment_variables(self) -> Dict[str, str]:
        """Get relevant environment variables."""
        relevant_vars = [
            'PATH', 'HOME', 'USER', 'SHELL', 'TERM', 'LANG', 'DISPLAY',
            'PYTHONPATH', 'JAVA_HOME', 'NODE_PATH', 'GOPATH'
        ]
        
        env_vars = {}
        for var in relevant_vars:
            if var in os.environ:
                env_vars[var] = os.environ[var]
        
        return env_vars
    
    def get_installed_packages(self) -> Dict[str, List[str]]:
        """Get information about installed packages."""
        packages = {
            'python': [],
            'system': [],
            'package_managers': []
        }
        
        # Python packages
        try:
            import pkg_resources
            packages['python'] = [str(d) for d in pkg_resources.working_set]
        except Exception:
            pass
        
        # System packages (platform-specific)
        if self.system == "linux":
            packages['system'] = self._get_linux_packages()
            packages['package_managers'] = self._get_linux_package_managers()
        elif self.system == "darwin":
            packages['system'] = self._get_macos_packages()
            packages['package_managers'] = self._get_macos_package_managers()
        elif self.system == "windows":
            packages['system'] = self._get_windows_packages()
        
        return packages
    
    def _get_linux_packages(self) -> List[str]:
        """Get installed packages on Linux."""
        packages = []
        
        # Try dpkg (Debian/Ubuntu)
        try:
            result = subprocess.run(['dpkg', '-l'], capture_output=True, text=True, timeout=10)
            if result.returncode == 0:
                for line in result.stdout.split('\n'):
                    if line.startswith('ii'):
                        parts = line.split()
                        if len(parts) >= 3:
                            packages.append(f"{parts[1]} {parts[2]}")
        except (subprocess.TimeoutExpired, FileNotFoundError):
            pass
        
        # Try rpm (RedHat/CentOS)
        try:
            result = subprocess.run(['rpm', '-qa'], capture_output=True, text=True, timeout=10)
            if result.returncode == 0:
                packages.extend(result.stdout.strip().split('\n'))
        except (subprocess.TimeoutExpired, FileNotFoundError):
            pass
        
        return packages[:50]  # Limit to first 50 packages
    
    def _get_linux_package_managers(self) -> List[str]:
        """Get available package managers on Linux."""
        managers = []
        
        package_managers = ['apt', 'yum', 'dnf', 'pacman', 'zypper', 'emerge']
        for manager in package_managers:
            try:
                result = subprocess.run(['which', manager], capture_output=True, text=True, timeout=3)
                if result.returncode == 0:
                    managers.append(manager)
            except subprocess.TimeoutExpired:
                continue
        
        return managers
    
    def _get_macos_packages(self) -> List[str]:
        """Get installed packages on macOS."""
        packages = []
        
        # Try Homebrew
        try:
            result = subprocess.run(['brew', 'list'], capture_output=True, text=True, timeout=10)
            if result.returncode == 0:
                packages.extend(result.stdout.strip().split('\n'))
        except (subprocess.TimeoutExpired, FileNotFoundError):
            pass
        
        return packages[:50]
    
    def _get_macos_package_managers(self) -> List[str]:
        """Get available package managers on macOS."""
        managers = []
        
        package_managers = ['brew', 'port', 'fink']
        for manager in package_managers:
            try:
                result = subprocess.run(['which', manager], capture_output=True, text=True, timeout=3)
                if result.returncode == 0:
                    managers.append(manager)
            except subprocess.TimeoutExpired:
                continue
        
        return managers
    
    def _get_windows_packages(self) -> List[str]:
        """Get installed programs on Windows."""
        programs = []
        
        try:
            import wmi
            c = wmi.WMI()
            
            for program in c.Win32_Product():
                if program.Name:
                    programs.append(program.Name)
        except ImportError:
            pass
        
        return programs[:50]  # Limit to first 50 programs

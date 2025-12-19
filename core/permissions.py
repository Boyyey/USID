"""
Permission handling and privilege detection for cross-platform system access.
"""
import os
import sys
import platform
from typing import Dict, List, Optional, Tuple
from enum import Enum


class PermissionLevel(Enum):
    NONE = "none"
    USER = "user"
    ADMIN = "admin"
    ROOT = "root"


class RequiredPermission(Enum):
    CPU_INFO = "cpu_info"
    GPU_INFO = "gpu_info"
    STORAGE_SMART = "storage_smart"
    BATTERY_INFO = "battery_info"
    NETWORK_ADMIN = "network_admin"
    SYSTEM_LOGS = "system_logs"
    HARDWARE_ACCESS = "hardware_access"


class PermissionManager:
    """Manages system permissions and privilege escalation."""
    
    def __init__(self):
        self.system = platform.system().lower()
        self.current_level = self._detect_current_level()
        self.permission_cache: Dict[RequiredPermission, bool] = {}
    
    def _detect_current_level(self) -> PermissionLevel:
        """Detect current permission level."""
        if self.system == "windows":
            return self._detect_windows_level()
        elif self.system == "linux":
            return self._detect_linux_level()
        elif self.system == "darwin":
            return self._detect_macos_level()
        else:
            return PermissionLevel.USER
    
    def _detect_windows_level(self) -> PermissionLevel:
        """Detect permission level on Windows."""
        try:
            import ctypes
            return bool(ctypes.windll.shell32.IsUserAnAdmin())
        except ImportError:
            return PermissionLevel.USER
    
    def _detect_linux_level(self) -> PermissionLevel:
        """Detect permission level on Linux."""
        if os.geteuid() == 0:
            return PermissionLevel.ROOT
        else:
            # Check for sudo
            if os.getenv('SUDO_USER') is not None:
                return PermissionLevel.ADMIN
            return PermissionLevel.USER
    
    def _detect_macos_level(self) -> PermissionLevel:
        """Detect permission level on macOS."""
        if os.geteuid() == 0:
            return PermissionLevel.ROOT
        return PermissionLevel.USER
    
    def check_permission(self, permission: RequiredPermission) -> bool:
        """Check if a specific permission is available."""
        if permission in self.permission_cache:
            return self.permission_cache[permission]
        
        result = self._test_permission(permission)
        self.permission_cache[permission] = result
        return result
    
    def _test_permission(self, permission: RequiredPermission) -> bool:
        """Test specific permission availability."""
        if self.system == "windows":
            return self._test_windows_permission(permission)
        elif self.system == "linux":
            return self._test_linux_permission(permission)
        elif self.system == "darwin":
            return self._test_macos_permission(permission)
        return False
    
    def _test_windows_permission(self, permission: RequiredPermission) -> bool:
        """Test Windows-specific permissions."""
        if self.current_level in [PermissionLevel.ADMIN, PermissionLevel.ROOT]:
            return True  # Admin has access to most things
        
        if permission == RequiredPermission.CPU_INFO:
            return True  # Basic CPU info available to user
        elif permission == RequiredPermission.GPU_INFO:
            return True  # GPU info generally available
        elif permission == RequiredPermission.STORAGE_SMART:
            return self.current_level == PermissionLevel.ADMIN
        elif permission == RequiredPermission.BATTERY_INFO:
            return True  # Battery info available to user
        elif permission == RequiredPermission.NETWORK_ADMIN:
            return self.current_level == PermissionLevel.ADMIN
        elif permission == RequiredPermission.SYSTEM_LOGS:
            return self.current_level == PermissionLevel.ADMIN
        
        return False
    
    def _test_linux_permission(self, permission: RequiredPermission) -> bool:
        """Test Linux-specific permissions."""
        if self.current_level == PermissionLevel.ROOT:
            return True
        
        if permission == RequiredPermission.CPU_INFO:
            return os.access("/proc/cpuinfo", os.R_OK)
        elif permission == RequiredPermission.GPU_INFO:
            return os.access("/proc/dri", os.R_OK) or os.path.exists("/dev/dri")
        elif permission == RequiredPermission.STORAGE_SMART:
            return os.access("/dev/sda", os.R_OK)  # Basic disk access
        elif permission == RequiredPermission.BATTERY_INFO:
            return os.access("/sys/class/power_supply", os.R_OK)
        elif permission == RequiredPermission.NETWORK_ADMIN:
            return os.access("/proc/net", os.R_OK)
        elif permission == RequiredPermission.SYSTEM_LOGS:
            return os.access("/var/log", os.R_OK)
        
        return False
    
    def _test_macos_permission(self, permission: RequiredPermission) -> bool:
        """Test macOS-specific permissions."""
        if self.current_level == PermissionLevel.ROOT:
            return True
        
        if permission == RequiredPermission.CPU_INFO:
            return True  # Available via sysctl
        elif permission == RequiredPermission.GPU_INFO:
            return True  # Available via system_profiler
        elif permission == RequiredPermission.STORAGE_SMART:
            return False  # Requires admin
        elif permission == RequiredPermission.BATTERY_INFO:
            return True  # Available via pmset
        elif permission == RequiredPermission.NETWORK_ADMIN:
            return False  # Requires admin
        elif permission == RequiredPermission.SYSTEM_LOGS:
            return False  # Requires admin
        
        return False
    
    def get_missing_permissions(self, required_permissions: List[RequiredPermission]) -> List[RequiredPermission]:
        """Get list of missing permissions."""
        return [perm for perm in required_permissions if not self.check_permission(perm)]
    
    def request_privilege_escalation(self) -> bool:
        """Request privilege escalation (platform-specific)."""
        if self.system == "windows":
            return self._request_windows_admin()
        elif self.system == "linux":
            return self._request_linux_sudo()
        elif self.system == "darwin":
            return self._request_macos_sudo()
        return False
    
    def _request_windows_admin(self) -> bool:
        """Request admin privileges on Windows."""
        try:
            import ctypes
            if not ctypes.windll.shell32.IsUserAnAdmin():
                # Re-run the program with admin rights
                ctypes.windll.shell32.ShellExecuteW(
                    None, "runas", sys.executable, " ".join(sys.argv), None, 1
                )
                return True
            return False
        except Exception:
            return False
    
    def _request_linux_sudo(self) -> bool:
        """Request sudo privileges on Linux."""
        print("This operation requires administrator privileges.")
        print("Please run with 'sudo' or as root user.")
        return False
    
    def _request_macos_sudo(self) -> bool:
        """Request sudo privileges on macOS."""
        print("This operation requires administrator privileges.")
        print("Please run with 'sudo' or as root user.")
        return False
    
    def get_permission_summary(self) -> Dict[str, any]:
        """Get summary of current permissions."""
        all_permissions = list(RequiredPermission)
        available = [perm for perm in all_permissions if self.check_permission(perm)]
        missing = [perm for perm in all_permissions if not self.check_permission(perm)]
        
        return {
            "current_level": self.current_level.value,
            "system": self.system,
            "available_permissions": [perm.value for perm in available],
            "missing_permissions": [perm.value for perm in missing],
            "admin_required": len(missing) > 0
        }
    
    def degrade_gracefully(self, permission: RequiredPermission) -> Dict[str, any]:
        """Provide fallback data when permission is not available."""
        fallback_data = {
            RequiredPermission.STORAGE_SMART: {
                "smart_available": False,
                "message": "SMART data requires administrator privileges"
            },
            RequiredPermission.NETWORK_ADMIN: {
                "detailed_network": False,
                "message": "Detailed network analysis requires administrator privileges"
            },
            RequiredPermission.SYSTEM_LOGS: {
                "system_logs": False,
                "message": "System log access requires administrator privileges"
            }
        }
        
        return fallback_data.get(permission, {"available": False})

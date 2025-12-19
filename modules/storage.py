"""
Storage information collector for cross-platform hardware detection.
"""
import platform
import os
import re
import subprocess
from typing import Dict, List, Optional, Tuple

try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False

from core.models import StorageInfo, StorageType
from core.permissions import PermissionManager, RequiredPermission


class StorageCollector:
    """Collects storage information across different platforms."""
    
    def __init__(self, permission_manager: PermissionManager):
        self.permission_manager = permission_manager
        self.system = platform.system().lower()
    
    def get_storage_info(self) -> List[StorageInfo]:
        """Get comprehensive storage information."""
        storage_devices = []
        
        if self.system == "windows":
            storage_devices.extend(self._get_windows_storage_info())
        elif self.system == "linux":
            storage_devices.extend(self._get_linux_storage_info())
        elif self.system == "darwin":
            storage_devices.extend(self._get_macos_storage_info())
        
        return storage_devices
    
    def _get_windows_storage_info(self) -> List[StorageInfo]:
        """Get storage info on Windows."""
        storage_devices = []
        
        # Get disk partitions using psutil
        if PSUTIL_AVAILABLE:
            partitions = psutil.disk_partitions(all=True)
            
            # Get physical disk info using WMI
            physical_disks = self._get_windows_physical_disks()
            
            for partition in partitions:
                # Skip network drives and CD/DVD drives
                if partition.fstype == 'cdfs' or partition.fstype == 'udf':
                    continue
                
                try:
                    usage = psutil.disk_usage(partition.mountpoint)
                    
                    # Determine storage type
                    storage_type = self._determine_storage_type_windows(partition.device, physical_disks)
                    
                    # Get filesystem info
                    filesystem = partition.fstype
                    
                    # Find corresponding physical disk
                    physical_disk = self._find_physical_disk_for_partition(partition.device, physical_disks)
                    
                    storage_info = StorageInfo(
                        device=partition.device,
                        model=physical_disk.get('model', 'Unknown') if physical_disk else 'Unknown',
                        storage_type=storage_type,
                        interface=physical_disk.get('interface', 'Unknown') if physical_disk else 'Unknown',
                        filesystem=filesystem,
                        total_size=usage.total // (1024**3),  # Convert to GB
                        used_space=usage.used // (1024**3),
                        free_space=usage.free // (1024**3),
                        usage_percentage=(usage.used / usage.total) * 100 if usage.total > 0 else 0
                    )
                    
                    # Add SMART data if available
                    if physical_disk and self.permission_manager.check_permission(RequiredPermission.STORAGE_SMART):
                        smart_data = self._get_windows_smart_data(partition.device)
                        storage_info.smart_health = smart_data.get('health')
                        storage_info.wear_level = smart_data.get('wear_level')
                        storage_info.bad_sectors = smart_data.get('bad_sectors')
                        storage_info.power_on_hours = smart_data.get('power_on_hours')
                        storage_info.temperature = smart_data.get('temperature')
                    
                    storage_devices.append(storage_info)
                    
                except (OSError, PermissionError):
                    continue
        
        return storage_devices
    
    def _get_linux_storage_info(self) -> List[StorageInfo]:
        """Get storage info on Linux."""
        storage_devices = []
        
        # Get disk partitions using psutil
        if PSUTIL_AVAILABLE:
            partitions = psutil.disk_partitions(all=True)
            
            for partition in partitions:
                # Skip special filesystems
                if partition.fstype in ['tmpfs', 'devtmpfs', 'proc', 'sysfs', 'cgroup', 'devpts']:
                    continue
                
                try:
                    usage = psutil.disk_usage(partition.mountpoint)
                    
                    # Determine storage type
                    storage_type = self._determine_storage_type_linux(partition.device)
                    
                    # Get filesystem info
                    filesystem = partition.fstype
                    
                    # Get device model
                    model = self._get_linux_device_model(partition.device)
                    
                    # Get interface
                    interface = self._get_linux_device_interface(partition.device)
                    
                    storage_info = StorageInfo(
                        device=partition.device,
                        model=model,
                        storage_type=storage_type,
                        interface=interface,
                        filesystem=filesystem,
                        total_size=usage.total // (1024**3),  # Convert to GB
                        used_space=usage.used // (1024**3),
                        free_space=usage.free // (1024**3),
                        usage_percentage=(usage.used / usage.total) * 100 if usage.total > 0 else 0
                    )
                    
                    # Add SMART data if available
                    if self.permission_manager.check_permission(RequiredPermission.STORAGE_SMART):
                        smart_data = self._get_linux_smart_data(partition.device)
                        storage_info.smart_health = smart_data.get('health')
                        storage_info.wear_level = smart_data.get('wear_level')
                        storage_info.bad_sectors = smart_data.get('bad_sectors')
                        storage_info.power_on_hours = smart_data.get('power_on_hours')
                        storage_info.temperature = smart_data.get('temperature')
                    
                    storage_devices.append(storage_info)
                    
                except (OSError, PermissionError):
                    continue
        
        return storage_devices
    
    def _get_macos_storage_info(self) -> List[StorageInfo]:
        """Get storage info on macOS."""
        storage_devices = []
        
        # Get disk partitions using psutil
        if PSUTIL_AVAILABLE:
            partitions = psutil.disk_partitions(all=True)
            
            for partition in partitions:
                # Skip special filesystems
                if partition.fstype in ['autofs', 'devfs', 'map', 'tmpfs']:
                    continue
                
                try:
                    usage = psutil.disk_usage(partition.mountpoint)
                    
                    # Determine storage type
                    storage_type = self._determine_storage_type_macos(partition.device)
                    
                    # Get filesystem info
                    filesystem = partition.fstype
                    
                    # Get device model
                    model = self._get_macos_device_model(partition.device)
                    
                    storage_info = StorageInfo(
                        device=partition.device,
                        model=model,
                        storage_type=storage_type,
                        interface="Unknown",  # macOS makes this harder to determine
                        filesystem=filesystem,
                        total_size=usage.total // (1024**3),  # Convert to GB
                        used_space=usage.used // (1024**3),
                        free_space=usage.free // (1024**3),
                        usage_percentage=(usage.used / usage.total) * 100 if usage.total > 0 else 0
                    )
                    
                    storage_devices.append(storage_info)
                    
                except (OSError, PermissionError):
                    continue
        
        return storage_devices
    
    def _get_windows_physical_disks(self) -> List[Dict]:
        """Get physical disk information on Windows."""
        physical_disks = []
        
        try:
            import wmi
            c = wmi.WMI()
            
            for disk in c.Win32_DiskDrive():
                physical_disks.append({
                    'device': disk.DeviceID,
                    'model': disk.Model,
                    'interface': disk.InterfaceType,
                    'size': int(disk.Size),
                    'media_type': disk.MediaType
                })
                
        except ImportError:
            pass
        
        return physical_disks
    
    def _determine_storage_type_windows(self, device: str, physical_disks: List[Dict]) -> StorageType:
        """Determine storage type on Windows."""
        physical_disk = self._find_physical_disk_for_partition(device, physical_disks)
        
        if physical_disk:
            model = physical_disk.get('model', '').lower()
            media_type = physical_disk.get('media_type', '').lower()
            
            if 'ssd' in model or 'solid state' in model:
                return StorageType.SSD
            elif 'nvme' in model or 'nvme' in device.lower():
                return StorageType.NVME
            elif 'hdd' in model or 'hard disk' in model:
                return StorageType.HDD
        
        return StorageType.UNKNOWN
    
    def _determine_storage_type_linux(self, device: str) -> StorageType:
        """Determine storage type on Linux."""
        # Check if it's NVMe
        if 'nvme' in device.lower():
            return StorageType.NVME
        
        # Check /sys/block for device type
        try:
            if device.startswith('/dev/'):
                device_name = device.replace('/dev/', '')
                sys_path = f"/sys/block/{device_name}/queue/rotational"
                
                if os.path.exists(sys_path):
                    with open(sys_path, 'r') as f:
                        rotational = f.read().strip()
                        if rotational == '0':
                            return StorageType.SSD
                        elif rotational == '1':
                            return StorageType.HDD
        except Exception:
            pass
        
        # Fallback: try to determine from device name
        device_lower = device.lower()
        if 'ssd' in device_lower:
            return StorageType.SSD
        elif 'hd' in device_lower or 'sd' in device_lower:
            return StorageType.HDD
        
        return StorageType.UNKNOWN
    
    def _determine_storage_type_macos(self, device: str) -> StorageType:
        """Determine storage type on macOS."""
        try:
            # Use diskutil to get device info
            result = subprocess.run(['diskutil', 'info', device], 
                                  capture_output=True, text=True, timeout=5)
            if result.returncode == 0:
                output = result.stdout.lower()
                if 'ssd' in output or 'solid state' in output:
                    return StorageType.SSD
                elif 'hdd' in output or 'hard disk' in output or 'rotational' in output:
                    return StorageType.HDD
        except Exception:
            pass
        
        return StorageType.UNKNOWN
    
    def _find_physical_disk_for_partition(self, partition_device: str, physical_disks: List[Dict]) -> Optional[Dict]:
        """Find the physical disk for a given partition."""
        # Simple mapping - in reality this would be more complex
        for disk in physical_disks:
            if disk['device'] and disk['device'].replace('\\', '').lower() in partition_device.lower():
                return disk
        return None
    
    def _get_linux_device_model(self, device: str) -> str:
        """Get device model on Linux."""
        try:
            if device.startswith('/dev/'):
                device_name = device.replace('/dev/', '')
                
                # Try reading from /sys/block
                if os.path.exists(f"/sys/block/{device_name}/device/model"):
                    with open(f"/sys/block/{device_name}/device/model", 'r') as f:
                        return f.read().strip()
                
                # Try using lsblk
                result = subprocess.run(['lsblk', '-d', '-o', 'NAME,MODEL', '-n', device_name], 
                                      capture_output=True, text=True, timeout=5)
                if result.returncode == 0:
                    parts = result.stdout.strip().split()
                    if len(parts) > 1:
                        return ' '.join(parts[1:])
                        
        except Exception:
            pass
        
        return "Unknown"
    
    def _get_linux_device_interface(self, device: str) -> str:
        """Get device interface on Linux."""
        try:
            if device.startswith('/dev/'):
                device_name = device.replace('/dev/', '')
                
                # Check for NVMe
                if 'nvme' in device_name.lower():
                    return "PCIe"
                
                # Try reading from /sys/block
                if os.path.exists(f"/sys/block/{device_name}/device/queue/rotational"):
                    # For SATA/SCSI devices, we'd need more complex detection
                    return "SATA"  # Default assumption
                    
        except Exception:
            pass
        
        return "Unknown"
    
    def _get_macos_device_model(self, device: str) -> str:
        """Get device model on macOS."""
        try:
            result = subprocess.run(['diskutil', 'info', device], 
                                  capture_output=True, text=True, timeout=5)
            if result.returncode == 0:
                for line in result.stdout.split('\n'):
                    if 'Device / Media Name:' in line:
                        return line.split(':', 1)[1].strip()
        except Exception:
            pass
        
        return "Unknown"
    
    def _get_windows_smart_data(self, device: str) -> Dict[str, Optional]:
        """Get SMART data on Windows."""
        smart_data = {}
        
        try:
            import wmi
            c = wmi.WMI()
            
            # Find corresponding physical disk
            for disk in c.Win32_DiskDrive():
                if disk.DeviceID and disk.DeviceID.replace('\\', '').lower() in device.lower():
                    # Get SMART status
                    smart_data['health'] = "OK" if disk.Status == "OK" else "Warning"
                    
                    # Additional SMART data would require more specialized libraries
                    break
                    
        except ImportError:
            pass
        
        return smart_data
    
    def _get_linux_smart_data(self, device: str) -> Dict[str, Optional]:
        """Get SMART data on Linux."""
        smart_data = {}
        
        try:
            # Use smartctl to get SMART data
            result = subprocess.run(['smartctl', '-A', device], 
                                  capture_output=True, text=True, timeout=10)
            if result.returncode == 0:
                output = result.stdout
                
                # Parse SMART attributes
                for line in output.split('\n'):
                    if 'Media_Wearout_Indicator' in line:
                        # Parse wear level
                        parts = line.split()
                        if len(parts) >= 10:
                            try:
                                wear_level = 100 - int(parts[9])  # Normalized value
                                smart_data['wear_level'] = wear_level
                            except ValueError:
                                pass
                    
                    elif 'Reallocated_Sector_Ct' in line:
                        # Parse bad sectors
                        parts = line.split()
                        if len(parts) >= 10:
                            try:
                                bad_sectors = int(parts[9])
                                smart_data['bad_sectors'] = bad_sectors
                            except ValueError:
                                pass
                    
                    elif 'Power_On_Hours' in line:
                        # Parse power on hours
                        parts = line.split()
                        if len(parts) >= 10:
                            try:
                                power_on_hours = int(parts[9])
                                smart_data['power_on_hours'] = power_on_hours
                            except ValueError:
                                pass
                    
                    elif 'Temperature_Celsius' in line:
                        # Parse temperature
                        parts = line.split()
                        if len(parts) >= 10:
                            try:
                                temperature = int(parts[9])
                                smart_data['temperature'] = temperature
                            except ValueError:
                                pass
            
            # Get overall health status
            health_result = subprocess.run(['smartctl', '-H', device], 
                                         capture_output=True, text=True, timeout=5)
            if health_result.returncode == 0:
                if "PASSED" in health_result.stdout:
                    smart_data['health'] = "OK"
                elif "FAILED" in health_result.stdout:
                    smart_data['health'] = "FAIL"
                else:
                    smart_data['health'] = "WARNING"
                    
        except (subprocess.TimeoutExpired, FileNotFoundError):
            pass
        
        return smart_data
    
    def get_realtime_metrics(self) -> Dict:
        """Get real-time storage metrics."""
        metrics = {}
        
        if PSUTIL_AVAILABLE:
            # Get disk I/O stats
            disk_io = psutil.disk_io_counters()
            if disk_io:
                metrics['disk_io_read'] = disk_io.read_bytes / (1024 * 1024)  # MB
                metrics['disk_io_write'] = disk_io.write_bytes / (1024 * 1024)  # MB
                metrics['disk_io_read_count'] = disk_io.read_count
                metrics['disk_io_write_count'] = disk_io.write_count
            
            # Get per-disk I/O stats
            per_disk_io = psutil.disk_io_counters(perdisk=True)
            metrics['per_disk_io'] = {}
            for disk_name, stats in per_disk_io.items():
                metrics['per_disk_io'][disk_name] = {
                    'read_bytes': stats.read_bytes,
                    'write_bytes': stats.write_bytes,
                    'read_count': stats.read_count,
                    'write_count': stats.write_count
                }
        
        return metrics

"""
Motherboard and BIOS information collector for cross-platform hardware detection.
"""
import platform
import os
import re
import subprocess
from typing import Dict, Optional

from core.models import MotherboardInfo
from core.permissions import PermissionManager, RequiredPermission


class MotherboardCollector:
    """Collects motherboard information across different platforms."""
    
    def __init__(self, permission_manager: PermissionManager):
        self.permission_manager = permission_manager
        self.system = platform.system().lower()
    
    def get_motherboard_info(self) -> MotherboardInfo:
        """Get comprehensive motherboard information."""
        if self.system == "windows":
            return self._get_windows_motherboard_info()
        elif self.system == "linux":
            return self._get_linux_motherboard_info()
        elif self.system == "darwin":
            return self._get_macos_motherboard_info()
        else:
            return self._get_fallback_motherboard_info()
    
    def _get_windows_motherboard_info(self) -> MotherboardInfo:
        """Get motherboard info on Windows."""
        manufacturer = "Unknown"
        model = "Unknown"
        bios_version = None
        bios_date = None
        firmware_version = None
        tpm_version = None
        secure_boot = None
        chipset = None
        
        try:
            import wmi
            c = wmi.WMI()
            
            # Get motherboard info
            for board in c.Win32_BaseBoard():
                manufacturer = board.Manufacturer or "Unknown"
                model = board.Product or "Unknown"
                break
            
            # Get BIOS info
            for bios in c.Win32_BIOS():
                bios_version = bios.SMBIOSBIOSVersion or bios.Version
                bios_date = bios.ReleaseDate
                if bios_date and len(bios_date) > 8:
                    # Convert WMI date format to readable date
                    try:
                        year = int(bios_date[:4])
                        month = int(bios_date[4:6])
                        day = int(bios_date[6:8])
                        bios_date = f"{year:04d}-{month:02d}-{day:02d}"
                    except ValueError:
                        bios_date = None
                break
            
            # Get chipset info
            for chip in c.Win32_SystemEnclosure():
                if chip.Manufacturer:
                    chipset = chip.Manufacturer
                break
            
            # Get TPM info
            try:
                for tpm in c.Win32_Tpm():
                    if tpm.SpecVersion:
                        tpm_version = float(tpm.SpecVersion.split('.')[0])
                    break
            except:
                pass
            
            # Get Secure Boot status
            try:
                for secure_boot in c.Win32_SecureBoot():
                    secure_boot = secure_boot.BootStatus == "True"
                    break
            except:
                pass
                
        except ImportError:
            pass
        
        return MotherboardInfo(
            manufacturer=manufacturer,
            model=model,
            bios_version=bios_version,
            bios_date=bios_date,
            firmware_version=firmware_version,
            tpm_version=tpm_version,
            secure_boot=secure_boot,
            chipset=chipset
        )
    
    def _get_linux_motherboard_info(self) -> MotherboardInfo:
        """Get motherboard info on Linux."""
        manufacturer = "Unknown"
        model = "Unknown"
        bios_version = None
        bios_date = None
        firmware_version = None
        tpm_version = None
        secure_boot = None
        chipset = None
        
        # Try to get DMI information
        if self.permission_manager.check_permission(RequiredPermission.HARDWARE_ACCESS):
            dmi_info = self._get_linux_dmi_info()
            manufacturer = dmi_info.get('board_manufacturer', manufacturer)
            model = dmi_info.get('board_product', model)
            bios_version = dmi_info.get('bios_version', bios_version)
            bios_date = dmi_info.get('bios_date', bios_date)
            chipset = dmi_info.get('chipset', chipset)
        
        # Try to get BIOS info from /sys
        bios_info = self._get_linux_bios_info()
        if bios_info:
            bios_version = bios_info.get('version', bios_version)
            bios_date = bios_info.get('date', bios_date)
        
        # Try to get TPM info
        tpm_info = self._get_linux_tpm_info()
        if tpm_info:
            tpm_version = tpm_info.get('version', tpm_version)
        
        # Try to get Secure Boot status
        secure_boot_info = self._get_linux_secure_boot_info()
        if secure_boot_info is not None:
            secure_boot = secure_boot_info
        
        return MotherboardInfo(
            manufacturer=manufacturer,
            model=model,
            bios_version=bios_version,
            bios_date=bios_date,
            firmware_version=firmware_version,
            tpm_version=tpm_version,
            secure_boot=secure_boot,
            chipset=chipset
        )
    
    def _get_macos_motherboard_info(self) -> MotherboardInfo:
        """Get motherboard info on macOS."""
        manufacturer = "Apple"
        model = "Unknown"
        bios_version = None
        bios_date = None
        firmware_version = None
        tpm_version = None
        secure_boot = None
        chipset = None
        
        try:
            # Use system_profiler to get hardware info
            result = subprocess.run(['system_profiler', 'SPHardwareDataType'], 
                                  capture_output=True, text=True, timeout=10)
            if result.returncode == 0:
                output = result.stdout
                
                for line in output.split('\n'):
                    if 'Model Name:' in line:
                        model = line.split(':', 1)[1].strip()
                    elif 'Model Identifier:' in line:
                        model_id = line.split(':', 1)[1].strip()
                        if model == "Unknown":
                            model = model_id
                    elif 'Boot ROM Version:' in line:
                        bios_version = line.split(':', 1)[1].strip()
                    elif 'System Firmware Version:' in line:
                        firmware_version = line.split(':', 1)[1].strip()
                    elif 'Chip:' in line:
                        chipset = line.split(':', 1)[1].strip()
        
        except subprocess.TimeoutExpired:
            pass
        
        # Try to get Secure Boot status
        try:
            result = subprocess.run(['csrutil', 'status'], 
                                  capture_output=True, text=True, timeout=5)
            if result.returncode == 0:
                if "enabled" in result.stdout.lower():
                    secure_boot = True
                elif "disabled" in result.stdout.lower():
                    secure_boot = False
        except subprocess.TimeoutExpired:
            pass
        
        return MotherboardInfo(
            manufacturer=manufacturer,
            model=model,
            bios_version=bios_version,
            bios_date=bios_date,
            firmware_version=firmware_version,
            tpm_version=tpm_version,
            secure_boot=secure_boot,
            chipset=chipset
        )
    
    def _get_fallback_motherboard_info(self) -> MotherboardInfo:
        """Fallback motherboard info for unsupported platforms."""
        return MotherboardInfo(
            manufacturer="Unknown",
            model="Unknown",
            bios_version=None,
            bios_date=None,
            firmware_version=None,
            tpm_version=None,
            secure_boot=None,
            chipset=None
        )
    
    def _get_linux_dmi_info(self) -> Dict[str, str]:
        """Get DMI information on Linux."""
        dmi_info = {}
        
        try:
            # Use dmidecode to get DMI information
            result = subprocess.run(['sudo', 'dmidecode', '-t', 'baseboard'], 
                                  capture_output=True, text=True, timeout=10)
            if result.returncode == 0:
                current_section = {}
                for line in result.stdout.split('\n'):
                    line = line.strip()
                    if ':' in line:
                        key, value = line.split(':', 1)
                        key = key.strip()
                        value = value.strip()
                        current_section[key] = value
                
                dmi_info['board_manufacturer'] = current_section.get('Manufacturer', 'Unknown')
                dmi_info['board_product'] = current_section.get('Product Name', 'Unknown')
                dmi_info['board_version'] = current_section.get('Version', 'Unknown')
            
            # Get BIOS info
            bios_result = subprocess.run(['sudo', 'dmidecode', '-t', 'bios'], 
                                        capture_output=True, text=True, timeout=10)
            if bios_result.returncode == 0:
                current_section = {}
                for line in bios_result.stdout.split('\n'):
                    line = line.strip()
                    if ':' in line:
                        key, value = line.split(':', 1)
                        key = key.strip()
                        value = value.strip()
                        current_section[key] = value
                
                dmi_info['bios_version'] = current_section.get('Version')
                dmi_info['bios_date'] = current_section.get('Release Date')
            
            # Get chipset info
            chipset_result = subprocess.run(['sudo', 'dmidecode', '-t', 'system'], 
                                           capture_output=True, text=True, timeout=10)
            if chipset_result.returncode == 0:
                current_section = {}
                for line in chipset_result.stdout.split('\n'):
                    line = line.strip()
                    if ':' in line:
                        key, value = line.split(':', 1)
                        key = key.strip()
                        value = value.strip()
                        current_section[key] = value
                
                dmi_info['chipset'] = current_section.get('Manufacturer')
                
        except (subprocess.TimeoutExpired, FileNotFoundError):
            pass
        
        return dmi_info
    
    def _get_linux_bios_info(self) -> Optional[Dict[str, str]]:
        """Get BIOS info from /sys on Linux."""
        bios_info = {}
        
        try:
            # Try to read BIOS info from /sys/class/dmi/id
            dmi_path = "/sys/class/dmi/id"
            if os.path.exists(dmi_path):
                files_to_read = ['bios_version', 'bios_date', 'bios_vendor']
                for file_name in files_to_read:
                    file_path = f"{dmi_path}/{file_name}"
                    try:
                        if os.path.exists(file_path):
                            with open(file_path, 'r') as f:
                                value = f.read().strip()
                                if value:
                                    bios_info[file_name.replace('bios_', '')] = value
                    except (IOError, PermissionError):
                        pass
        except Exception:
            pass
        
        return bios_info if bios_info else None
    
    def _get_linux_tpm_info(self) -> Optional[Dict[str, any]]:
        """Get TPM information on Linux."""
        tpm_info = {}
        
        try:
            # Check for TPM devices
            tpm_paths = ['/sys/class/tpm/tpm0', '/sys/class/tpm/tpm1']
            
            for tpm_path in tpm_paths:
                if os.path.exists(tpm_path):
                    # Try to read TPM version
                    version_path = f"{tpm_path}/tpm_version_major"
                    if os.path.exists(version_path):
                        try:
                            with open(version_path, 'r') as f:
                                version = f.read().strip()
                                tpm_info['version'] = float(version)
                                break
                        except (IOError, PermissionError, ValueError):
                            pass
            
            # Try using tpm2-tools if available
            try:
                result = subprocess.run(['tpm2_getcap', 'properties-fixed'], 
                                      capture_output=True, text=True, timeout=5)
                if result.returncode == 0:
                    # Parse TPM2 version from output
                    for line in result.stdout.split('\n'):
                        if 'TPM2' in line or 'TPM 2.0' in line:
                            tpm_info['version'] = 2.0
                            break
            except (subprocess.TimeoutExpired, FileNotFoundError):
                pass
                
        except Exception:
            pass
        
        return tpm_info if tpm_info else None
    
    def _get_linux_secure_boot_info(self) -> Optional[bool]:
        """Get Secure Boot status on Linux."""
        try:
            # Check Secure Boot status through efivar
            if os.path.exists('/sys/firmware/efi/vars'):
                try:
                    result = subprocess.run(['mokutil', '--sb-state'], 
                                          capture_output=True, text=True, timeout=5)
                    if result.returncode == 0:
                        if "enabled" in result.stdout.lower():
                            return True
                        elif "disabled" in result.stdout.lower():
                            return False
                except (subprocess.TimeoutExpired, FileNotFoundError):
                    pass
            
            # Alternative: check through efivarfs
            if os.path.exists('/sys/firmware/efi/efivars'):
                try:
                    # Look for SecureBoot variable
                    efivars_path = '/sys/firmware/efi/efivars'
                    for item in os.listdir(efivars_path):
                        if 'SecureBoot' in item:
                            secure_boot_path = f"{efivars_path}/{item}"
                            try:
                                with open(secure_boot_path, 'rb') as f:
                                    # The last byte indicates the status
                                    f.seek(-1, 2)
                                    status_byte = f.read(1)
                                    return status_byte == b'\x01'
                            except (IOError, PermissionError):
                                pass
                except Exception:
                    pass
                    
        except Exception:
            pass
        
        return None
    
    def get_realtime_metrics(self) -> Dict:
        """Get real-time motherboard metrics."""
        metrics = {}
        
        # Motherboard doesn't typically have real-time metrics
        # But we can monitor some system-level indicators
        
        if self.system == "linux":
            # Monitor thermal zones that might be motherboard-related
            try:
                thermal_path = "/sys/class/thermal"
                if os.path.exists(thermal_path):
                    temps = []
                    for zone in os.listdir(thermal_path):
                        if zone.startswith('thermal_zone'):
                            temp_path = f"{thermal_path}/{zone}/temp"
                            if os.path.exists(temp_path):
                                try:
                                    with open(temp_path, 'r') as f:
                                        temp_millicelsius = int(f.read().strip())
                                        temps.append(temp_millicelsius / 1000)
                                except (IOError, ValueError):
                                    pass
                    
                    if temps:
                        metrics['motherboard_temperatures'] = temps
                        metrics['motherboard_temperature'] = max(temps)
            except Exception:
                pass
        
        return metrics

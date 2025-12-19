"""
Battery information collector for cross-platform hardware detection.
"""
import platform
import os
import re
import subprocess
from typing import Dict, Optional

try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False

from core.models import BatteryInfo
from core.permissions import PermissionManager, RequiredPermission


class BatteryCollector:
    """Collects battery information across different platforms."""
    
    def __init__(self, permission_manager: PermissionManager):
        self.permission_manager = permission_manager
        self.system = platform.system().lower()
    
    def get_battery_info(self) -> Optional[BatteryInfo]:
        """Get comprehensive battery information."""
        if self.system == "windows":
            return self._get_windows_battery_info()
        elif self.system == "linux":
            return self._get_linux_battery_info()
        elif self.system == "darwin":
            return self._get_macos_battery_info()
        else:
            return None
    
    def _get_windows_battery_info(self) -> Optional[BatteryInfo]:
        """Get battery info on Windows."""
        try:
            import wmi
            c = wmi.WMI()
            
            # Get battery info
            battery = None
            for batt in c.Win32_Battery():
                if batt:
                    battery = batt
                    break
            
            if not battery:
                return None
            
            # Get power info
            power_info = None
            for power in c.Win32_Battery():
                if power:
                    power_info = power
                    break
            
            # Extract battery information
            design_capacity = battery.DesignCapacity or None
            full_capacity = battery.FullChargeCapacity or None
            current_capacity = battery.EstimatedChargeRemaining or 0
            
            # Calculate wear percentage
            wear_percentage = None
            if design_capacity and full_capacity:
                wear_percentage = ((design_capacity - full_capacity) / design_capacity) * 100
            
            # Get charging status
            status = "Unknown"
            if battery.BatteryStatus:
                status_map = {
                    1: "Discharging",
                    2: "Charging",
                    3: "Full",
                    4: "Critical",
                    5: "Unknown"
                }
                status = status_map.get(battery.BatteryStatus, "Unknown")
            
            # Get charge rate
            charging_rate = None
            discharge_rate = None
            
            # Try to get power draw from power management
            try:
                for power in c.Win32_Processor():
                    if power.PowerManagementSupported:
                        # This is a simplified approach
                        pass
            except:
                pass
            
            return BatteryInfo(
                present=True,
                design_capacity=design_capacity,
                current_capacity=current_capacity,
                full_capacity=full_capacity,
                wear_percentage=wear_percentage,
                charge_cycles=None,  # Not easily available via WMI
                charging_rate=charging_rate,
                discharge_rate=discharge_rate,
                percentage=current_capacity,
                status=status
            )
            
        except ImportError:
            # Fallback using psutil
            if PSUTIL_AVAILABLE:
                return self._get_psutil_battery_info()
        
        return None
    
    def _get_linux_battery_info(self) -> Optional[BatteryInfo]:
        """Get battery info on Linux."""
        # Try to find battery in /sys/class/power_supply
        battery_path = self._find_linux_battery_path()
        
        if not battery_path:
            return None
        
        battery_info = {}
        
        # Read battery information
        files_to_read = [
            'capacity', 'capacity_level', 'charge_now', 'charge_full',
            'charge_full_design', 'current_now', 'power_now', 'status',
            'voltage_now', 'energy_now', 'energy_full', 'energy_full_design'
        ]
        
        for file_name in files_to_read:
            file_path = f"{battery_path}/{file_name}"
            try:
                if os.path.exists(file_path):
                    with open(file_path, 'r') as f:
                        value = f.read().strip()
                        # Try to convert to int, otherwise keep as string
                        try:
                            battery_info[file_name] = int(value)
                        except ValueError:
                            battery_info[file_name] = value
            except (IOError, PermissionError):
                pass
        
        # Extract battery information
        present = battery_info.get('present', '1') == '1'
        
        if not present:
            return None
        
        # Get capacity information
        percentage = 0.0
        if 'capacity' in battery_info:
            try:
                percentage = float(battery_info['capacity'])
            except ValueError:
                pass
        
        # Get capacity values (prefer charge if available, fallback to energy)
        design_capacity = None
        full_capacity = None
        current_capacity = None
        
        if 'charge_full_design' in battery_info and 'charge_full' in battery_info and 'charge_now' in battery_info:
            design_capacity = battery_info['charge_full_design'] // 1000  # Convert to mWh
            full_capacity = battery_info['charge_full'] // 1000
            current_capacity = battery_info['charge_now'] // 1000
        elif 'energy_full_design' in battery_info and 'energy_full' in battery_info and 'energy_now' in battery_info:
            design_capacity = battery_info['energy_full_design'] // 1000  # Convert to mWh
            full_capacity = battery_info['energy_full'] // 1000
            current_capacity = battery_info['energy_now'] // 1000
        
        # Calculate wear percentage
        wear_percentage = None
        if design_capacity and full_capacity:
            wear_percentage = ((design_capacity - full_capacity) / design_capacity) * 100
        
        # Get status
        status = battery_info.get('status', 'Unknown')
        
        # Get charge/discharge rates
        charging_rate = None
        discharge_rate = None
        power_draw = None
        
        if 'power_now' in battery_info:
            power_draw = abs(battery_info['power_now']) / 1000000  # Convert to W
            
            if status == 'Charging':
                charging_rate = power_draw
            elif status == 'Discharging':
                discharge_rate = power_draw
        
        # Get charge cycles (not always available)
        charge_cycles = None
        cycle_count_path = f"{battery_path}/cycle_count"
        try:
            if os.path.exists(cycle_count_path):
                with open(cycle_count_path, 'r') as f:
                    charge_cycles = int(f.read().strip())
        except (IOError, PermissionError, ValueError):
            pass
        
        # Estimate health
        estimated_health = None
        if design_capacity and full_capacity:
            estimated_health = (full_capacity / design_capacity) * 100
        
        # Calculate time remaining
        time_remaining = None
        if 'power_now' in battery_info and status == 'Discharging':
            try:
                power_now = abs(battery_info['power_now'])
                if power_now > 0 and current_capacity:
                    time_remaining = (current_capacity * 3600) // power_now  # seconds to hours
            except (ValueError, ZeroDivisionError):
                pass
        
        return BatteryInfo(
            present=present,
            design_capacity=design_capacity,
            current_capacity=current_capacity,
            full_capacity=full_capacity,
            wear_percentage=wear_percentage,
            charge_cycles=charge_cycles,
            charging_rate=charging_rate,
            discharge_rate=discharge_rate,
            estimated_health=estimated_health,
            power_draw=power_draw,
            percentage=percentage,
            time_remaining=time_remaining,
            status=status
        )
    
    def _get_macos_battery_info(self) -> Optional[BatteryInfo]:
        """Get battery info on macOS."""
        try:
            # Use system_profiler to get battery info
            result = subprocess.run(['system_profiler', 'SPPowerDataType'], 
                                  capture_output=True, text=True, timeout=10)
            if result.returncode != 0:
                return None
            
            output = result.stdout
            
            # Parse battery information
            battery_info = {}
            
            for line in output.split('\n'):
                if ':' in line:
                    key, value = line.split(':', 1)
                    key = key.strip()
                    value = value.strip()
                    battery_info[key] = value
            
            # Extract relevant information
            present = 'Battery Information' in output
            
            if not present:
                return None
            
            # Get capacity information
            percentage = 0.0
            if 'Charge Remaining (percentage)' in battery_info:
                try:
                    percentage = float(battery_info['Charge Remaining (percentage)'].replace('%', ''))
                except ValueError:
                    pass
            
            # Get capacity values
            design_capacity = None
            full_capacity = None
            current_capacity = None
            
            if 'Amperage' in battery_info:
                try:
                    current_capacity = int(battery_info['Amperage'])
                except ValueError:
                    pass
            
            # Get status
            status = "Unknown"
            if 'Battery Power' in battery_info:
                status = "Discharging"
            elif 'AC Power' in battery_info:
                status = "Charging"
            
            # Get charge cycles
            charge_cycles = None
            if 'Cycle Count' in battery_info:
                try:
                    charge_cycles = int(battery_info['Cycle Count'])
                except ValueError:
                    pass
            
            # Get health
            estimated_health = None
            if 'Battery Health' in battery_info:
                health_str = battery_info['Battery Health'].lower()
                if 'good' in health_str:
                    estimated_health = 80.0
                elif 'fair' in health_str:
                    estimated_health = 60.0
                elif 'poor' in health_str:
                    estimated_health = 40.0
            
            # Get time remaining
            time_remaining = None
            if 'Time Remaining' in battery_info:
                time_str = battery_info['Time Remaining']
                # Parse time like "2:30" or "Unknown"
                if ':' in time_str and 'Unknown' not in time_str:
                    try:
                        hours, minutes = map(int, time_str.split(':'))
                        time_remaining = hours * 60 + minutes  # Convert to minutes
                    except ValueError:
                        pass
            
            return BatteryInfo(
                present=present,
                design_capacity=design_capacity,
                current_capacity=current_capacity,
                full_capacity=full_capacity,
                charge_cycles=charge_cycles,
                estimated_health=estimated_health,
                percentage=percentage,
                time_remaining=time_remaining,
                status=status
            )
            
        except subprocess.TimeoutExpired:
            return None
    
    def _get_psutil_battery_info(self) -> Optional[BatteryInfo]:
        """Get battery info using psutil as fallback."""
        if not PSUTIL_AVAILABLE:
            return None
        
        try:
            battery = psutil.sensors_battery()
            if not battery:
                return None
            
            return BatteryInfo(
                present=True,
                percentage=battery.percent,
                time_remaining=int(battery.secsleft) if battery.secsleft != -1 else None,
                power_draw=battery.power if hasattr(battery, 'power') else None,
                status="Charging" if battery.power_plugged else "Discharging"
            )
            
        except Exception:
            return None
    
    def _find_linux_battery_path(self) -> Optional[str]:
        """Find the battery path in /sys/class/power_supply."""
        power_supply_path = "/sys/class/power_supply"
        
        if not os.path.exists(power_supply_path):
            return None
        
        # Look for battery directories
        for item in os.listdir(power_supply_path):
            item_path = f"{power_supply_path}/{item}"
            if os.path.isdir(item_path):
                # Check if this is a battery
                try:
                    with open(f"{item_path}/type", 'r') as f:
                        device_type = f.read().strip()
                        if device_type == 'Battery':
                            return item_path
                except (IOError, PermissionError):
                    continue
        
        return None
    
    def get_realtime_metrics(self) -> Dict:
        """Get real-time battery metrics."""
        metrics = {}
        
        # Get current battery info
        battery_info = self.get_battery_info()
        if battery_info:
            metrics['battery_percentage'] = battery_info.percentage
            metrics['battery_status'] = battery_info.status
            metrics['battery_power_draw'] = battery_info.power_draw
            metrics['battery_time_remaining'] = battery_info.time_remaining
            
            # Calculate health score
            if battery_info.estimated_health:
                metrics['battery_health_score'] = battery_info.estimated_health
            elif battery_info.wear_percentage:
                metrics['battery_health_score'] = max(0, 100 - battery_info.wear_percentage)
            else:
                metrics['battery_health_score'] = 100  # Unknown, assume good
        
        return metrics

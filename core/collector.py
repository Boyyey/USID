"""
Main data collector that orchestrates all system information gathering.
"""
import platform
import socket
from datetime import datetime
from typing import Dict, List, Optional

from .models import (
    SystemInfo, SystemSnapshot, Architecture,
    CPUInfo, GPUInfo, MemoryInfo, StorageInfo, StorageType,
    BatteryInfo, MotherboardInfo, NetworkInterface
)
from .permissions import PermissionManager, RequiredPermission
from ..modules.cpu import CPUCollector
from ..modules.gpu import GPUCollector
from ..modules.memory import MemoryCollector
from ..modules.storage import StorageCollector
from ..modules.battery import BatteryCollector
from ..modules.motherboard import MotherboardCollector
from ..modules.network import NetworkCollector
from ..modules.os import OSCollector


class SystemCollector:
    """Main system information collector."""
    
    def __init__(self, permission_manager: Optional[PermissionManager] = None):
        self.permission_manager = permission_manager or PermissionManager()
        self.os_collector = OSCollector()
        
        # Initialize module collectors
        self.cpu_collector = CPUCollector(self.permission_manager)
        self.gpu_collector = GPUCollector(self.permission_manager)
        self.memory_collector = MemoryCollector(self.permission_manager)
        self.storage_collector = StorageCollector(self.permission_manager)
        self.battery_collector = BatteryCollector(self.permission_manager)
        self.motherboard_collector = MotherboardCollector(self.permission_manager)
        self.network_collector = NetworkCollector(self.permission_manager)
    
    def collect_static_info(self) -> SystemInfo:
        """Collect static hardware information."""
        # OS and system info
        os_info = self.os_collector.get_os_info()
        
        # Hardware components
        cpu_info = self.cpu_collector.get_cpu_info()
        gpu_info = self.gpu_collector.get_gpu_info()
        memory_info = self.memory_collector.get_memory_info()
        storage_info = self.storage_collector.get_storage_info()
        battery_info = self.battery_collector.get_battery_info()
        motherboard_info = self.motherboard_collector.get_motherboard_info()
        network_info = self.network_collector.get_network_info()
        
        return SystemInfo(
            hostname=socket.gethostname(),
            os_name=os_info["name"],
            os_version=os_info["version"],
            os_architecture=os_info["architecture"],
            uptime=os_info["uptime"],
            cpu=cpu_info,
            gpu=gpu_info,
            memory=memory_info,
            storage=storage_info,
            battery=battery_info,
            motherboard=motherboard_info,
            network=network_info
        )
    
    def collect_realtime_snapshot(self) -> SystemSnapshot:
        """Collect real-time system snapshot."""
        # Get static info as base
        static_info = self.collect_static_info()
        
        # Add real-time metrics
        realtime_data = self._collect_realtime_metrics()
        
        return SystemSnapshot(
            **static_info.dict(),
            **realtime_data
        )
    
    def _collect_realtime_metrics(self) -> Dict:
        """Collect real-time performance metrics."""
        metrics = {}
        
        # CPU real-time data
        cpu_metrics = self.cpu_collector.get_realtime_metrics()
        metrics.update(cpu_metrics)
        
        # GPU real-time data
        gpu_metrics = self.gpu_collector.get_realtime_metrics()
        metrics.update(gpu_metrics)
        
        # Memory real-time data
        memory_metrics = self.memory_collector.get_realtime_metrics()
        metrics.update(memory_metrics)
        
        # Storage real-time data
        storage_metrics = self.storage_collector.get_realtime_metrics()
        metrics.update(storage_metrics)
        
        # Battery real-time data
        battery_metrics = self.battery_collector.get_realtime_metrics()
        metrics.update(battery_metrics)
        
        # Network real-time data
        network_metrics = self.network_collector.get_realtime_metrics()
        metrics.update(network_metrics)
        
        # OS real-time data
        os_metrics = self.os_collector.get_realtime_metrics()
        metrics.update(os_metrics)
        
        return metrics
    
    def get_permission_summary(self) -> Dict:
        """Get summary of available permissions."""
        return self.permission_manager.get_permission_summary()
    
    def is_admin_required(self) -> bool:
        """Check if admin privileges are required for full functionality."""
        missing_permissions = self.permission_manager.get_missing_permissions([
            RequiredPermission.STORAGE_SMART,
            RequiredPermission.NETWORK_ADMIN,
            RequiredPermission.SYSTEM_LOGS
        ])
        return len(missing_permissions) > 0
    
    def get_fallback_data(self, missing_permissions: List[RequiredPermission]) -> Dict:
        """Get fallback data for missing permissions."""
        fallback = {}
        for perm in missing_permissions:
            fallback[perm.value] = self.permission_manager.degrade_gracefully(perm)
        return fallback


class RealtimeCollector:
    """Specialized collector for real-time monitoring."""
    
    def __init__(self, system_collector: SystemCollector):
        self.system_collector = system_collector
        self.previous_snapshot: Optional[SystemSnapshot] = None
    
    def collect_delta(self) -> SystemSnapshot:
        """Collect snapshot with delta calculations."""
        current = self.system_collector.collect_realtime_snapshot()
        
        if self.previous_snapshot:
            # Calculate deltas (rates, changes, etc.)
            self._calculate_deltas(current, self.previous_snapshot)
        
        self.previous_snapshot = current
        return current
    
    def _calculate_deltas(self, current: SystemSnapshot, previous: SystemSnapshot):
        """Calculate delta metrics between snapshots."""
        time_delta = (current.timestamp - previous.timestamp).total_seconds()
        if time_delta <= 0:
            return
        
        # Calculate throughput rates
        if hasattr(current, 'disk_io_read') and hasattr(previous, 'disk_io_read'):
            current.disk_io_read = (current.disk_io_read - previous.disk_io_read) / time_delta
            current.disk_io_write = (current.disk_io_write - previous.disk_io_write) / time_delta
        
        if hasattr(current, 'network_io_sent') and hasattr(previous, 'network_io_sent'):
            current.network_io_sent = (current.network_io_sent - previous.network_io_sent) / time_delta
            current.network_io_recv = (current.network_io_recv - previous.network_io_recv) / time_delta
        
        # Update network interface throughput
        for i, interface in enumerate(current.network):
            if i < len(previous.network):
                prev_iface = previous.network[i]
                interface.throughput_up = (interface.bytes_sent - prev_iface.bytes_sent) * 8 / (time_delta * 1024 * 1024)  # Mbps
                interface.throughput_down = (interface.bytes_recv - prev_iface.bytes_recv) * 8 / (time_delta * 1024 * 1024)  # Mbps

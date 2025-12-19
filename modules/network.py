"""
Network information collector for cross-platform hardware detection.
"""
import platform
import os
import socket
import subprocess
import re
from typing import Dict, List, Optional

try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False

from core.models import NetworkInterface
from core.permissions import PermissionManager, RequiredPermission


class NetworkCollector:
    """Collects network information across different platforms."""
    
    def __init__(self, permission_manager: PermissionManager):
        self.permission_manager = permission_manager
        self.system = platform.system().lower()
    
    def get_network_info(self) -> List[NetworkInterface]:
        """Get comprehensive network information."""
        interfaces = []
        
        if PSUTIL_AVAILABLE:
            # Get network interface stats
            net_if_addrs = psutil.net_if_addrs()
            net_if_stats = psutil.net_if_stats()
            net_io_counters = psutil.net_io_counters(pernic=True)
            
            for interface_name in net_if_addrs:
                # Skip loopback interfaces
                if interface_name.startswith('lo'):
                    continue
                
                # Get interface addresses
                addresses = net_if_addrs[interface_name]
                ip_addresses = []
                mac_address = None
                
                for addr in addresses:
                    if addr.family == socket.AF_INET:
                        ip_addresses.append(addr.address)
                    elif addr.family == socket.AF_PACKET:
                        mac_address = addr.address
                
                # Get interface stats
                stats = net_if_stats.get(interface_name)
                if stats:
                    is_up = stats.isup
                    link_speed = stats.speed if stats.speed > 0 else None
                else:
                    is_up = False
                    link_speed = None
                
                # Get interface type
                interface_type = self._determine_interface_type(interface_name)
                
                # Get signal strength for WiFi (platform-specific)
                signal_strength = self._get_wifi_signal_strength(interface_name)
                
                # Get I/O counters
                io_counters = net_io_counters.get(interface_name)
                bytes_sent = io_counters.bytes_sent if io_counters else 0
                bytes_recv = io_counters.bytes_recv if io_counters else 0
                packets_sent = io_counters.packets_sent if io_counters else 0
                packets_recv = io_counters.packets_recv if io_counters else 0
                
                network_interface = NetworkInterface(
                    name=interface_name,
                    mac_address=mac_address or "Unknown",
                    ip_addresses=ip_addresses,
                    link_speed=link_speed,
                    is_up=is_up,
                    interface_type=interface_type,
                    signal_strength=signal_strength,
                    bytes_sent=bytes_sent,
                    bytes_recv=bytes_recv,
                    packets_sent=packets_sent,
                    packets_recv=packets_recv
                )
                
                interfaces.append(network_interface)
        
        return interfaces
    
    def _determine_interface_type(self, interface_name: str) -> str:
        """Determine interface type from name."""
        name_lower = interface_name.lower()
        
        if any(keyword in name_lower for keyword in ['wifi', 'wlan', 'wlp', 'wl']):
            return "WiFi"
        elif any(keyword in name_lower for keyword in ['ethernet', 'eth', 'enp', 'en0', 'en1']):
            return "Ethernet"
        elif any(keyword in name_lower for keyword in ['bluetooth', 'bluetooth', 'bt']):
            return "Bluetooth"
        elif any(keyword in name_lower for keyword in ['vpn', 'tun', 'tap']):
            return "VPN"
        elif any(keyword in name_lower for keyword in ['docker', 'virbr', 'veth']):
            return "Virtual"
        else:
            return "Unknown"
    
    def _get_wifi_signal_strength(self, interface_name: str) -> Optional[int]:
        """Get WiFi signal strength if available."""
        if self.system == "linux":
            return self._get_linux_wifi_signal_strength(interface_name)
        elif self.system == "darwin":
            return self._get_macos_wifi_signal_strength(interface_name)
        elif self.system == "windows":
            return self._get_windows_wifi_signal_strength(interface_name)
        
        return None
    
    def _get_linux_wifi_signal_strength(self, interface_name: str) -> Optional[int]:
        """Get WiFi signal strength on Linux."""
        try:
            # Try using iwconfig
            result = subprocess.run(['iwconfig', interface_name], 
                                  capture_output=True, text=True, timeout=5)
            if result.returncode == 0:
                for line in result.stdout.split('\n'):
                    if 'Signal level=' in line:
                        # Parse signal level like "Signal level=-50 dBm"
                        signal_match = re.search(r'Signal level=(-?\d+)', line)
                        if signal_match:
                            signal_dbm = int(signal_match.group(1))
                            # Convert dBm to percentage (rough approximation)
                            # -30 dBm = 100%, -90 dBm = 0%
                            percentage = max(0, min(100, (signal_dbm + 90) * 100 / 60))
                            return int(percentage)
            
            # Try using iw
            result = subprocess.run(['iw', 'dev', interface_name, 'link'], 
                                  capture_output=True, text=True, timeout=5)
            if result.returncode == 0:
                for line in result.stdout.split('\n'):
                    if 'signal:' in line:
                        signal_match = re.search(r'signal:\s*(-?\d+)', line)
                        if signal_match:
                            signal_dbm = int(signal_match.group(1))
                            percentage = max(0, min(100, (signal_dbm + 90) * 100 / 60))
                            return int(percentage)
                            
        except (subprocess.TimeoutExpired, FileNotFoundError):
            pass
        
        return None
    
    def _get_macos_wifi_signal_strength(self, interface_name: str) -> Optional[int]:
        """Get WiFi signal strength on macOS."""
        try:
            # Use airport command (available on macOS)
            result = subprocess.run(['/System/Library/PrivateFrameworks/Apple80211.framework/Versions/Current/Resources/airport', '-I'], 
                                  capture_output=True, text=True, timeout=5)
            if result.returncode == 0:
                for line in result.stdout.split('\n'):
                    if 'agrCtlRSSI:' in line:
                        # RSSI is in dBm
                        rssi_match = re.search(r'agrCtlRSSI:\s*(-?\d+)', line)
                        if rssi_match:
                            rssi = int(rssi_match.group(1))
                            # Convert RSSI to percentage
                            percentage = max(0, min(100, (rssi + 90) * 100 / 60))
                            return int(percentage)
        except (subprocess.TimeoutExpired, FileNotFoundError):
            pass
        
        return None
    
    def _get_windows_wifi_signal_strength(self, interface_name: str) -> Optional[int]:
        """Get WiFi signal strength on Windows."""
        try:
            import wmi
            c = wmi.WMI()
            
            # Get wireless network interfaces
            for interface in c.Win32_NetworkAdapter():
                if interface.NetConnectionID == interface_name and interface.NetConnectionStatus == 2:
                    # Try to get signal strength (may not be available through WMI)
                    # This would typically require specialized WiFi APIs
                    pass
                    
        except ImportError:
            pass
        
        return None
    
    def get_realtime_metrics(self) -> Dict:
        """Get real-time network metrics."""
        metrics = {}
        
        if PSUTIL_AVAILABLE:
            # Get network I/O counters
            net_io = psutil.net_io_counters()
            if net_io:
                metrics['network_io_sent'] = net_io.bytes_sent * 8 / (1024 * 1024)  # Convert to Mbps
                metrics['network_io_recv'] = net_io.bytes_recv * 8 / (1024 * 1024)
                metrics['network_packets_sent'] = net_io.packets_sent
                metrics['network_packets_recv'] = net_io.packets_recv
                metrics['network_errin'] = net_io.errin
                metrics['network_errout'] = net_io.errout
                metrics['network_dropin'] = net_io.dropin
                metrics['network_dropout'] = net_io.dropout
            
            # Get per-interface I/O counters
            net_io_per_nic = psutil.net_io_counters(pernic=True)
            metrics['per_interface_io'] = {}
            
            for interface_name, io_stats in net_io_per_nic.items():
                if not interface_name.startswith('lo'):  # Skip loopback
                    metrics['per_interface_io'][interface_name] = {
                        'bytes_sent': io_stats.bytes_sent,
                        'bytes_recv': io_stats.bytes_recv,
                        'packets_sent': io_stats.packets_sent,
                        'packets_recv': io_stats.packets_recv,
                        'errin': io_stats.errin,
                        'errout': io_stats.errout,
                        'dropin': io_stats.dropin,
                        'dropout': io_stats.dropout
                    }
            
            # Calculate packet loss
            total_packets_sent = sum(io.packets_sent for io in net_io_per_nic.values())
            total_packets_recv = sum(io.packets_recv for io in net_io_per_nic.values())
            total_errors = sum(io.errin + io.errout for io in net_io_per_nic.values())
            
            if total_packets_sent > 0:
                metrics['packet_loss'] = (total_errors / total_packets_sent) * 100
            else:
                metrics['packet_loss'] = 0.0
        
        # Test network latency
        latency = self._test_network_latency()
        if latency:
            metrics['network_latency'] = latency
        
        return metrics
    
    def _test_network_latency(self) -> Optional[float]:
        """Test network latency to a reliable host."""
        test_hosts = ['8.8.8.8', '1.1.1.1', 'google.com']
        
        for host in test_hosts:
            try:
                if self.system == "windows":
                    cmd = ['ping', '-n', '1', host]
                else:
                    cmd = ['ping', '-c', '1', host]
                
                result = subprocess.run(cmd, capture_output=True, text=True, timeout=3)
                if result.returncode == 0:
                    # Parse ping output for latency
                    if self.system == "windows":
                        # Windows ping output: "time=23ms"
                        time_match = re.search(r'time=(\d+)ms', result.stdout)
                    else:
                        # Unix ping output: "time=23.456 ms"
                        time_match = re.search(r'time=(\d+\.?\d*)\s*ms', result.stdout)
                    
                    if time_match:
                        return float(time_match.group(1))
                        
            except (subprocess.TimeoutExpired, FileNotFoundError):
                continue
        
        return None
    
    def get_network_interfaces_detailed(self) -> List[Dict]:
        """Get detailed network interface information."""
        detailed_interfaces = []
        
        if self.system == "linux":
            detailed_interfaces.extend(self._get_linux_detailed_interfaces())
        elif self.system == "windows":
            detailed_interfaces.extend(self._get_windows_detailed_interfaces())
        elif self.system == "darwin":
            detailed_interfaces.extend(self._get_macos_detailed_interfaces())
        
        return detailed_interfaces
    
    def _get_linux_detailed_interfaces(self) -> List[Dict]:
        """Get detailed network interface info on Linux."""
        interfaces = []
        
        try:
            # Use ip command to get detailed interface info
            result = subprocess.run(['ip', 'addr', 'show'], 
                                  capture_output=True, text=True, timeout=5)
            if result.returncode == 0:
                current_interface = {}
                for line in result.stdout.split('\n'):
                    if line.strip().startswith(''):
                        # New interface
                        if current_interface:
                            interfaces.append(current_interface)
                        current_interface = {}
                        
                        # Parse interface line
                        match = re.match(r'^\d+:\s+(\w+):', line)
                        if match:
                            current_interface['name'] = match.group(1)
                    elif 'inet' in line and current_interface:
                        # Parse IP address
                        inet_match = re.search(r'inet\s+(\S+)', line)
                        if inet_match:
                            current_interface['ip'] = inet_match.group(1).split('/')[0]
                
                if current_interface:
                    interfaces.append(current_interface)
                    
        except (subprocess.TimeoutExpired, FileNotFoundError):
            pass
        
        return interfaces
    
    def _get_windows_detailed_interfaces(self) -> List[Dict]:
        """Get detailed network interface info on Windows."""
        interfaces = []
        
        try:
            import wmi
            c = wmi.WMI()
            
            for interface in c.Win32_NetworkAdapterConfiguration():
                if interface.IPEnabled:
                    interface_info = {
                        'name': interface.Description,
                        'ip_addresses': interface.IPAddress or [],
                        'mac_address': interface.MACAddress,
                        'subnet_mask': interface.IPSubnet,
                        'default_gateway': interface.DefaultIPGateway,
                        'dns_servers': interface.DNSServerSearchOrder
                    }
                    interfaces.append(interface_info)
                    
        except ImportError:
            pass
        
        return interfaces
    
    def _get_macos_detailed_interfaces(self) -> List[Dict]:
        """Get detailed network interface info on macOS."""
        interfaces = []
        
        try:
            # Use ifconfig command
            result = subprocess.run(['ifconfig'], capture_output=True, text=True, timeout=5)
            if result.returncode == 0:
                current_interface = {}
                for line in result.stdout.split('\n'):
                    if line.strip() and not line.startswith('\t'):
                        # New interface
                        if current_interface:
                            interfaces.append(current_interface)
                        current_interface = {}
                        current_interface['name'] = line.split(':')[0]
                    elif 'inet ' in line and current_interface:
                        # Parse IP address
                        inet_match = re.search(r'inet\s+(\S+)', line)
                        if inet_match:
                            current_interface['ip'] = inet_match.group(1)
                
                if current_interface:
                    interfaces.append(current_interface)
                    
        except subprocess.TimeoutExpired:
            pass
        
        return interfaces

"""
Real-time monitoring system for continuous system data collection.
"""
import time
import threading
import queue
from typing import Dict, List, Optional, Callable, Any
from datetime import datetime, timedelta
from dataclasses import dataclass

from core.models import SystemSnapshot, Alert
from core.collector import SystemCollector, RealtimeCollector
from monitoring.logging import SystemLogger
from monitoring.alerts import AlertManager


@dataclass
class MonitoringConfig:
    """Configuration for real-time monitoring."""
    update_interval: float = 1.0  # seconds
    history_size: int = 3600  # number of snapshots to keep
    enable_logging: bool = True
    enable_alerts: bool = True
    log_file: Optional[str] = None
    alert_thresholds: Dict[str, float] = None
    
    def __post_init__(self):
        if self.alert_thresholds is None:
            self.alert_thresholds = {
                'cpu_usage': 90.0,
                'memory_usage': 90.0,
                'disk_usage': 90.0,
                'gpu_temperature': 85.0,
                'cpu_temperature': 85.0,
                'battery_health': 20.0
            }


class RealtimeMonitor:
    """Real-time system monitoring with configurable intervals and callbacks."""
    
    def __init__(self, config: MonitoringConfig):
        self.config = config
        self.system_collector = SystemCollector()
        self.realtime_collector = RealtimeCollector(self.system_collector)
        self.logger = SystemLogger(config.log_file) if config.enable_logging else None
        self.alert_manager = AlertManager(config.alert_thresholds) if config.enable_alerts else None
        
        # Data storage
        self.history: List[SystemSnapshot] = []
        self.current_snapshot: Optional[SystemSnapshot] = None
        self.callbacks: List[Callable[[SystemSnapshot], None]] = []
        
        # Threading
        self._running = False
        self._monitor_thread: Optional[threading.Thread] = None
        self._data_queue = queue.Queue()
        self._lock = threading.RLock()
        
        # Performance metrics
        self._last_update_time = None
        self._update_count = 0
        self._error_count = 0
    
    def start(self) -> None:
        """Start real-time monitoring."""
        if self._running:
            return
        
        self._running = True
        self._monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self._monitor_thread.start()
        
        if self.logger:
            self.logger.info("Real-time monitoring started")
    
    def stop(self) -> None:
        """Stop real-time monitoring."""
        self._running = False
        
        if self._monitor_thread and self._monitor_thread.is_alive():
            self._monitor_thread.join(timeout=5.0)
        
        if self.logger:
            self.logger.info("Real-time monitoring stopped")
    
    def add_callback(self, callback: Callable[[SystemSnapshot], None]) -> None:
        """Add a callback function to be called on each update."""
        with self._lock:
            self.callbacks.append(callback)
    
    def remove_callback(self, callback: Callable[[SystemSnapshot], None]) -> None:
        """Remove a callback function."""
        with self._lock:
            if callback in self.callbacks:
                self.callbacks.remove(callback)
    
    def get_current_snapshot(self) -> Optional[SystemSnapshot]:
        """Get the most recent system snapshot."""
        with self._lock:
            return self.current_snapshot
    
    def get_history(self, duration_minutes: Optional[int] = None) -> List[SystemSnapshot]:
        """Get historical snapshots, optionally filtered by duration."""
        with self._lock:
            if duration_minutes is None:
                return self.history.copy()
            
            cutoff_time = datetime.now() - timedelta(minutes=duration_minutes)
            return [snapshot for snapshot in self.history 
                   if snapshot.timestamp >= cutoff_time]
    
    def get_performance_stats(self) -> Dict[str, Any]:
        """Get monitoring performance statistics."""
        with self._lock:
            return {
                'running': self._running,
                'update_count': self._update_count,
                'error_count': self._error_count,
                'error_rate': (self._error_count / max(1, self._update_count)) * 100,
                'last_update': self._last_update_time,
                'history_size': len(self.history),
                'update_interval': self.config.update_interval
            }
    
    def _monitor_loop(self) -> None:
        """Main monitoring loop running in separate thread."""
        while self._running:
            try:
                start_time = time.time()
                
                # Collect system snapshot
                snapshot = self.realtime_collector.collect_delta()
                
                # Update current snapshot and history
                with self._lock:
                    self.current_snapshot = snapshot
                    self.history.append(snapshot)
                    
                    # Maintain history size
                    if len(self.history) > self.config.history_size:
                        self.history.pop(0)
                    
                    self._update_count += 1
                    self._last_update_time = datetime.now()
                
                # Process callbacks
                self._process_callbacks(snapshot)
                
                # Handle logging
                if self.logger:
                    self.logger.log_snapshot(snapshot)
                
                # Handle alerts
                if self.alert_manager:
                    alerts = self.alert_manager.check_alerts(snapshot)
                    if alerts:
                        self._handle_alerts(alerts)
                
                # Calculate sleep time to maintain interval
                elapsed = time.time() - start_time
                sleep_time = max(0, self.config.update_interval - elapsed)
                
                if sleep_time > 0:
                    time.sleep(sleep_time)
                
            except Exception as e:
                with self._lock:
                    self._error_count += 1
                
                if self.logger:
                    self.logger.error(f"Monitoring error: {e}")
                
                # Sleep on error to prevent rapid error loops
                time.sleep(self.config.update_interval)
    
    def _process_callbacks(self, snapshot: SystemSnapshot) -> None:
        """Process all registered callbacks."""
        with self._lock:
            callbacks = self.callbacks.copy()
        
        for callback in callbacks:
            try:
                callback(snapshot)
            except Exception as e:
                if self.logger:
                    self.logger.error(f"Callback error: {e}")
    
    def _handle_alerts(self, alerts: List[Alert]) -> None:
        """Handle generated alerts."""
        for alert in alerts:
            if self.logger:
                self.logger.warning(f"ALERT: {alert.message}")
            
            # Could add additional alert handling here (email, notifications, etc.)
    
    def get_aggregated_metrics(self, window_minutes: int = 5) -> Dict[str, Any]:
        """Get aggregated metrics over a time window."""
        history = self.get_history(window_minutes)
        
        if not history:
            return {}
        
        # Calculate aggregates
        cpu_usages = [snapshot.cpu.utilization for snapshot in history]
        memory_usages = [snapshot.memory.usage_percentage for snapshot in history]
        gpu_temps = []
        
        for snapshot in history:
            for gpu in snapshot.gpu:
                if gpu.temperature:
                    gpu_temps.append(gpu.temperature)
        
        return {
            'time_window_minutes': window_minutes,
            'sample_count': len(history),
            'cpu': {
                'avg_usage': sum(cpu_usages) / len(cpu_usages),
                'max_usage': max(cpu_usages),
                'min_usage': min(cpu_usages)
            },
            'memory': {
                'avg_usage': sum(memory_usages) / len(memory_usages),
                'max_usage': max(memory_usages),
                'min_usage': min(memory_usages)
            },
            'gpu': {
                'avg_temperature': sum(gpu_temps) / len(gpu_temps) if gpu_temps else None,
                'max_temperature': max(gpu_temps) if gpu_temps else None,
                'min_temperature': min(gpu_temps) if gpu_temps else None
            }
        }


class PerformanceProfiler:
    """Profiles system performance during monitoring."""
    
    def __init__(self):
        self.metrics: Dict[str, List[float]] = {}
        self.start_time: Optional[datetime] = None
    
    def start_profiling(self) -> None:
        """Start performance profiling."""
        self.start_time = datetime.now()
        self.metrics = {}
    
    def record_metric(self, name: str, value: float) -> None:
        """Record a performance metric."""
        if name not in self.metrics:
            self.metrics[name] = []
        self.metrics[name].append(value)
    
    def get_profile_summary(self) -> Dict[str, Any]:
        """Get performance profile summary."""
        if not self.start_time or not self.metrics:
            return {}
        
        duration = (datetime.now() - self.start_time).total_seconds()
        
        summary = {
            'duration_seconds': duration,
            'metrics': {}
        }
        
        for name, values in self.metrics.items():
            if values:
                summary['metrics'][name] = {
                    'count': len(values),
                    'avg': sum(values) / len(values),
                    'min': min(values),
                    'max': max(values),
                    'rate_per_second': len(values) / duration
                }
        
        return summary


class ResourceMonitor:
    """Monitors the monitoring system's own resource usage."""
    
    def __init__(self):
        self.cpu_samples: List[float] = []
        self.memory_samples: List[float] = []
        self.start_time = datetime.now()
    
    def sample(self) -> Dict[str, float]:
        """Sample current resource usage."""
        try:
            import psutil
            
            # Get current process
            process = psutil.Process()
            
            cpu_percent = process.cpu_percent()
            memory_info = process.memory_info()
            memory_mb = memory_info.rss / (1024 * 1024)
            
            self.cpu_samples.append(cpu_percent)
            self.memory_samples.append(memory_mb)
            
            return {
                'cpu_percent': cpu_percent,
                'memory_mb': memory_mb,
                'memory_percent': (memory_info.rss / psutil.virtual_memory().total) * 100
            }
            
        except ImportError:
            return {}
    
    def get_summary(self) -> Dict[str, Any]:
        """Get resource usage summary."""
        if not self.cpu_samples or not self.memory_samples:
            return {}
        
        duration = (datetime.now() - self.start_time).total_seconds()
        
        return {
            'duration_seconds': duration,
            'cpu': {
                'avg': sum(self.cpu_samples) / len(self.cpu_samples),
                'max': max(self.cpu_samples),
                'min': min(self.cpu_samples),
                'samples': len(self.cpu_samples)
            },
            'memory': {
                'avg_mb': sum(self.memory_samples) / len(self.memory_samples),
                'max_mb': max(self.memory_samples),
                'min_mb': min(self.memory_samples),
                'samples': len(self.memory_samples)
            }
        }


class MonitoringController:
    """High-level controller for the monitoring system."""
    
    def __init__(self, config: MonitoringConfig):
        self.config = config
        self.monitor = RealtimeMonitor(config)
        self.profiler = PerformanceProfiler()
        self.resource_monitor = ResourceMonitor()
        
        self._resource_monitor_thread: Optional[threading.Thread] = None
        self._resource_monitor_running = False
    
    def start(self) -> None:
        """Start the complete monitoring system."""
        self.monitor.start()
        self.profiler.start_profiling()
        self._start_resource_monitoring()
    
    def stop(self) -> None:
        """Stop the complete monitoring system."""
        self.monitor.stop()
        self._stop_resource_monitoring()
    
    def get_system_status(self) -> Dict[str, Any]:
        """Get comprehensive system status."""
        return {
            'monitoring': self.monitor.get_performance_stats(),
            'profiling': self.profiler.get_profile_summary(),
            'resource_usage': self.resource_monitor.get_summary(),
            'current_snapshot': self.monitor.get_current_snapshot(),
            'recent_alerts': []  # Would be populated by alert manager
        }
    
    def _start_resource_monitoring(self) -> None:
        """Start resource monitoring in separate thread."""
        self._resource_monitor_running = True
        self._resource_monitor_thread = threading.Thread(
            target=self._resource_monitor_loop, daemon=True
        )
        self._resource_monitor_thread.start()
    
    def _stop_resource_monitoring(self) -> None:
        """Stop resource monitoring."""
        self._resource_monitor_running = False
        if self._resource_monitor_thread and self._resource_monitor_thread.is_alive():
            self._resource_monitor_thread.join(timeout=2.0)
    
    def _resource_monitor_loop(self) -> None:
        """Resource monitoring loop."""
        while self._resource_monitor_running:
            try:
                self.resource_monitor.sample()
                time.sleep(5.0)  # Sample every 5 seconds
            except Exception:
                time.sleep(5.0)

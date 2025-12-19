"""
Alert system for monitoring system health and performance thresholds.
"""
import threading
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Callable, Any
from dataclasses import dataclass

from core.models import SystemSnapshot, Alert, BottleneckType


@dataclass
class AlertThreshold:
    """Configuration for alert thresholds."""
    metric_name: str
    warning_threshold: float
    critical_threshold: float
    enabled: bool = True
    cooldown_minutes: int = 5
    consecutive_violations: int = 2


class AlertRule:
    """Base class for alert rules."""
    
    def __init__(self, name: str, threshold: AlertThreshold):
        self.name = name
        self.threshold = threshold
        self.violation_count = 0
        self.last_alert_time: Optional[datetime] = None
    
    def check(self, snapshot: SystemSnapshot) -> Optional[Alert]:
        """Check if this rule triggers an alert."""
        value = self._extract_value(snapshot)
        if value is None:
            return None
        
        severity, threshold_value = self._evaluate_threshold(value)
        if severity:
            # Check cooldown period
            if self.last_alert_time:
                time_since_last = datetime.now() - self.last_alert_time
                if time_since_last.total_seconds() < self.threshold.cooldown_minutes * 60:
                    return None
            
            # Check consecutive violations
            if severity == "WARNING":
                self.violation_count += 1
                if self.violation_count < self.threshold.consecutive_violations:
                    return None
            else:  # CRITICAL
                self.violation_count += 1
                # Critical alerts trigger immediately
            
            alert = Alert(
                severity=severity,
                component=self.name,
                message=self._generate_message(value, threshold_value),
                value=value,
                threshold=threshold_value
            )
            
            self.last_alert_time = datetime.now()
            return alert
        else:
            # Reset violation count if threshold is not exceeded
            self.violation_count = 0
            return None
    
    def _extract_value(self, snapshot: SystemSnapshot) -> Optional[float]:
        """Extract the relevant value from the snapshot."""
        raise NotImplementedError
    
    def _evaluate_threshold(self, value: float) -> tuple[Optional[str], Optional[float]]:
        """Evaluate the value against thresholds."""
        if value >= self.threshold.critical_threshold:
            return "CRITICAL", self.threshold.critical_threshold
        elif value >= self.threshold.warning_threshold:
            return "WARNING", self.threshold.warning_threshold
        return None, None
    
    def _generate_message(self, value: float, threshold: float) -> str:
        """Generate alert message."""
        return f"{self.name} threshold exceeded: {value:.1f} (threshold: {threshold:.1f})"


class CPUUsageAlert(AlertRule):
    """Alert rule for CPU usage."""
    
    def _extract_value(self, snapshot: SystemSnapshot) -> Optional[float]:
        return snapshot.cpu.utilization
    
    def _generate_message(self, value: float, threshold: float) -> str:
        return f"High CPU usage detected: {value:.1f}% (threshold: {threshold:.1f}%)"


class CPUTemperatureAlert(AlertRule):
    """Alert rule for CPU temperature."""
    
    def _extract_value(self, snapshot: SystemSnapshot) -> Optional[float]:
        return snapshot.cpu.temperature
    
    def _evaluate_threshold(self, value: float) -> tuple[Optional[str], Optional[float]]:
        if value is None:
            return None, None
        
        if value >= self.threshold.critical_threshold:
            return "CRITICAL", self.threshold.critical_threshold
        elif value >= self.threshold.warning_threshold:
            return "WARNING", self.threshold.warning_threshold
        return None, None
    
    def _generate_message(self, value: float, threshold: float) -> str:
        return f"High CPU temperature detected: {value:.1f}°C (threshold: {threshold:.1f}°C)"


class MemoryUsageAlert(AlertRule):
    """Alert rule for memory usage."""
    
    def _extract_value(self, snapshot: SystemSnapshot) -> Optional[float]:
        return snapshot.memory.usage_percentage
    
    def _generate_message(self, value: float, threshold: float) -> str:
        return f"High memory usage detected: {value:.1f}% (threshold: {threshold:.1f}%)"


class MemoryPressureAlert(AlertRule):
    """Alert rule for memory pressure."""
    
    def _extract_value(self, snapshot: SystemSnapshot) -> Optional[float]:
        return snapshot.memory_pressure
    
    def _generate_message(self, value: float, threshold: float) -> str:
        return f"High memory pressure detected: {value:.1f} (threshold: {threshold:.1f})"


class DiskUsageAlert(AlertRule):
    """Alert rule for disk usage."""
    
    def __init__(self, name: str, threshold: AlertThreshold, device_path: str = "/"):
        super().__init__(name, threshold)
        self.device_path = device_path
    
    def _extract_value(self, snapshot: SystemSnapshot) -> Optional[float]:
        for storage in snapshot.storage:
            if storage.device == self.device_path or storage.device.endswith(self.device_path):
                return storage.usage_percentage
        return None
    
    def _generate_message(self, value: float, threshold: float) -> str:
        return f"High disk usage on {self.device_path}: {value:.1f}% (threshold: {threshold:.1f}%)"


class BatteryHealthAlert(AlertRule):
    """Alert rule for battery health."""
    
    def _extract_value(self, snapshot: SystemSnapshot) -> Optional[float]:
        if snapshot.battery and snapshot.battery.estimated_health is not None:
            return snapshot.battery.estimated_health
        return None
    
    def _evaluate_threshold(self, value: float) -> tuple[Optional[str], Optional[float]]:
        # For battery health, lower values are worse
        if value <= self.threshold.critical_threshold:
            return "CRITICAL", self.threshold.critical_threshold
        elif value <= self.threshold.warning_threshold:
            return "WARNING", self.threshold.warning_threshold
        return None, None
    
    def _generate_message(self, value: float, threshold: float) -> str:
        return f"Low battery health detected: {value:.1f}% (threshold: {threshold:.1f}%)"


class GPUTemperatureAlert(AlertRule):
    """Alert rule for GPU temperature."""
    
    def __init__(self, name: str, threshold: AlertThreshold, gpu_index: int = 0):
        super().__init__(name, threshold)
        self.gpu_index = gpu_index
    
    def _extract_value(self, snapshot: SystemSnapshot) -> Optional[float]:
        if len(snapshot.gpu) > self.gpu_index:
            return snapshot.gpu[self.gpu_index].temperature
        return None
    
    def _evaluate_threshold(self, value: float) -> tuple[Optional[str], Optional[float]]:
        if value is None:
            return None, None
        
        if value >= self.threshold.critical_threshold:
            return "CRITICAL", self.threshold.critical_threshold
        elif value >= self.threshold.warning_threshold:
            return "WARNING", self.threshold.warning_threshold
        return None, None
    
    def _generate_message(self, value: float, threshold: float) -> str:
        return f"High GPU {self.gpu_index} temperature detected: {value:.1f}°C (threshold: {threshold:.1f}°C)"


class GPUUsageAlert(AlertRule):
    """Alert rule for GPU usage."""
    
    def __init__(self, name: str, threshold: AlertThreshold, gpu_index: int = 0):
        super().__init__(name, threshold)
        self.gpu_index = gpu_index
    
    def _extract_value(self, snapshot: SystemSnapshot) -> Optional[float]:
        if len(snapshot.gpu) > self.gpu_index:
            return snapshot.gpu[self.gpu_index].utilization
        return None
    
    def _generate_message(self, value: float, threshold: float) -> str:
        return f"High GPU {self.gpu_index} usage detected: {value:.1f}% (threshold: {threshold:.1f}%)"


class SystemLoadAlert(AlertRule):
    """Alert rule for system load average."""
    
    def _extract_value(self, snapshot: SystemSnapshot) -> Optional[float]:
        return getattr(snapshot, 'cpu_load_1min', None)
    
    def _generate_message(self, value: float, threshold: float) -> str:
        return f"High system load detected: {value:.2f} (threshold: {threshold:.2f})"


class AlertManager:
    """Manages alert rules and notification system."""
    
    def __init__(self, custom_thresholds: Optional[Dict[str, float]] = None):
        self.rules: List[AlertRule] = []
        self.alert_handlers: List[Callable[[Alert], None]] = []
        self._lock = threading.RLock()
        
        # Default thresholds
        default_thresholds = {
            'cpu_usage': (80.0, 95.0),
            'cpu_temperature': (75.0, 85.0),
            'memory_usage': (80.0, 90.0),
            'memory_pressure': (70.0, 85.0),
            'disk_usage': (85.0, 95.0),
            'battery_health': (30.0, 20.0),
            'gpu_temperature': (80.0, 90.0),
            'gpu_usage': (90.0, 95.0),
            'system_load': (2.0, 4.0)
        }
        
        # Apply custom thresholds if provided
        if custom_thresholds:
            for key, value in custom_thresholds.items():
                if key in default_thresholds:
                    default_thresholds[key] = value
        
        # Initialize default rules
        self._initialize_default_rules(default_thresholds)
    
    def _initialize_default_rules(self, thresholds: Dict[str, tuple[float, float]]) -> None:
        """Initialize default alert rules."""
        self.add_rule(CPUUsageAlert("CPU Usage", AlertThreshold(
            "cpu_usage", thresholds['cpu_usage'][0], thresholds['cpu_usage'][1]
        )))
        
        self.add_rule(CPUTemperatureAlert("CPU Temperature", AlertThreshold(
            "cpu_temperature", thresholds['cpu_temperature'][0], thresholds['cpu_temperature'][1]
        )))
        
        self.add_rule(MemoryUsageAlert("Memory Usage", AlertThreshold(
            "memory_usage", thresholds['memory_usage'][0], thresholds['memory_usage'][1]
        )))
        
        self.add_rule(MemoryPressureAlert("Memory Pressure", AlertThreshold(
            "memory_pressure", thresholds['memory_pressure'][0], thresholds['memory_pressure'][1]
        )))
        
        self.add_rule(SystemLoadAlert("System Load", AlertThreshold(
            "system_load", thresholds['system_load'][0], thresholds['system_load'][1]
        )))
        
        # Add disk usage alerts for common mount points
        common_mounts = ["/", "C:", "D:"]
        for mount in common_mounts:
            self.add_rule(DiskUsageAlert(f"Disk Usage {mount}", AlertThreshold(
                "disk_usage", thresholds['disk_usage'][0], thresholds['disk_usage'][1]
            ), mount))
        
        # Battery alert (only if battery is present)
        self.add_rule(BatteryHealthAlert("Battery Health", AlertThreshold(
            "battery_health", thresholds['battery_health'][0], thresholds['battery_health'][1]
        )))
        
        # GPU alerts (will be checked if GPU is present)
        self.add_rule(GPUTemperatureAlert("GPU 0 Temperature", AlertThreshold(
            "gpu_temperature", thresholds['gpu_temperature'][0], thresholds['gpu_temperature'][1]
        )))
        
        self.add_rule(GPUUsageAlert("GPU 0 Usage", AlertThreshold(
            "gpu_usage", thresholds['gpu_usage'][0], thresholds['gpu_usage'][1]
        )))
    
    def add_rule(self, rule: AlertRule) -> None:
        """Add an alert rule."""
        with self._lock:
            self.rules.append(rule)
    
    def remove_rule(self, rule_name: str) -> None:
        """Remove an alert rule by name."""
        with self._lock:
            self.rules = [rule for rule in self.rules if rule.name != rule_name]
    
    def add_alert_handler(self, handler: Callable[[Alert], None]) -> None:
        """Add an alert handler callback."""
        with self._lock:
            self.alert_handlers.append(handler)
    
    def check_alerts(self, snapshot: SystemSnapshot) -> List[Alert]:
        """Check all rules and return triggered alerts."""
        alerts = []
        
        with self._lock:
            for rule in self.rules:
                if rule.threshold.enabled:
                    alert = rule.check(snapshot)
                    if alert:
                        alerts.append(alert)
                        # Notify handlers
                        for handler in self.alert_handlers:
                            try:
                                handler(alert)
                            except Exception as e:
                                print(f"Alert handler error: {e}")
        
        return alerts
    
    def get_rule_status(self) -> Dict[str, Dict[str, Any]]:
        """Get status of all alert rules."""
        with self._lock:
            status = {}
            for rule in self.rules:
                status[rule.name] = {
                    'enabled': rule.threshold.enabled,
                    'warning_threshold': rule.threshold.warning_threshold,
                    'critical_threshold': rule.threshold.critical_threshold,
                    'violation_count': rule.violation_count,
                    'last_alert_time': rule.last_alert_time.isoformat() if rule.last_alert_time else None
                }
            return status
    
    def update_threshold(self, rule_name: str, warning_threshold: float, critical_threshold: float) -> bool:
        """Update thresholds for a specific rule."""
        with self._lock:
            for rule in self.rules:
                if rule.name == rule_name:
                    rule.threshold.warning_threshold = warning_threshold
                    rule.threshold.critical_threshold = critical_threshold
                    rule.violation_count = 0  # Reset violation count
                    return True
            return False
    
    def enable_rule(self, rule_name: str) -> bool:
        """Enable an alert rule."""
        with self._lock:
            for rule in self.rules:
                if rule.name == rule_name:
                    rule.threshold.enabled = True
                    return True
            return False
    
    def disable_rule(self, rule_name: str) -> bool:
        """Disable an alert rule."""
        with self._lock:
            for rule in self.rules:
                if rule.name == rule_name:
                    rule.threshold.enabled = False
                    return True
            return False
    
    def reset_rule(self, rule_name: str) -> bool:
        """Reset violation count and last alert time for a rule."""
        with self._lock:
            for rule in self.rules:
                if rule.name == rule_name:
                    rule.violation_count = 0
                    rule.last_alert_time = None
                    return True
            return False


class AlertAggregator:
    """Aggregates and analyzes alerts over time."""
    
    def __init__(self):
        self.alert_history: List[Alert] = []
        self._lock = threading.RLock()
    
    def add_alert(self, alert: Alert) -> None:
        """Add an alert to the history."""
        with self._lock:
            self.alert_history.append(alert)
    
    def get_alert_summary(self, hours: int = 24) -> Dict[str, Any]:
        """Get alert summary for the specified time period."""
        with self._lock:
            cutoff_time = datetime.now() - timedelta(hours=hours)
            recent_alerts = [alert for alert in self.alert_history if alert.timestamp >= cutoff_time]
            
            if not recent_alerts:
                return {
                    'total_alerts': 0,
                    'warning_alerts': 0,
                    'critical_alerts': 0,
                    'components': {},
                    'most_alerted_component': None,
                    'alert_rate_per_hour': 0
                }
            
            # Count by severity
            warning_count = sum(1 for alert in recent_alerts if alert.severity == "WARNING")
            critical_count = sum(1 for alert in recent_alerts if alert.severity == "CRITICAL")
            
            # Count by component
            component_counts = {}
            for alert in recent_alerts:
                component_counts[alert.component] = component_counts.get(alert.component, 0) + 1
            
            # Find most alerted component
            most_alerted_component = max(component_counts, key=component_counts.get) if component_counts else None
            
            # Calculate alert rate
            alert_rate = len(recent_alerts) / hours
            
            return {
                'total_alerts': len(recent_alerts),
                'warning_alerts': warning_count,
                'critical_alerts': critical_count,
                'components': component_counts,
                'most_alerted_component': most_alerted_component,
                'alert_rate_per_hour': alert_rate
            }
    
    def get_trending_alerts(self, hours: int = 6) -> List[str]:
        """Get trending alert patterns."""
        with self._lock:
            cutoff_time = datetime.now() - timedelta(hours=hours)
            recent_alerts = [alert for alert in self.alert_history if alert.timestamp >= cutoff_time]
            
            # Simple trend analysis: find components with increasing alert frequency
            component_alerts = {}
            for alert in recent_alerts:
                if alert.component not in component_alerts:
                    component_alerts[alert.component] = []
                component_alerts[alert.component].append(alert.timestamp)
            
            trending = []
            for component, timestamps in component_alerts.items():
                if len(timestamps) >= 3:  # At least 3 alerts to consider trending
                    # Check if alerts are becoming more frequent
                    time_diffs = []
                    for i in range(1, len(timestamps)):
                        diff = (timestamps[i] - timestamps[i-1]).total_seconds()
                        time_diffs.append(diff)
                    
                    if time_diffs and sum(time_diffs[-2:]) < sum(time_diffs[:2]):
                        trending.append(f"{component} alerts are increasing in frequency")
            
            return trending
    
    def cleanup_old_alerts(self, days: int = 7) -> None:
        """Clean up old alerts to save memory."""
        with self._lock:
            cutoff_time = datetime.now() - timedelta(days=days)
            self.alert_history = [alert for alert in self.alert_history if alert.timestamp >= cutoff_time]

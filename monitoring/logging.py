"""
Logging system for system monitoring data and events.
"""
import json
import sqlite3
import csv
import os
import threading
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from pathlib import Path

from core.models import SystemSnapshot, Alert


class SystemLogger:
    """Comprehensive logging system for system monitoring data."""
    
    def __init__(self, log_file: Optional[str] = None, log_format: str = "sqlite"):
        self.log_file = log_file or "usid_logs.db"
        self.log_format = log_format.lower()
        self._lock = threading.RLock()
        
        # Initialize logging backend
        if self.log_format == "sqlite":
            self._init_sqlite()
        elif self.log_format == "csv":
            self._init_csv()
        elif self.log_format == "json":
            self._init_json()
        
        self._buffer: List[Dict] = []
        self._buffer_size = 100
        self._auto_flush_interval = 60  # seconds
        self._last_flush = datetime.now()
    
    def _init_sqlite(self) -> None:
        """Initialize SQLite database for logging."""
        try:
            self.conn = sqlite3.connect(self.log_file, check_same_thread=False)
            self.cursor = self.conn.cursor()
            
            # Create tables
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS system_snapshots (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    hostname TEXT,
                    cpu_utilization REAL,
                    cpu_temperature REAL,
                    memory_usage REAL,
                    memory_pressure REAL,
                    disk_io_read REAL,
                    disk_io_write REAL,
                    network_io_sent REAL,
                    network_io_recv REAL,
                    battery_percentage REAL,
                    battery_health REAL,
                    overall_health_score REAL,
                    data_json TEXT
                )
            ''')
            
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS alerts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    severity TEXT,
                    component TEXT,
                    message TEXT,
                    value REAL,
                    threshold REAL,
                    resolved BOOLEAN DEFAULT FALSE
                )
            ''')
            
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS performance_metrics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    metric_name TEXT,
                    metric_value REAL,
                    metadata TEXT
                )
            ''')
            
            # Create indexes for better performance
            self.cursor.execute('CREATE INDEX IF NOT EXISTS idx_snapshots_timestamp ON system_snapshots(timestamp)')
            self.cursor.execute('CREATE INDEX IF NOT EXISTS idx_alerts_timestamp ON alerts(timestamp)')
            self.cursor.execute('CREATE INDEX IF NOT EXISTS idx_metrics_timestamp ON performance_metrics(timestamp)')
            
            self.conn.commit()
            
        except Exception as e:
            print(f"Failed to initialize SQLite logging: {e}")
            raise
    
    def _init_csv(self) -> None:
        """Initialize CSV files for logging."""
        self.csv_file = self.log_file.replace('.db', '.csv')
        self.alerts_csv = self.log_file.replace('.db', '_alerts.csv')
        
        # Initialize CSV files with headers
        if not os.path.exists(self.csv_file):
            with open(self.csv_file, 'w', newline='') as f:
                writer = csv.writer(f)
                writer.writerow([
                    'timestamp', 'hostname', 'cpu_utilization', 'cpu_temperature',
                    'memory_usage', 'memory_pressure', 'disk_io_read', 'disk_io_write',
                    'network_io_sent', 'network_io_recv', 'battery_percentage',
                    'battery_health', 'overall_health_score'
                ])
        
        if not os.path.exists(self.alerts_csv):
            with open(self.alerts_csv, 'w', newline='') as f:
                writer = csv.writer(f)
                writer.writerow(['timestamp', 'severity', 'component', 'message', 'value', 'threshold'])
    
    def _init_json(self) -> None:
        """Initialize JSON file for logging."""
        self.json_file = self.log_file.replace('.db', '.json')
        
        # Initialize JSON file if it doesn't exist
        if not os.path.exists(self.json_file):
            with open(self.json_file, 'w') as f:
                json.dump({"snapshots": [], "alerts": []}, f, indent=2)
    
    def log_snapshot(self, snapshot: SystemSnapshot) -> None:
        """Log a system snapshot."""
        with self._lock:
            log_entry = {
                'timestamp': snapshot.timestamp.isoformat(),
                'hostname': snapshot.hostname,
                'cpu_utilization': snapshot.cpu.utilization,
                'cpu_temperature': snapshot.cpu.temperature,
                'memory_usage': snapshot.memory.usage_percentage,
                'memory_pressure': snapshot.memory_pressure,
                'disk_io_read': getattr(snapshot, 'disk_io_read', 0),
                'disk_io_write': getattr(snapshot, 'disk_io_write', 0),
                'network_io_sent': getattr(snapshot, 'network_io_sent', 0),
                'network_io_recv': getattr(snapshot, 'network_io_recv', 0),
                'battery_percentage': snapshot.battery.percentage if snapshot.battery else None,
                'battery_health': snapshot.battery.estimated_health if snapshot.battery else None,
                'overall_health_score': getattr(snapshot, 'overall_health_score', 0),
                'data_json': snapshot.json()
            }
            
            if self.log_format == "sqlite":
                self._log_snapshot_sqlite(log_entry)
            elif self.log_format == "csv":
                self._log_snapshot_csv(log_entry)
            elif self.log_format == "json":
                self._log_snapshot_json(log_entry)
            
            # Add to buffer for batch operations
            self._buffer.append(log_entry)
            if len(self._buffer) >= self._buffer_size:
                self._flush_buffer()
    
    def _log_snapshot_sqlite(self, entry: Dict) -> None:
        """Log snapshot to SQLite database."""
        try:
            self.cursor.execute('''
                INSERT INTO system_snapshots 
                (timestamp, hostname, cpu_utilization, cpu_temperature, memory_usage, 
                 memory_pressure, disk_io_read, disk_io_write, network_io_sent, network_io_recv,
                 battery_percentage, battery_health, overall_health_score, data_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                entry['timestamp'], entry['hostname'], entry['cpu_utilization'],
                entry['cpu_temperature'], entry['memory_usage'], entry['memory_pressure'],
                entry['disk_io_read'], entry['disk_io_write'], entry['network_io_sent'],
                entry['network_io_recv'], entry['battery_percentage'], entry['battery_health'],
                entry['overall_health_score'], entry['data_json']
            ))
            self.conn.commit()
        except Exception as e:
            print(f"Failed to log snapshot to SQLite: {e}")
    
    def _log_snapshot_csv(self, entry: Dict) -> None:
        """Log snapshot to CSV file."""
        try:
            with open(self.csv_file, 'a', newline='') as f:
                writer = csv.writer(f)
                writer.writerow([
                    entry['timestamp'], entry['hostname'], entry['cpu_utilization'],
                    entry['cpu_temperature'], entry['memory_usage'], entry['memory_pressure'],
                    entry['disk_io_read'], entry['disk_io_write'], entry['network_io_sent'],
                    entry['network_io_recv'], entry['battery_percentage'], entry['battery_health'],
                    entry['overall_health_score']
                ])
        except Exception as e:
            print(f"Failed to log snapshot to CSV: {e}")
    
    def _log_snapshot_json(self, entry: Dict) -> None:
        """Log snapshot to JSON file."""
        try:
            # Read existing data
            with open(self.json_file, 'r') as f:
                data = json.load(f)
            
            # Add new snapshot
            data['snapshots'].append(entry)
            
            # Keep only last 1000 snapshots to prevent file from growing too large
            if len(data['snapshots']) > 1000:
                data['snapshots'] = data['snapshots'][-1000:]
            
            # Write back
            with open(self.json_file, 'w') as f:
                json.dump(data, f, indent=2)
                
        except Exception as e:
            print(f"Failed to log snapshot to JSON: {e}")
    
    def log_alert(self, alert: Alert) -> None:
        """Log an alert."""
        with self._lock:
            alert_entry = {
                'timestamp': alert.timestamp.isoformat(),
                'severity': alert.severity,
                'component': alert.component,
                'message': alert.message,
                'value': alert.value,
                'threshold': alert.threshold,
                'resolved': alert.resolved
            }
            
            if self.log_format == "sqlite":
                self._log_alert_sqlite(alert_entry)
            elif self.log_format == "csv":
                self._log_alert_csv(alert_entry)
            elif self.log_format == "json":
                self._log_alert_json(alert_entry)
    
    def _log_alert_sqlite(self, entry: Dict) -> None:
        """Log alert to SQLite database."""
        try:
            self.cursor.execute('''
                INSERT INTO alerts 
                (timestamp, severity, component, message, value, threshold, resolved)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                entry['timestamp'], entry['severity'], entry['component'],
                entry['message'], entry['value'], entry['threshold'], entry['resolved']
            ))
            self.conn.commit()
        except Exception as e:
            print(f"Failed to log alert to SQLite: {e}")
    
    def _log_alert_csv(self, entry: Dict) -> None:
        """Log alert to CSV file."""
        try:
            with open(self.alerts_csv, 'a', newline='') as f:
                writer = csv.writer(f)
                writer.writerow([
                    entry['timestamp'], entry['severity'], entry['component'],
                    entry['message'], entry['value'], entry['threshold']
                ])
        except Exception as e:
            print(f"Failed to log alert to CSV: {e}")
    
    def _log_alert_json(self, entry: Dict) -> None:
        """Log alert to JSON file."""
        try:
            with open(self.json_file, 'r') as f:
                data = json.load(f)
            
            data['alerts'].append(entry)
            
            # Keep only last 500 alerts
            if len(data['alerts']) > 500:
                data['alerts'] = data['alerts'][-500:]
            
            with open(self.json_file, 'w') as f:
                json.dump(data, f, indent=2)
                
        except Exception as e:
            print(f"Failed to log alert to JSON: {e}")
    
    def log_metric(self, metric_name: str, value: float, metadata: Optional[Dict] = None) -> None:
        """Log a performance metric."""
        if self.log_format == "sqlite":
            try:
                self.cursor.execute('''
                    INSERT INTO performance_metrics 
                    (timestamp, metric_name, metric_value, metadata)
                    VALUES (?, ?, ?, ?)
                ''', (
                    datetime.now().isoformat(), metric_name, value,
                    json.dumps(metadata) if metadata else None
                ))
                self.conn.commit()
            except Exception as e:
                print(f"Failed to log metric to SQLite: {e}")
    
    def get_history(self, hours: int = 24) -> List[Dict]:
        """Get historical data for the specified time period."""
        if self.log_format == "sqlite":
            return self._get_history_sqlite(hours)
        elif self.log_format == "json":
            return self._get_history_json(hours)
        else:
            return []
    
    def _get_history_sqlite(self, hours: int) -> List[Dict]:
        """Get history from SQLite database."""
        try:
            cutoff_time = (datetime.now() - timedelta(hours=hours)).isoformat()
            
            self.cursor.execute('''
                SELECT * FROM system_snapshots 
                WHERE timestamp >= ? 
                ORDER BY timestamp ASC
            ''', (cutoff_time,))
            
            columns = [description[0] for description in self.cursor.description]
            rows = self.cursor.fetchall()
            
            return [dict(zip(columns, row)) for row in rows]
            
        except Exception as e:
            print(f"Failed to get history from SQLite: {e}")
            return []
    
    def _get_history_json(self, hours: int) -> List[Dict]:
        """Get history from JSON file."""
        try:
            cutoff_time = datetime.now() - timedelta(hours=hours)
            
            with open(self.json_file, 'r') as f:
                data = json.load(f)
            
            filtered_snapshots = []
            for snapshot in data['snapshots']:
                snapshot_time = datetime.fromisoformat(snapshot['timestamp'])
                if snapshot_time >= cutoff_time:
                    filtered_snapshots.append(snapshot)
            
            return filtered_snapshots
            
        except Exception as e:
            print(f"Failed to get history from JSON: {e}")
            return []
    
    def get_alerts(self, hours: int = 24) -> List[Dict]:
        """Get alerts for the specified time period."""
        if self.log_format == "sqlite":
            return self._get_alerts_sqlite(hours)
        elif self.log_format == "json":
            return self._get_alerts_json(hours)
        else:
            return []
    
    def _get_alerts_sqlite(self, hours: int) -> List[Dict]:
        """Get alerts from SQLite database."""
        try:
            cutoff_time = (datetime.now() - timedelta(hours=hours)).isoformat()
            
            self.cursor.execute('''
                SELECT * FROM alerts 
                WHERE timestamp >= ? 
                ORDER BY timestamp DESC
            ''', (cutoff_time,))
            
            columns = [description[0] for description in self.cursor.description]
            rows = self.cursor.fetchall()
            
            return [dict(zip(columns, row)) for row in rows]
            
        except Exception as e:
            print(f"Failed to get alerts from SQLite: {e}")
            return []
    
    def _get_alerts_json(self, hours: int) -> List[Dict]:
        """Get alerts from JSON file."""
        try:
            cutoff_time = datetime.now() - timedelta(hours=hours)
            
            with open(self.json_file, 'r') as f:
                data = json.load(f)
            
            filtered_alerts = []
            for alert in data['alerts']:
                alert_time = datetime.fromisoformat(alert['timestamp'])
                if alert_time >= cutoff_time:
                    filtered_alerts.append(alert)
            
            return filtered_alerts
            
        except Exception as e:
            print(f"Failed to get alerts from JSON: {e}")
            return []
    
    def _flush_buffer(self) -> None:
        """Flush the internal buffer."""
        if self._buffer:
            self._buffer.clear()
            self._last_flush = datetime.now()
    
    def info(self, message: str) -> None:
        """Log an info message."""
        self._log_message("INFO", message)
    
    def warning(self, message: str) -> None:
        """Log a warning message."""
        self._log_message("WARNING", message)
    
    def error(self, message: str) -> None:
        """Log an error message."""
        self._log_message("ERROR", message)
    
    def _log_message(self, level: str, message: str) -> None:
        """Log a general message."""
        if self.log_format == "sqlite":
            try:
                self.cursor.execute('''
                    INSERT INTO performance_metrics 
                    (timestamp, metric_name, metric_value, metadata)
                    VALUES (?, ?, ?, ?)
                ''', (
                    datetime.now().isoformat(), f"log_{level.lower()}", 0, message
                ))
                self.conn.commit()
            except Exception as e:
                print(f"Failed to log message: {e}")
        else:
            # For CSV and JSON, just print to console
            print(f"[{level}] {message}")
    
    def export_data(self, export_path: str, format: str = "csv", hours: int = 24) -> bool:
        """Export historical data to file."""
        try:
            history = self.get_history(hours)
            
            if format.lower() == "csv":
                with open(export_path, 'w', newline='') as f:
                    if history:
                        writer = csv.DictWriter(f, fieldnames=history[0].keys())
                        writer.writeheader()
                        writer.writerows(history)
            
            elif format.lower() == "json":
                with open(export_path, 'w') as f:
                    json.dump(history, f, indent=2)
            
            return True
            
        except Exception as e:
            print(f"Failed to export data: {e}")
            return False
    
    def cleanup_old_data(self, days: int = 30) -> None:
        """Clean up old data to save space."""
        if self.log_format == "sqlite":
            try:
                cutoff_time = (datetime.now() - timedelta(days=days)).isoformat()
                
                self.cursor.execute('DELETE FROM system_snapshots WHERE timestamp < ?', (cutoff_time,))
                self.cursor.execute('DELETE FROM alerts WHERE timestamp < ?', (cutoff_time,))
                self.cursor.execute('DELETE FROM performance_metrics WHERE timestamp < ?', (cutoff_time,))
                
                self.conn.commit()
                
            except Exception as e:
                print(f"Failed to cleanup old data: {e}")
    
    def close(self) -> None:
        """Close the logging system."""
        with self._lock:
            self._flush_buffer()
            
            if self.log_format == "sqlite" and hasattr(self, 'conn'):
                self.conn.close()

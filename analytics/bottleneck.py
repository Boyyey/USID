"""
Bottleneck detection and analysis engine.
"""
import statistics
from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta
from dataclasses import dataclass

from core.models import SystemSnapshot, BottleneckAnalysis, BottleneckType


@dataclass
class PerformanceMetric:
    """Represents a performance metric with threshold and weight."""
    name: str
    value: float
    threshold: float
    weight: float
    component: str
    description: str


class BottleneckDetector:
    """Detects and analyzes system bottlenecks."""
    
    def __init__(self):
        # Bottleneck detection thresholds
        self.thresholds = {
            'cpu_utilization': 85.0,
            'cpu_load_per_core': 2.0,
            'memory_usage': 85.0,
            'memory_pressure': 70.0,
            'disk_usage': 90.0,
            'disk_io_wait': 20.0,
            'gpu_utilization': 90.0,
            'gpu_memory_usage': 85.0,
            'network_utilization': 80.0,
            'swap_usage': 50.0
        }
        
        # Component weights for bottleneck scoring
        self.weights = {
            'cpu': 0.3,
            'memory': 0.25,
            'storage': 0.2,
            'gpu': 0.15,
            'network': 0.1
        }
    
    def detect_bottleneck(self, snapshot: SystemSnapshot, 
                         history: Optional[List[SystemSnapshot]] = None) -> BottleneckAnalysis:
        """Detect primary system bottleneck."""
        metrics = self._collect_performance_metrics(snapshot)
        bottleneck_scores = self._calculate_bottleneck_scores(metrics)
        
        primary_bottleneck = self._identify_primary_bottleneck(bottleneck_scores)
        severity = self._calculate_bottleneck_severity(bottleneck_scores, primary_bottleneck)
        
        description = self._generate_bottleneck_description(primary_bottleneck, metrics, severity)
        recommendations = self._generate_recommendations(primary_bottleneck, metrics, snapshot)
        affected_components = self._identify_affected_components(metrics, primary_bottleneck)
        
        # Add historical analysis if available
        if history and len(history) > 10:
            recommendations.extend(self._analyze_historical_patterns(history, primary_bottleneck))
        
        return BottleneckAnalysis(
            primary_bottleneck=primary_bottleneck,
            severity=severity,
            description=description,
            recommendations=recommendations,
            affected_components=affected_components
        )
    
    def _collect_performance_metrics(self, snapshot: SystemSnapshot) -> List[PerformanceMetric]:
        """Collect all relevant performance metrics."""
        metrics = []
        
        # CPU metrics
        metrics.append(PerformanceMetric(
            name="cpu_utilization",
            value=snapshot.cpu.utilization,
            threshold=self.thresholds['cpu_utilization'],
            weight=self.weights['cpu'],
            component="CPU",
            description="CPU utilization percentage"
        ))
        
        # CPU load per core
        load_1min = getattr(snapshot, 'cpu_load_1min', 0)
        if load_1min > 0:
            load_per_core = load_1min / snapshot.cpu.cores
            metrics.append(PerformanceMetric(
                name="cpu_load_per_core",
                value=load_per_core,
                threshold=self.thresholds['cpu_load_per_core'],
                weight=self.weights['cpu'] * 0.5,
                component="CPU",
                description="System load per CPU core"
            ))
        
        # CPU temperature
        if snapshot.cpu.temperature:
            metrics.append(PerformanceMetric(
                name="cpu_temperature",
                value=snapshot.cpu.temperature,
                threshold=80.0,  # Temperature threshold
                weight=self.weights['cpu'] * 0.3,
                component="CPU",
                description="CPU temperature in Celsius"
            ))
        
        # Memory metrics
        metrics.append(PerformanceMetric(
            name="memory_usage",
            value=snapshot.memory.usage_percentage,
            threshold=self.thresholds['memory_usage'],
            weight=self.weights['memory'],
            component="Memory",
            description="Memory usage percentage"
        ))
        
        metrics.append(PerformanceMetric(
            name="memory_pressure",
            value=snapshot.memory_pressure,
            threshold=self.thresholds['memory_pressure'],
            weight=self.weights['memory'] * 0.7,
            component="Memory",
            description="Memory pressure score"
        ))
        
        # Swap usage
        if snapshot.memory.swap_percentage > 0:
            metrics.append(PerformanceMetric(
                name="swap_usage",
                value=snapshot.memory.swap_percentage,
                threshold=self.thresholds['swap_usage'],
                weight=self.weights['memory'] * 0.8,
                component="Memory",
                description="Swap memory usage percentage"
            ))
        
        # Storage metrics
        for storage in snapshot.storage:
            if storage.usage_percentage > 0:
                metrics.append(PerformanceMetric(
                    name=f"disk_usage_{storage.device}",
                    value=storage.usage_percentage,
                    threshold=self.thresholds['disk_usage'],
                    weight=self.weights['storage'] / len(snapshot.storage),
                    component="Storage",
                    description=f"Disk usage for {storage.device}"
                ))
        
        # GPU metrics
        for i, gpu in enumerate(snapshot.gpu):
            metrics.append(PerformanceMetric(
                name=f"gpu_utilization_{i}",
                value=gpu.utilization,
                threshold=self.thresholds['gpu_utilization'],
                weight=self.weights['gpu'] / len(snapshot.gpu),
                component="GPU",
                description=f"GPU {i} utilization percentage"
            ))
            
            if gpu.memory_usage and gpu.vram_size:
                gpu_memory_percent = (gpu.memory_usage / gpu.vram_size) * 100
                metrics.append(PerformanceMetric(
                    name=f"gpu_memory_usage_{i}",
                    value=gpu_memory_percent,
                    threshold=self.thresholds['gpu_memory_usage'],
                    weight=self.weights['gpu'] * 0.7 / len(snapshot.gpu),
                    component="GPU",
                    description=f"GPU {i} memory usage percentage"
                ))
            
            if gpu.temperature:
                metrics.append(PerformanceMetric(
                    name=f"gpu_temperature_{i}",
                    value=gpu.temperature,
                    threshold=85.0,
                    weight=self.weights['gpu'] * 0.3 / len(snapshot.gpu),
                    component="GPU",
                    description=f"GPU {i} temperature in Celsius"
                ))
        
        # Network metrics
        for interface in snapshot.network:
            if interface.throughput_up > 0 or interface.throughput_down > 0:
                # Calculate network utilization (simplified)
                max_throughput = interface.link_speed if interface.link_speed else 1000  # Mbps
                if max_throughput > 0:
                    utilization = max(interface.throughput_up, interface.throughput_down) / max_throughput * 100
                    metrics.append(PerformanceMetric(
                        name=f"network_utilization_{interface.name}",
                        value=utilization,
                        threshold=self.thresholds['network_utilization'],
                        weight=self.weights['network'] / len(snapshot.network),
                        component="Network",
                        description=f"Network utilization for {interface.name}"
                    ))
        
        return metrics
    
    def _calculate_bottleneck_scores(self, metrics: List[PerformanceMetric]) -> Dict[str, float]:
        """Calculate bottleneck scores for each component."""
        component_scores = {}
        
        for metric in metrics:
            if metric.component not in component_scores:
                component_scores[metric.component] = 0.0
            
            # Calculate how much the metric exceeds its threshold
            if metric.value > metric.threshold:
                excess_ratio = (metric.value - metric.threshold) / metric.threshold
                score = excess_ratio * metric.weight * 100
                component_scores[metric.component] += score
        
        return component_scores
    
    def _identify_primary_bottleneck(self, bottleneck_scores: Dict[str, float]) -> BottleneckType:
        """Identify the primary bottleneck component."""
        if not bottleneck_scores:
            return BottleneckType.CPU  # Default
        
        primary_component = max(bottleneck_scores, key=bottleneck_scores.get)
        
        # Map component names to BottleneckType enum
        component_mapping = {
            'CPU': BottleneckType.CPU,
            'Memory': BottleneckType.MEMORY,
            'Storage': BottleneckType.STORAGE,
            'GPU': BottleneckType.GPU,
            'Network': BottleneckType.NETWORK
        }
        
        return component_mapping.get(primary_component, BottleneckType.CPU)
    
    def _calculate_bottleneck_severity(self, bottleneck_scores: Dict[str, float], 
                                     primary_bottleneck: BottleneckType) -> float:
        """Calculate bottleneck severity score (0-100)."""
        if not bottleneck_scores:
            return 0.0
        
        # Get the score for the primary bottleneck
        primary_score = 0.0
        for component, score in bottleneck_scores.items():
            if component == primary_bottleneck.value:
                primary_score = score
                break
        
        # Normalize to 0-100 scale
        severity = min(100.0, primary_score)
        
        # Consider overall system stress
        total_stress = sum(bottleneck_scores.values())
        if total_stress > 150:  # Multiple components stressed
            severity = min(100.0, severity * 1.2)  # Increase severity
        
        return severity
    
    def _generate_bottleneck_description(self, primary_bottleneck: BottleneckType,
                                       metrics: List[PerformanceMetric],
                                       severity: float) -> str:
        """Generate human-readable bottleneck description."""
        # Find the most problematic metric for the primary bottleneck
        problematic_metrics = [m for m in metrics if m.component == primary_bottleneck.value and m.value > m.threshold]
        
        if not problematic_metrics:
            return f"Potential {primary_bottleneck.value} bottleneck detected"
        
        worst_metric = max(problematic_metrics, key=lambda m: (m.value / m.threshold))
        
        severity_level = "critical" if severity > 80 else "severe" if severity > 60 else "moderate" if severity > 40 else "mild"
        
        descriptions = {
            BottleneckType.CPU: f"CPU bottleneck detected ({severity_level}): {worst_metric.value:.1f}% utilization (threshold: {worst_metric.threshold:.1f}%)",
            BottleneckType.MEMORY: f"Memory bottleneck detected ({severity_level}): {worst_metric.value:.1f}% usage (threshold: {worst_metric.threshold:.1f}%)",
            BottleneckType.STORAGE: f"Storage bottleneck detected ({severity_level}): {worst_metric.value:.1f}% usage (threshold: {worst_metric.threshold:.1f}%)",
            BottleneckType.GPU: f"GPU bottleneck detected ({severity_level}): {worst_metric.value:.1f}% utilization (threshold: {worst_metric.threshold:.1f}%)",
            BottleneckType.NETWORK: f"Network bottleneck detected ({severity_level}): {worst_metric.value:.1f}% utilization (threshold: {worst_metric.threshold:.1f}%)",
            BottleneckType.THERMAL: f"Thermal bottleneck detected ({severity_level}): System overheating",
            BottleneckType.POWER: f"Power bottleneck detected ({severity_level}): Insufficient power supply"
        }
        
        return descriptions.get(primary_bottleneck, f"System bottleneck detected: {primary_bottleneck.value}")
    
    def _generate_recommendations(self, primary_bottleneck: BottleneckType,
                                metrics: List[PerformanceMetric],
                                snapshot: SystemSnapshot) -> List[str]:
        """Generate recommendations to address the bottleneck."""
        recommendations = []
        
        if primary_bottleneck == BottleneckType.CPU:
            recommendations.extend([
                "Close unnecessary applications and browser tabs",
                "Check for background processes consuming CPU",
                "Consider upgrading CPU if frequently bottlenecked",
                "Ensure proper cooling to prevent thermal throttling"
            ])
            
            if snapshot.cpu.temperature and snapshot.cpu.temperature > 80:
                recommendations.insert(0, "CPU temperature is high - improve cooling immediately")
        
        elif primary_bottleneck == BottleneckType.MEMORY:
            recommendations.extend([
                "Close unused applications to free memory",
                "Restart applications with memory leaks",
                "Consider adding more RAM if consistently high usage",
                "Check for memory-intensive background processes"
            ])
            
            if snapshot.memory.swap_percentage > 30:
                recommendations.insert(0, "High swap usage detected - adding RAM is recommended")
        
        elif primary_bottleneck == BottleneckType.STORAGE:
            recommendations.extend([
                "Free up disk space by removing unnecessary files",
                "Move large files to external storage",
                "Consider upgrading to faster storage (SSD)",
                "Run disk cleanup and defragmentation tools"
            ])
            
            # Check for specific storage issues
            for storage in snapshot.storage:
                if storage.smart_health == "FAIL":
                    recommendations.insert(0, f"CRITICAL: Storage {storage.device} is failing - backup and replace immediately")
                elif storage.smart_health == "WARNING":
                    recommendations.insert(0, f"WARNING: Storage {storage.device} health issues detected")
        
        elif primary_bottleneck == BottleneckType.GPU:
            recommendations.extend([
                "Reduce graphics settings in applications",
                "Close graphics-intensive applications",
                "Update GPU drivers",
                "Consider GPU upgrade if frequently bottlenecked"
            ])
            
            for gpu in snapshot.gpu:
                if gpu.temperature and gpu.temperature > 85:
                    recommendations.insert(0, f"GPU temperature is high - improve cooling")
        
        elif primary_bottleneck == BottleneckType.NETWORK:
            recommendations.extend([
                "Check network cable and connection quality",
                "Move closer to WiFi router or use wired connection",
                "Limit bandwidth-intensive applications",
                "Contact ISP if connection is consistently slow"
            ])
        
        elif primary_bottleneck == BottleneckType.THERMAL:
            recommendations.extend([
                "Improve system ventilation and airflow",
                "Clean dust from fans and heatsinks",
                "Check for failing cooling components",
                "Consider liquid cooling solutions"
            ])
        
        elif primary_bottleneck == BottleneckType.POWER:
            recommendations.extend([
                "Check power supply unit capacity",
                "Disconnect unnecessary peripherals",
                "Consider upgrading power supply",
                "Monitor for power delivery issues"
            ])
        
        return recommendations
    
    def _identify_affected_components(self, metrics: List[PerformanceMetric],
                                   primary_bottleneck: BottleneckType) -> List[str]:
        """Identify components affected by the bottleneck."""
        affected = [primary_bottleneck.value]
        
        # Add components with high utilization
        for metric in metrics:
            if metric.value > metric.threshold * 0.8 and metric.component not in affected:
                affected.append(metric.component)
        
        return affected
    
    def _analyze_historical_patterns(self, history: List[SystemSnapshot],
                                  primary_bottleneck: BottleneckType) -> List[str]:
        """Analyze historical patterns for additional insights."""
        recommendations = []
        
        if len(history) < 10:
            return recommendations
        
        # Check if bottleneck is persistent
        recent_snapshots = history[-10:]
        bottleneck_count = 0
        
        for snapshot in recent_snapshots:
            analysis = self.detect_bottleneck(snapshot)
            if analysis.primary_bottleneck == primary_bottleneck:
                bottleneck_count += 1
        
        if bottleneck_count >= 8:  # 80% of recent snapshots
            recommendations.append(f"{primary_bottleneck.value} bottleneck is persistent - consider hardware upgrade")
        
        # Check for time-based patterns
        timestamps = [s.timestamp for s in history]
        if len(timestamps) > 24:  # At least a day of data
            # Check if bottleneck occurs at specific times
            hourly_bottlenecks = {}
            for snapshot in history:
                hour = snapshot.timestamp.hour
                analysis = self.detect_bottleneck(snapshot)
                if analysis.primary_bottleneck == primary_bottleneck:
                    hourly_bottlenecks[hour] = hourly_bottlenecks.get(hour, 0) + 1
            
            if hourly_bottlenecks:
                peak_hour = max(hourly_bottlenecks, key=hourly_bottlenecks.get)
                if hourly_bottlenecks[peak_hour] >= 3:
                    recommendations.append(f"{primary_bottleneck.value} bottleneck frequently occurs around {peak_hour}:00 - schedule heavy tasks accordingly")
        
        return recommendations
    
    def get_bottleneck_trend(self, history: List[SystemSnapshot], 
                           window_minutes: int = 60) -> Dict[str, any]:
        """Analyze bottleneck trends over time."""
        if len(history) < 2:
            return {}
        
        # Analyze bottlenecks in the time window
        cutoff_time = datetime.now() - timedelta(minutes=window_minutes)
        recent_snapshots = [s for s in history if s.timestamp >= cutoff_time]
        
        if len(recent_snapshots) < 2:
            return {}
        
        # Count bottleneck types
        bottleneck_counts = {}
        bottleneck_severities = []
        
        for snapshot in recent_snapshots:
            analysis = self.detect_bottleneck(snapshot)
            bottleneck_type = analysis.primary_bottleneck.value
            bottleneck_counts[bottleneck_type] = bottleneck_counts.get(bottleneck_type, 0) + 1
            bottleneck_severities.append(analysis.severity)
        
        # Find most common bottleneck
        most_common = max(bottleneck_counts, key=bottleneck_counts.get) if bottleneck_counts else None
        
        # Calculate average severity
        avg_severity = statistics.mean(bottleneck_severities) if bottleneck_severities else 0
        
        # Determine trend
        if len(bottleneck_severities) >= 5:
            recent_avg = statistics.mean(bottleneck_severities[-5:])
            older_avg = statistics.mean(bottleneck_severities[:5])
            
            if recent_avg > older_avg + 10:
                trend = "worsening"
            elif recent_avg < older_avg - 10:
                trend = "improving"
            else:
                trend = "stable"
        else:
            trend = "insufficient_data"
        
        return {
            'most_common_bottleneck': most_common,
            'bottleneck_distribution': bottleneck_counts,
            'average_severity': avg_severity,
            'trend': trend,
            'total_incidents': len(recent_snapshots),
            'window_minutes': window_minutes
        }
    
    def get_performance_recommendations(self, snapshot: SystemSnapshot) -> List[str]:
        """Get general performance recommendations based on current state."""
        recommendations = []
        
        # CPU recommendations
        if snapshot.cpu.utilization > 70:
            recommendations.append("High CPU usage detected - optimize running processes")
        
        if snapshot.cpu.temperature and snapshot.cpu.temperature > 75:
            recommendations.append("CPU temperature elevated - check cooling system")
        
        # Memory recommendations
        if snapshot.memory.usage_percentage > 75:
            recommendations.append("Memory usage high - consider closing applications")
        
        if snapshot.memory_pressure > 60:
            recommendations.append("Memory pressure elevated - free up RAM")
        
        # Storage recommendations
        for storage in snapshot.storage:
            if storage.usage_percentage > 85:
                recommendations.append(f"Storage {storage.device} nearly full - clean up files")
        
        # GPU recommendations
        for gpu in snapshot.gpu:
            if gpu.utilization > 80:
                recommendations.append("High GPU usage - reduce graphics load")
            
            if gpu.temperature and gpu.temperature > 80:
                recommendations.append("GPU temperature high - improve cooling")
        
        # Battery recommendations
        if snapshot.battery and snapshot.battery.present:
            if snapshot.battery.estimated_health and snapshot.battery.estimated_health < 50:
                recommendations.append("Battery health declining - consider replacement")
        
        return recommendations

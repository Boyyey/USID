"""
System health scoring and analysis engine.
"""
import math
from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta

from core.models import SystemSnapshot, SystemHealth


class HealthScorer:
    """Calculates comprehensive system health scores."""
    
    def __init__(self):
        # Weight factors for different components
        self.weights = {
            'cpu': 0.25,
            'memory': 0.20,
            'storage': 0.15,
            'gpu': 0.15,
            'battery': 0.10,
            'thermal': 0.10,
            'performance': 0.05
        }
        
        # Health thresholds
        self.thresholds = {
            'excellent': 90.0,
            'good': 75.0,
            'fair': 60.0,
            'poor': 40.0
        }
    
    def calculate_health_score(self, snapshot: SystemSnapshot) -> SystemHealth:
        """Calculate comprehensive system health score."""
        component_scores = {}
        
        # CPU health
        component_scores['cpu'] = self._calculate_cpu_health(snapshot)
        
        # Memory health
        component_scores['memory'] = self._calculate_memory_health(snapshot)
        
        # Storage health
        component_scores['storage'] = self._calculate_storage_health(snapshot)
        
        # GPU health
        component_scores['gpu'] = self._calculate_gpu_health(snapshot)
        
        # Battery health
        component_scores['battery'] = self._calculate_battery_health(snapshot)
        
        # Thermal health
        component_scores['thermal'] = self._calculate_thermal_health(snapshot)
        
        # Performance health
        component_scores['performance'] = self._calculate_performance_health(snapshot)
        
        # Calculate weighted overall score
        overall_score = sum(
            component_scores[component] * self.weights[component]
            for component in self.weights
        )
        
        # Generate issues and recommendations
        issues, warnings, recommendations = self._generate_health_insights(
            component_scores, snapshot
        )
        
        return SystemHealth(
            overall_score=min(100.0, max(0.0, overall_score)),
            thermal_health=component_scores.get('thermal', 0.0),
            battery_health=component_scores.get('battery', 100.0),
            storage_health=component_scores.get('storage', 0.0),
            performance_headroom=component_scores.get('performance', 0.0),
            issues=issues,
            warnings=warnings,
            recommendations=recommendations
        )
    
    def _calculate_cpu_health(self, snapshot: SystemSnapshot) -> float:
        """Calculate CPU health score."""
        score = 100.0
        
        # Factor in CPU utilization (lower is better for health)
        utilization = snapshot.cpu.utilization
        if utilization > 80:
            score -= (utilization - 80) * 2  # Deduct points for high usage
        elif utilization > 60:
            score -= (utilization - 60) * 0.5
        
        # Factor in CPU temperature
        if snapshot.cpu.temperature:
            temp = snapshot.cpu.temperature
            if temp > 85:
                score -= (temp - 85) * 3  # Heavy penalty for high temps
            elif temp > 75:
                score -= (temp - 75) * 1.5
            elif temp > 65:
                score -= (temp - 65) * 0.5
        
        # Factor in system load
        load_1min = getattr(snapshot, 'cpu_load_1min', 0)
        if load_1min > 4.0:
            score -= (load_1min - 4.0) * 10
        elif load_1min > 2.0:
            score -= (load_1min - 2.0) * 5
        
        return min(100.0, max(0.0, score))
    
    def _calculate_memory_health(self, snapshot: SystemSnapshot) -> float:
        """Calculate memory health score."""
        score = 100.0
        
        # Memory usage
        usage = snapshot.memory.usage_percentage
        if usage > 90:
            score -= (usage - 90) * 3
        elif usage > 80:
            score -= (usage - 80) * 2
        elif usage > 70:
            score -= (usage - 70) * 1
        
        # Memory pressure
        pressure = snapshot.memory_pressure
        if pressure > 80:
            score -= (pressure - 80) * 2
        elif pressure > 60:
            score -= (pressure - 60) * 1
        
        # Swap usage
        if snapshot.memory.swap_percentage > 50:
            score -= snapshot.memory.swap_percentage * 0.5
        
        return min(100.0, max(0.0, score))
    
    def _calculate_storage_health(self, snapshot: SystemSnapshot) -> float:
        """Calculate storage health score."""
        if not snapshot.storage:
            return 100.0
        
        total_score = 0.0
        count = 0
        
        for storage in snapshot.storage:
            score = 100.0
            
            # Disk usage
            usage = storage.usage_percentage
            if usage > 95:
                score -= (usage - 95) * 4
            elif usage > 85:
                score -= (usage - 85) * 2
            elif usage > 75:
                score -= (usage - 75) * 1
            
            # SMART health
            if storage.smart_health:
                if storage.smart_health == "FAIL":
                    score -= 50
                elif storage.smart_health == "WARNING":
                    score -= 25
            
            # Wear level (for SSDs)
            if storage.wear_level and storage.wear_level > 80:
                score -= (storage.wear_level - 80) * 2
            
            # Bad sectors
            if storage.bad_sectors and storage.bad_sectors > 0:
                score -= min(20, storage.bad_sectors)
            
            # Temperature
            if storage.temperature and storage.temperature > 60:
                score -= (storage.temperature - 60) * 2
            
            total_score += max(0.0, score)
            count += 1
        
        return total_score / count if count > 0 else 100.0
    
    def _calculate_gpu_health(self, snapshot: SystemSnapshot) -> float:
        """Calculate GPU health score."""
        if not snapshot.gpu:
            return 100.0
        
        total_score = 0.0
        count = 0
        
        for gpu in snapshot.gpu:
            score = 100.0
            
            # GPU utilization
            utilization = gpu.utilization
            if utilization > 95:
                score -= (utilization - 95) * 2
            elif utilization > 85:
                score -= (utilization - 85) * 1
            
            # GPU temperature
            if gpu.temperature:
                temp = gpu.temperature
                if temp > 90:
                    score -= (temp - 90) * 3
                elif temp > 80:
                    score -= (temp - 80) * 1.5
                elif temp > 70:
                    score -= (temp - 70) * 0.5
            
            # Memory usage
            if gpu.memory_usage and gpu.vram_size:
                memory_usage_percent = (gpu.memory_usage / gpu.vram_size) * 100
                if memory_usage_percent > 90:
                    score -= (memory_usage_percent - 90) * 1.5
            
            total_score += max(0.0, score)
            count += 1
        
        return total_score / count if count > 0 else 100.0
    
    def _calculate_battery_health(self, snapshot: SystemSnapshot) -> float:
        """Calculate battery health score."""
        if not snapshot.battery or not snapshot.battery.present:
            return 100.0  # No battery = perfect score for desktop systems
        
        battery = snapshot.battery
        score = 100.0
        
        # Estimated health
        if battery.estimated_health:
            health = battery.estimated_health
            score = health  # Direct mapping
        
        # Wear percentage
        if battery.wear_percentage:
            score -= battery.wear_percentage * 0.5
        
        # Charge cycles
        if battery.charge_cycles:
            if battery.charge_cycles > 1000:
                score -= (battery.charge_cycles - 1000) * 0.05
            elif battery.charge_cycles > 500:
                score -= (battery.charge_cycles - 500) * 0.02
        
        # Current capacity vs design capacity
        if battery.design_capacity and battery.current_capacity:
            capacity_ratio = battery.current_capacity / battery.design_capacity
            score = capacity_ratio * 100
        
        return min(100.0, max(0.0, score))
    
    def _calculate_thermal_health(self, snapshot: SystemSnapshot) -> float:
        """Calculate thermal health score."""
        score = 100.0
        temp_count = 0
        
        # CPU temperature
        if snapshot.cpu.temperature:
            temp = snapshot.cpu.temperature
            if temp > 90:
                score -= (temp - 90) * 3
            elif temp > 80:
                score -= (temp - 80) * 2
            elif temp > 70:
                score -= (temp - 70) * 1
            temp_count += 1
        
        # GPU temperatures
        for gpu in snapshot.gpu:
            if gpu.temperature:
                temp = gpu.temperature
                if temp > 95:
                    score -= (temp - 95) * 3
                elif temp > 85:
                    score -= (temp - 85) * 2
                elif temp > 75:
                    score -= (temp - 75) * 1
                temp_count += 1
        
        # Storage temperatures
        for storage in snapshot.storage:
            if storage.temperature:
                temp = storage.temperature
                if temp > 70:
                    score -= (temp - 70) * 2
                elif temp > 60:
                    score -= (temp - 60) * 1
                temp_count += 1
        
        # Check for thermal throttling
        if getattr(snapshot, 'thermal_throttling', False):
            score -= 30
        
        return min(100.0, max(0.0, score))
    
    def _calculate_performance_health(self, snapshot: SystemSnapshot) -> float:
        """Calculate performance headroom score."""
        score = 100.0
        
        # CPU headroom
        cpu_headroom = 100 - snapshot.cpu.utilization
        score = (score + cpu_headroom) / 2
        
        # Memory headroom
        memory_headroom = 100 - snapshot.memory.usage_percentage
        score = (score + memory_headroom) / 2
        
        # System load headroom
        load_1min = getattr(snapshot, 'cpu_load_1min', 0)
        cpu_cores = snapshot.cpu.cores
        if cpu_cores > 0:
            load_headroom = max(0, (cpu_cores - load_1min) / cpu_cores * 100)
            score = (score + load_headroom) / 2
        
        # I/O wait (Linux-specific)
        # This would need additional data collection
        
        return min(100.0, max(0.0, score))
    
    def _generate_health_insights(self, component_scores: Dict[str, float], 
                               snapshot: SystemSnapshot) -> Tuple[List[str], List[str], List[str]]:
        """Generate health insights, warnings, and recommendations."""
        issues = []
        warnings = []
        recommendations = []
        
        # CPU insights
        cpu_score = component_scores.get('cpu', 100)
        if cpu_score < 50:
            issues.append("CPU health is poor - high usage or temperature detected")
            recommendations.append("Consider closing unnecessary applications or checking for malware")
        elif cpu_score < 70:
            warnings.append("CPU health is fair - monitoring recommended")
        
        if snapshot.cpu.temperature and snapshot.cpu.temperature > 85:
            issues.append("CPU temperature is critically high")
            recommendations.append("Check cooling system and ensure proper ventilation")
        
        # Memory insights
        memory_score = component_scores.get('memory', 100)
        if memory_score < 50:
            issues.append("Memory health is poor - high usage or pressure")
            recommendations.append("Close unused applications or consider adding more RAM")
        elif memory_score < 70:
            warnings.append("Memory health is fair - high usage detected")
        
        if snapshot.memory.usage_percentage > 90:
            issues.append("Memory usage is critically high")
            recommendations.append("Free up memory by closing applications or restarting system")
        
        # Storage insights
        storage_score = component_scores.get('storage', 100)
        if storage_score < 50:
            issues.append("Storage health is poor")
            recommendations.append("Check disk health and consider cleanup or replacement")
        elif storage_score < 70:
            warnings.append("Storage health is fair")
        
        for storage in snapshot.storage:
            if storage.usage_percentage > 95:
                issues.append(f"Storage {storage.device} is nearly full")
                recommendations.append(f"Clean up files on {storage.device} or expand storage")
            elif storage.smart_health == "FAIL":
                issues.append(f"Storage {storage.device} SMART status is failing")
                recommendations.append(f"Backup data and replace {storage.device} immediately")
        
        # GPU insights
        gpu_score = component_scores.get('gpu', 100)
        if gpu_score < 50:
            issues.append("GPU health is poor")
            recommendations.append("Check GPU cooling and reduce graphics load")
        elif gpu_score < 70:
            warnings.append("GPU health is fair")
        
        for gpu in snapshot.gpu:
            if gpu.temperature and gpu.temperature > 90:
                issues.append(f"GPU temperature is critically high")
                recommendations.append("Check GPU cooling and reduce graphics workload")
        
        # Battery insights
        battery_score = component_scores.get('battery', 100)
        if snapshot.battery and snapshot.battery.present:
            if battery_score < 40:
                issues.append("Battery health is poor")
                recommendations.append("Consider battery replacement for optimal performance")
            elif battery_score < 60:
                warnings.append("Battery health is declining")
            
            if snapshot.battery.estimated_health and snapshot.battery.estimated_health < 30:
                issues.append("Battery capacity is severely degraded")
                recommendations.append("Battery replacement recommended for mobile usage")
        
        # Thermal insights
        thermal_score = component_scores.get('thermal', 100)
        if thermal_score < 50:
            issues.append("System thermal health is poor")
            recommendations.append("Improve system cooling and ventilation")
        elif thermal_score < 70:
            warnings.append("System running warm - monitor temperatures")
        
        if getattr(snapshot, 'thermal_throttling', False):
            issues.append("Thermal throttling detected - performance reduced")
            recommendations.append("Improve cooling to restore full performance")
        
        # Performance insights
        performance_score = component_scores.get('performance', 100)
        if performance_score < 30:
            issues.append("System performance headroom is very low")
            recommendations.append("System is heavily loaded - consider upgrading hardware")
        elif performance_score < 50:
            warnings.append("Limited performance headroom available")
        
        return issues, warnings, recommendations
    
    def get_health_trend(self, history: List[SystemSnapshot], window_minutes: int = 60) -> Dict[str, str]:
        """Analyze health trends over time."""
        if len(history) < 2:
            return {}
        
        # Calculate health scores for each snapshot
        scores = []
        timestamps = []
        
        for snapshot in history:
            health = self.calculate_health_score(snapshot)
            scores.append(health.overall_score)
            timestamps.append(snapshot.timestamp)
        
        # Calculate trend
        if len(scores) < 2:
            return {}
        
        # Simple linear trend calculation
        recent_scores = scores[-min(10, len(scores)):]  # Last 10 points
        if len(recent_scores) < 2:
            return {}
        
        # Calculate slope (trend)
        x = list(range(len(recent_scores)))
        n = len(recent_scores)
        sum_x = sum(x)
        sum_y = sum(recent_scores)
        sum_xy = sum(x[i] * recent_scores[i] for i in range(n))
        sum_x2 = sum(x[i] ** 2 for i in range(n))
        
        slope = (n * sum_xy - sum_x * sum_y) / (n * sum_x2 - sum_x ** 2) if n * sum_x2 - sum_x ** 2 != 0 else 0
        
        # Determine trend direction
        if slope > 0.5:
            trend = "improving"
        elif slope < -0.5:
            trend = "declining"
        else:
            trend = "stable"
        
        return {
            'trend': trend,
            'slope': slope,
            'current_score': scores[-1],
            'average_score': sum(recent_scores) / len(recent_scores),
            'min_score': min(recent_scores),
            'max_score': max(recent_scores)
        }
    
    def get_component_health_breakdown(self, snapshot: SystemSnapshot) -> Dict[str, Dict[str, any]]:
        """Get detailed health breakdown for each component."""
        health = self.calculate_health_score(snapshot)
        
        return {
            'overall': {
                'score': health.overall_score,
                'status': self._get_health_status(health.overall_score),
                'issues': health.issues,
                'warnings': health.warnings,
                'recommendations': health.recommendations
            },
            'cpu': {
                'score': health.thermal_health if hasattr(health, 'thermal_health') else 100,
                'status': self._get_health_status(health.thermal_health if hasattr(health, 'thermal_health') else 100),
                'utilization': snapshot.cpu.utilization,
                'temperature': snapshot.cpu.temperature
            },
            'memory': {
                'score': 100 - snapshot.memory.usage_percentage,
                'status': self._get_health_status(100 - snapshot.memory.usage_percentage),
                'usage': snapshot.memory.usage_percentage,
                'pressure': snapshot.memory_pressure
            },
            'storage': {
                'score': health.storage_health,
                'status': self._get_health_status(health.storage_health),
                'devices': [
                    {
                        'device': storage.device,
                        'usage': storage.usage_percentage,
                        'health': storage.smart_health
                    }
                    for storage in snapshot.storage
                ]
            },
            'gpu': {
                'score': 100 - (sum(gpu.utilization for gpu in snapshot.gpu) / len(snapshot.gpu)) if snapshot.gpu else 100,
                'status': 'good' if not snapshot.gpu else self._get_health_status(100 - (sum(gpu.utilization for gpu in snapshot.gpu) / len(snapshot.gpu))),
                'gpus': [
                    {
                        'model': gpu.model,
                        'utilization': gpu.utilization,
                        'temperature': gpu.temperature
                    }
                    for gpu in snapshot.gpu
                ]
            },
            'battery': {
                'score': health.battery_health if snapshot.battery and snapshot.battery.present else 100,
                'status': self._get_health_status(health.battery_health if snapshot.battery and snapshot.battery.present else 100),
                'health': snapshot.battery.estimated_health if snapshot.battery else None,
                'wear': snapshot.battery.wear_percentage if snapshot.battery else None
            }
        }
    
    def _get_health_status(self, score: float) -> str:
        """Get health status label based on score."""
        if score >= self.thresholds['excellent']:
            return "excellent"
        elif score >= self.thresholds['good']:
            return "good"
        elif score >= self.thresholds['fair']:
            return "fair"
        elif score >= self.thresholds['poor']:
            return "poor"
        else:
            return "critical"

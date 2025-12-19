"""
Terminal-based dashboard using Rich library for real-time system monitoring.
"""
import time
import threading
from typing import Optional, Dict, Any
from datetime import datetime

try:
    from rich.console import Console
    from rich.layout import Layout
    from rich.panel import Panel
    from rich.progress import Progress, BarColumn, TextColumn
    from rich.table import Table
    from rich.live import Live
    from rich.text import Text
    from rich.align import Align
    from rich.columns import Columns
    from rich import box
    RICH_AVAILABLE = True
except ImportError:
    RICH_AVAILABLE = False

from core.models import SystemSnapshot, SystemHealth, BottleneckAnalysis
from analytics.health_score import HealthScorer
from analytics.bottleneck import BottleneckDetector
from monitoring.realtime import MonitoringController, MonitoringConfig


class TerminalDashboard:
    """Rich-based terminal dashboard for real-time system monitoring."""
    
    def __init__(self):
        if not RICH_AVAILABLE:
            raise ImportError("Rich library is required. Install with: pip install rich")
        
        self.console = Console()
        self.layout = Layout()
        self.health_scorer = HealthScorer()
        self.bottleneck_detector = BottleneckDetector()
        
        # Monitoring setup
        config = MonitoringConfig(update_interval=1.0, enable_logging=False, enable_alerts=True)
        self.controller = MonitoringController(config)
        
        # Data storage
        self.current_snapshot: Optional[SystemSnapshot] = None
        self.current_health: Optional[SystemHealth] = None
        self.current_bottleneck: Optional[BottleneckAnalysis] = None
        
        # UI state
        self.running = False
        self.update_interval = 1.0
        self.show_details = False
        self.selected_panel = "overview"
    
    def start(self) -> None:
        """Start the terminal dashboard."""
        self.running = True
        self.controller.start()
        
        # Setup layout
        self._setup_layout()
        
        # Start live display
        try:
            with Live(self.layout, refresh_per_second=1, screen=True) as live:
                while self.running:
                    self._update_data()
                    self._update_layout()
                    live.update(self.layout)
                    time.sleep(self.update_interval)
        except KeyboardInterrupt:
            self.stop()
    
    def stop(self) -> None:
        """Stop the terminal dashboard."""
        self.running = False
        self.controller.stop()
        self.console.print("\n[yellow]Dashboard stopped[/yellow]")
    
    def _setup_layout(self) -> None:
        """Setup the dashboard layout."""
        self.layout.split(
            Layout(name="header", size=3),
            Layout(name="main"),
            Layout(name="footer", size=3)
        )
        
        self.layout["main"].split_row(
            Layout(name="left", ratio=1),
            Layout(name="right", ratio=1)
        )
        
        self.layout["left"].split_column(
            Layout(name="system_info", size=12),
            Layout(name="performance", size=10),
            Layout(name="health", size=8)
        )
        
        self.layout["right"].split_column(
            Layout(name="hardware", size=15),
            Layout(name="bottlenecks", size=8),
            Layout(name="alerts", size=7)
        )
    
    def _update_data(self) -> None:
        """Update current data from monitoring system."""
        self.current_snapshot = self.controller.monitor.get_current_snapshot()
        
        if self.current_snapshot:
            self.current_health = self.health_scorer.calculate_health_score(self.current_snapshot)
            self.current_bottleneck = self.bottleneck_detector.detect_bottleneck(self.current_snapshot)
    
    def _update_layout(self) -> None:
        """Update all layout panels."""
        self._update_header()
        self._update_system_info()
        self._update_performance()
        self._update_health()
        self._update_hardware()
        self._update_bottlenecks()
        self._update_alerts()
        self._update_footer()
    
    def _update_header(self) -> None:
        """Update header panel."""
        if self.current_snapshot:
            title = f"[bold blue]USID - Unified System Intelligence Dashboard[/bold blue]"
            subtitle = f"[dim]{self.current_snapshot.hostname} | {self.current_snapshot.os_name} {self.current_snapshot.os_version}[/dim]"
            time_str = f"[cyan]{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}[/cyan]"
            
            header_content = Align.center(
                Text.from_markup(f"{title}\n{subtitle}\n{time_str}")
            )
        else:
            header_content = Align.center(Text("[bold blue]USID - Loading...[/bold blue]"))
        
        self.layout["header"].update(Panel(header_content, box=box.ROUNDED))
    
    def _update_system_info(self) -> None:
        """Update system information panel."""
        if not self.current_snapshot:
            self.layout["system_info"].update(Panel("Loading...", box=box.ROUNDED))
            return
        
        # Create system info table
        table = Table(show_header=False, box=None, padding=(0, 1))
        table.add_column("Metric", style="cyan")
        table.add_column("Value", style="white")
        
        # CPU info
        cpu_info = f"{self.current_snapshot.cpu.model} ({self.current_snapshot.cpu.cores}c/{self.current_snapshot.cpu.threads}t)"
        table.add_row("CPU", cpu_info)
        
        # Memory info
        memory_info = f"{self.current_snapshot.memory.current_usage}MB / {self.current_snapshot.memory.total_capacity}MB"
        table.add_row("Memory", memory_info)
        
        # Storage info
        if self.current_snapshot.storage:
            storage_count = len(self.current_snapshot.storage)
            total_storage = sum(s.total_size for s in self.current_snapshot.storage)
            storage_info = f"{storage_count} drives, {total_storage}GB total"
            table.add_row("Storage", storage_info)
        
        # GPU info
        if self.current_snapshot.gpu:
            gpu_count = len(self.current_snapshot.gpu)
            gpu_models = ", ".join([gpu.model.split()[0] for gpu in self.current_snapshot.gpu[:2]])
            table.add_row("GPU", f"{gpu_count}x {gpu_models}")
        
        # Battery info (if present)
        if self.current_snapshot.battery and self.current_snapshot.battery.present:
            battery_info = f"{self.current_snapshot.battery.percentage:.1f}% ({self.current_snapshot.battery.status})"
            table.add_row("Battery", battery_info)
        
        # Uptime
        uptime_hours = self.current_snapshot.uptime // 3600
        uptime_mins = (self.current_snapshot.uptime % 3600) // 60
        table.add_row("Uptime", f"{uptime_hours}h {uptime_mins}m")
        
        self.layout["system_info"].update(Panel(table, title="[bold]System Overview[/bold]", box=box.ROUNDED))
    
    def _update_performance(self) -> None:
        """Update performance metrics panel."""
        if not self.current_snapshot:
            self.layout["performance"].update(Panel("Loading...", box=box.ROUNDED))
            return
        
        # Create performance bars
        performance_data = [
            ("CPU Usage", self.current_snapshot.cpu.utilization, "red"),
            ("Memory Usage", self.current_snapshot.memory.usage_percentage, "yellow"),
            ("Memory Pressure", self.current_snapshot.memory_pressure, "orange"),
        ]
        
        # Add GPU if present
        if self.current_snapshot.gpu:
            gpu_usage = sum(gpu.utilization for gpu in self.current_snapshot.gpu) / len(self.current_snapshot.gpu)
            performance_data.append(("GPU Usage", gpu_usage, "blue"))
        
        # Add storage usage
        if self.current_snapshot.storage:
            avg_storage = sum(s.usage_percentage for s in self.current_snapshot.storage) / len(self.current_snapshot.storage)
            performance_data.append(("Storage Usage", avg_storage, "green"))
        
        # Create progress bars
        progress_content = []
        for label, value, color in performance_data:
            # Create a simple progress bar using text
            bar_length = 20
            filled_length = int(bar_length * value / 100)
            bar = "█" * filled_length + "░" * (bar_length - filled_length)
            
            color_code = {
                "red": "red",
                "yellow": "yellow", 
                "orange": "orange3",
                "blue": "blue",
                "green": "green"
            }.get(color, "white")
            
            progress_content.append(f"[{color_code}]{label:12} [{color_code}]{bar}[white] {value:5.1f}%")
        
        performance_text = Text("\n".join(progress_content))
        self.layout["performance"].update(Panel(performance_text, title="[bold]Performance[/bold]", box=box.ROUNDED))
    
    def _update_health(self) -> None:
        """Update health score panel."""
        if not self.current_health:
            self.layout["health"].update(Panel("Loading...", box=box.ROUNDED))
            return
        
        # Health score display
        overall_score = self.current_health.overall_score
        health_color = "green" if overall_score >= 75 else "yellow" if overall_score >= 50 else "red"
        
        health_text = Text()
        health_text.append(f"Overall Health: ", style="white")
        health_text.append(f"{overall_score:.1f}/100", style=f"bold {health_color}")
        
        # Component health bars
        components = [
            ("Thermal", self.current_health.thermal_health),
            ("Battery", self.current_health.battery_health),
            ("Storage", self.current_health.storage_health),
            ("Performance", self.current_health.performance_headroom)
        ]
        
        health_text.append("\n\n")
        for name, score in components:
            if score is not None:
                color = "green" if score >= 75 else "yellow" if score >= 50 else "red"
                health_text.append(f"{name:10}: ", style="white")
                health_text.append(f"{score:.1f}/100", style=color)
                health_text.append("\n")
        
        # Issues and warnings
        if self.current_health.issues:
            health_text.append("\n[red]Issues:[/red]")
            for issue in self.current_health.issues[:2]:  # Show first 2 issues
                health_text.append(f"\n• {issue}", style="red")
        
        self.layout["health"].update(Panel(health_text, title="[bold]System Health[/bold]", box=box.ROUNDED))
    
    def _update_hardware(self) -> None:
        """Update hardware details panel."""
        if not self.current_snapshot:
            self.layout["hardware"].update(Panel("Loading...", box=box.ROUNDED))
            return
        
        # Create hardware details table
        table = Table(box=box.SIMPLE, show_header=True)
        table.add_column("Component", style="cyan", width=12)
        table.add_column("Details", style="white")
        table.add_column("Status", style="white", width=8)
        
        # CPU details
        cpu_temp = f"{self.current_snapshot.cpu.temperature:.1f}°C" if self.current_snapshot.cpu.temperature else "N/A"
        table.add_row(
            "CPU",
            f"{self.current_snapshot.cpu.cores} cores @ {self.current_snapshot.cpu.base_clock:.1f}GHz",
            cpu_temp
        )
        
        # Memory details
        memory_speed = f"{self.current_snapshot.memory.speed}MHz" if self.current_snapshot.memory.speed else "N/A"
        table.add_row(
            "Memory",
            f"{self.current_snapshot.memory.total_capacity}MB {self.current_snapshot.memory.memory_type or ''}",
            memory_speed
        )
        
        # Storage details
        for i, storage in enumerate(self.current_snapshot.storage[:3]):  # Show first 3
            status = storage.smart_health or "OK"
            status_color = "red" if status == "FAIL" else "yellow" if status == "WARNING" else "green"
            table.add_row(
                f"Storage {i+1}",
                f"{storage.model[:30]}... ({storage.total_size}GB)",
                f"[{status_color}]{status}[white]"
            )
        
        # GPU details
        for i, gpu in enumerate(self.current_snapshot.gpu[:2]):  # Show first 2
            gpu_temp = f"{gpu.temperature:.1f}°C" if gpu.temperature else "N/A"
            table.add_row(
                f"GPU {i+1}",
                f"{gpu.model[:25]}...",
                gpu_temp
            )
        
        # Network details
        for i, interface in enumerate(self.current_snapshot.network[:2]):  # Show first 2
            status = "UP" if interface.is_up else "DOWN"
            status_color = "green" if interface.is_up else "red"
            table.add_row(
                f"Net {i+1}",
                f"{interface.name} ({interface.interface_type})",
                f"[{status_color}]{status}[white]"
            )
        
        self.layout["hardware"].update(Panel(table, title="[bold]Hardware Details[/bold]", box=box.ROUNDED))
    
    def _update_bottlenecks(self) -> None:
        """Update bottlenecks panel."""
        if not self.current_bottleneck:
            self.layout["bottlenecks"].update(Panel("Loading...", box=box.ROUNDED))
            return
        
        # Bottleneck analysis
        bottleneck_text = Text()
        
        # Primary bottleneck
        bottleneck_text.append("Primary: ", style="white")
        bottleneck_text.append(f"{self.current_bottleneck.primary_bottleneck.value}", style="bold red")
        bottleneck_text.append(f" (Severity: {self.current_bottleneck.severity:.1f}/100)", style="white")
        
        # Description
        bottleneck_text.append(f"\n\n{self.current_bottleneck.description}", style="yellow")
        
        # Top recommendation
        if self.current_bottleneck.recommendations:
            bottleneck_text.append(f"\n\n[bold]Top Recommendation:[/bold]\n", style="white")
            bottleneck_text.append(f"• {self.current_bottleneck.recommendations[0]}", style="cyan")
        
        self.layout["bottlenecks"].update(
            Panel(bottleneck_text, title="[bold red]Bottleneck Analysis[/bold red]", box=box.ROUNDED)
        )
    
    def _update_alerts(self) -> None:
        """Update alerts panel."""
        # Get recent alerts from monitoring system
        alerts = []  # Would be populated from alert manager
        
        if not alerts:
            alert_text = Text("No active alerts", style="green")
        else:
            alert_text = Text()
            for alert in alerts[:3]:  # Show last 3 alerts
                severity_color = {
                    "CRITICAL": "red",
                    "WARNING": "yellow", 
                    "INFO": "blue"
                }.get(alert.severity, "white")
                
                alert_text.append(f"[{severity_color}]{alert.severity}:[/] ", style=severity_color)
                alert_text.append(f"{alert.message[:40]}...\n", style="white")
        
        self.layout["alerts"].update(Panel(alert_text, title="[bold]Recent Alerts[/bold]", box=box.ROUNDED))
    
    def _update_footer(self) -> None:
        """Update footer panel."""
        footer_text = "[dim]Press Ctrl+C to exit | USID v1.0 by AmirHosseinRasti[/dim]"
        self.layout["footer"].update(Panel(Align.center(Text.from_markup(footer_text)), box=box.ROUNDED))


class SimpleTerminalUI:
    """Simplified terminal UI for systems without Rich library."""
    
    def __init__(self):
        self.health_scorer = HealthScorer()
        self.bottleneck_detector = BottleneckDetector()
        
        # Monitoring setup
        config = MonitoringConfig(update_interval=2.0, enable_logging=False, enable_alerts=False)
        self.controller = MonitoringController(config)
        
        self.running = False
    
    def start(self) -> None:
        """Start the simple terminal UI."""
        self.running = True
        self.controller.start()
        
        try:
            while self.running:
                self._display_simple_dashboard()
                time.sleep(2.0)
        except KeyboardInterrupt:
            self.stop()
    
    def stop(self) -> None:
        """Stop the simple terminal UI."""
        self.running = False
        self.controller.stop()
        print("\nDashboard stopped.")
    
    def _display_simple_dashboard(self) -> None:
        """Display a simple text-based dashboard."""
        # Clear screen (works on most terminals)
        print("\033[2J\033[H", end="")
        
        snapshot = self.controller.monitor.get_current_snapshot()
        if not snapshot:
            print("Loading system information...")
            return
        
        health = self.health_scorer.calculate_health_score(snapshot)
        bottleneck = self.bottleneck_detector.detect_bottleneck(snapshot)
        
        # Header
        print("=" * 60)
        print(f"USID - Unified System Intelligence Dashboard")
        print(f"System: {snapshot.hostname} | {snapshot.os_name}")
        print(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("=" * 60)
        
        # System Overview
        print(f"\n[SYSTEM OVERVIEW]")
        print(f"CPU: {snapshot.cpu.model} ({snapshot.cpu.cores} cores)")
        print(f"Memory: {snapshot.memory.current_usage}MB / {snapshot.memory.total_capacity}MB ({snapshot.memory.usage_percentage:.1f}%)")
        print(f"Storage: {len(snapshot.storage)} drives")
        if snapshot.battery and snapshot.battery.present:
            print(f"Battery: {snapshot.battery.percentage:.1f}%")
        
        # Performance
        print(f"\n[PERFORMANCE]")
        print(f"CPU Usage: {snapshot.cpu.utilization:.1f}%")
        if snapshot.cpu.temperature:
            print(f"CPU Temp: {snapshot.cpu.temperature:.1f}°C")
        print(f"Memory Usage: {snapshot.memory.usage_percentage:.1f}%")
        print(f"Memory Pressure: {snapshot.memory_pressure:.1f}")
        
        if snapshot.gpu:
            gpu_usage = sum(gpu.utilization for gpu in snapshot.gpu) / len(snapshot.gpu)
            print(f"GPU Usage: {gpu_usage:.1f}%")
        
        # Health
        print(f"\n[HEALTH]")
        health_color = "GOOD" if health.overall_score >= 75 else "FAIR" if health.overall_score >= 50 else "POOR"
        print(f"Overall Health: {health.overall_score:.1f}/100 ({health_color})")
        
        if health.issues:
            print("Issues:")
            for issue in health.issues[:2]:
                print(f"  • {issue}")
        
        # Bottleneck
        print(f"\n[BOTTLENECK]")
        print(f"Primary: {bottleneck.primary_bottleneck.value}")
        print(f"Severity: {bottleneck.severity:.1f}/100")
        if bottleneck.recommendations:
            print(f"Recommendation: {bottleneck.recommendations[0]}")
        
        print("\n" + "=" * 60)
        print("Press Ctrl+C to exit")


def run_terminal_dashboard(simple: bool = False) -> None:
    """Run the terminal dashboard."""
    if simple or not RICH_AVAILABLE:
        dashboard = SimpleTerminalUI()
    else:
        dashboard = TerminalDashboard()
    
    try:
        dashboard.start()
    except KeyboardInterrupt:
        dashboard.stop()
    except Exception as e:
        print(f"Error running dashboard: {e}")
        if not simple and RICH_AVAILABLE:
            print("Falling back to simple UI...")
            run_terminal_dashboard(simple=True)

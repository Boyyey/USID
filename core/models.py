"""
Data models for system information using Pydantic for structured data.
"""
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime
from enum import Enum


class Architecture(Enum):
    X86_64 = "x86_64"
    ARM64 = "arm64"
    X86 = "x86"
    UNKNOWN = "unknown"


class CPUInfo(BaseModel):
    model: str
    architecture: Architecture
    cores: int
    threads: int
    base_clock: float  # GHz
    boost_clock: Optional[float] = None  # GHz
    cache_l1: Optional[str] = None
    cache_l2: Optional[str] = None
    cache_l3: Optional[str] = None
    instruction_sets: List[str] = Field(default_factory=list)
    current_frequencies: List[float] = Field(default_factory=list)  # per core
    power_limits: Dict[str, float] = Field(default_factory=dict)  # PL1, PL2
    utilization: float = 0.0  # percentage
    temperature: Optional[float] = None  # Celsius


class GPUInfo(BaseModel):
    model: str
    vendor: str  # NVIDIA, AMD, Intel
    vram_size: Optional[int] = None  # MB
    driver_version: Optional[str] = None
    clock_speed: Optional[float] = None  # MHz
    utilization: float = 0.0  # percentage
    temperature: Optional[float] = None  # Celsius
    compute_capability: Optional[str] = None
    memory_usage: Optional[int] = None  # MB
    power_usage: Optional[float] = None  # Watts


class MemoryInfo(BaseModel):
    total_capacity: int  # MB
    speed: Optional[int] = None  # MHz
    memory_type: Optional[str] = None  # DDR4, DDR5, etc.
    slots_used: int = 1
    slots_total: int = 1
    current_usage: int = 0  # MB
    usage_percentage: float = 0.0
    swap_total: Optional[int] = None  # MB
    swap_used: Optional[int] = None  # MB
    swap_percentage: float = 0.0
    memory_pressure: float = 0.0  # 0-100 scale


class StorageType(Enum):
    SSD = "SSD"
    HDD = "HDD"
    NVME = "NVMe"
    UNKNOWN = "unknown"


class StorageInfo(BaseModel):
    device: str
    model: str
    storage_type: StorageType
    interface: str  # SATA, PCIe, etc.
    filesystem: Optional[str] = None
    total_size: int  # GB
    used_space: int  # GB
    free_space: int  # GB
    usage_percentage: float = 0.0
    read_speed: Optional[float] = None  # MB/s
    write_speed: Optional[float] = None  # MB/s
    
    # SMART data
    smart_health: Optional[str] = None  # "OK", "WARNING", "FAIL"
    wear_level: Optional[int] = None  # percentage
    bad_sectors: Optional[int] = None
    power_on_hours: Optional[int] = None
    temperature: Optional[float] = None  # Celsius


class BatteryInfo(BaseModel):
    present: bool = False
    design_capacity: Optional[int] = None  # mWh
    current_capacity: Optional[int] = None  # mWh
    full_capacity: Optional[int] = None  # mWh
    wear_percentage: Optional[float] = None  # 0-100
    charge_cycles: Optional[int] = None
    charging_rate: Optional[float] = None  # W
    discharge_rate: Optional[float] = None  # W
    estimated_health: Optional[float] = None  # 0-100
    power_draw: Optional[float] = None  # W
    percentage: float = 0.0
    time_remaining: Optional[int] = None  # minutes
    status: str = "Unknown"  # Charging, Discharging, Full, Unknown


class MotherboardInfo(BaseModel):
    manufacturer: str
    model: str
    bios_version: Optional[str] = None
    bios_date: Optional[str] = None
    firmware_version: Optional[str] = None
    tpm_version: Optional[float] = None
    secure_boot: Optional[bool] = None
    chipset: Optional[str] = None


class NetworkInterface(BaseModel):
    name: str
    mac_address: str
    ip_addresses: List[str] = Field(default_factory=list)
    link_speed: Optional[int] = None  # Mbps
    is_up: bool = False
    interface_type: str = "Unknown"  # Ethernet, WiFi, etc.
    signal_strength: Optional[int] = None  # WiFi signal %
    
    # Live metrics
    bytes_sent: int = 0
    bytes_recv: int = 0
    packets_sent: int = 0
    packets_recv: int = 0
    throughput_up: float = 0.0  # Mbps
    throughput_down: float = 0.0  # Mbps
    latency: Optional[float] = None  # ms
    packet_loss: float = 0.0  # percentage


class SystemInfo(BaseModel):
    timestamp: datetime = Field(default_factory=datetime.now)
    hostname: str
    os_name: str
    os_version: str
    os_architecture: str
    uptime: int = 0  # seconds
    
    cpu: CPUInfo
    gpu: List[GPUInfo] = Field(default_factory=list)
    memory: MemoryInfo
    storage: List[StorageInfo] = Field(default_factory=list)
    battery: Optional[BatteryInfo] = None
    motherboard: MotherboardInfo
    network: List[NetworkInterface] = Field(default_factory=list)


class SystemSnapshot(SystemInfo):
    """Extended model for real-time monitoring snapshots"""
    cpu_load_1min: float = 0.0
    cpu_load_5min: float = 0.0
    cpu_load_15min: float = 0.0
    process_count: int = 0
    boot_time: Optional[datetime] = None
    
    # Performance metrics
    disk_io_read: float = 0.0  # MB/s
    disk_io_write: float = 0.0  # MB/s
    network_io_sent: float = 0.0  # Mbps
    network_io_recv: float = 0.0  # Mbps
    
    # System health metrics
    thermal_throttling: bool = False
    power_throttling: bool = False
    overall_health_score: float = 0.0  # 0-100


class BottleneckType(Enum):
    CPU = "CPU"
    MEMORY = "Memory"
    STORAGE = "Storage"
    GPU = "GPU"
    NETWORK = "Network"
    THERMAL = "Thermal"
    POWER = "Power"


class BottleneckAnalysis(BaseModel):
    primary_bottleneck: BottleneckType
    severity: float  # 0-100 scale
    description: str
    recommendations: List[str] = Field(default_factory=list)
    affected_components: List[str] = Field(default_factory=list)


class SystemHealth(BaseModel):
    overall_score: float  # 0-100
    thermal_health: float = 0.0
    battery_health: float = 0.0
    storage_health: float = 0.0
    performance_headroom: float = 0.0
    
    issues: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    recommendations: List[str] = Field(default_factory=list)


class Alert(BaseModel):
    timestamp: datetime = Field(default_factory=datetime.now)
    severity: str  # INFO, WARNING, CRITICAL
    component: str
    message: str
    value: Optional[float] = None
    threshold: Optional[float] = None
    resolved: bool = False

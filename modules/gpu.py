"""
GPU information collector for cross-platform hardware detection.
"""
import platform
import os
import subprocess
import re
from typing import Dict, List, Optional

try:
    import GPUtil
    GPUTIL_AVAILABLE = True
except ImportError:
    GPUTIL_AVAILABLE = False

try:
    import pynvml
    NVML_AVAILABLE = True
    try:
        pynvml.nvmlInit()
        NVML_INITIALIZED = True
    except:
        NVML_INITIALIZED = False
except ImportError:
    NVML_AVAILABLE = False
    NVML_INITIALIZED = False

from core.models import GPUInfo
from core.permissions import PermissionManager, RequiredPermission


class GPUCollector:
    """Collects GPU information across different platforms."""
    
    def __init__(self, permission_manager: PermissionManager):
        self.permission_manager = permission_manager
        self.system = platform.system().lower()
    
    def get_gpu_info(self) -> List[GPUInfo]:
        """Get comprehensive GPU information."""
        gpus = []
        
        # Try NVIDIA GPUs first
        nvidia_gpus = self._get_nvidia_gpus()
        gpus.extend(nvidia_gpus)
        
        # Try AMD GPUs
        amd_gpus = self._get_amd_gpus()
        gpus.extend(amd_gpus)
        
        # Try Intel GPUs
        intel_gpus = self._get_intel_gpus()
        gpus.extend(intel_gpus)
        
        # Fallback using GPUtil
        if not gpus and GPUTIL_AVAILABLE:
            gpus = self._get_gputil_gpus()
        
        return gpus
    
    def _get_nvidia_gpus(self) -> List[GPUInfo]:
        """Get NVIDIA GPU information."""
        gpus = []
        
        if NVML_AVAILABLE and NVML_INITIALIZED:
            try:
                device_count = pynvml.nvmlDeviceGetCount()
                for i in range(device_count):
                    handle = pynvml.nvmlDeviceGetHandleByIndex(i)
                    
                    # Get GPU name
                    name = pynvml.nvmlDeviceGetName(handle).decode('utf-8')
                    
                    # Get memory info
                    memory_info = pynvml.nvmlDeviceGetMemoryInfo(handle)
                    vram_size = memory_info.total // (1024 * 1024)  # Convert to MB
                    
                    # Get driver version
                    try:
                        driver_version = pynvml.nvmlSystemGetDriverVersion().decode('utf-8')
                    except:
                        driver_version = None
                    
                    # Get clock speeds
                    try:
                        graphics_clock = pynvml.nvmlDeviceGetClockInfo(handle, pynvml.NVML_CLOCK_GRAPHICS)
                        memory_clock = pynvml.nvmlDeviceGetClockInfo(handle, pynvml.NVML_CLOCK_MEM)
                        clock_speed = graphics_clock  # MHz
                    except:
                        clock_speed = None
                    
                    # Get compute capability
                    try:
                        major, minor = pynvml.nvmlDeviceGetCudaComputeCapability(handle)
                        compute_capability = f"{major}.{minor}"
                    except:
                        compute_capability = None
                    
                    gpu_info = GPUInfo(
                        model=name,
                        vendor="NVIDIA",
                        vram_size=vram_size,
                        driver_version=driver_version,
                        clock_speed=clock_speed,
                        compute_capability=compute_capability
                    )
                    gpus.append(gpu_info)
                    
            except Exception as e:
                pass
        
        return gpus
    
    def _get_amd_gpus(self) -> List[GPUInfo]:
        """Get AMD GPU information."""
        gpus = []
        
        if self.system == "windows":
            gpus.extend(self._get_amd_windows_gpus())
        elif self.system == "linux":
            gpus.extend(self._get_amd_linux_gpus())
        
        return gpus
    
    def _get_amd_windows_gpus(self) -> List[GPUInfo]:
        """Get AMD GPU info on Windows."""
        gpus = []
        
        try:
            import wmi
            c = wmi.WMI()
            
            for gpu in c.Win32_VideoController():
                if 'AMD' in gpu.Name or 'Radeon' in gpu.Name or 'ATI' in gpu.Name:
                    gpu_info = GPUInfo(
                        model=gpu.Name,
                        vendor="AMD",
                        driver_version=gpu.DriverVersion
                    )
                    gpus.append(gpu_info)
                    
        except ImportError:
            pass
        
        return gpus
    
    def _get_amd_linux_gpus(self) -> List[GPUInfo]:
        """Get AMD GPU info on Linux."""
        gpus = []
        
        # Try using rocm-smi
        try:
            result = subprocess.run(['rocm-smi', '--showproductname'], 
                                  capture_output=True, text=True, timeout=5)
            if result.returncode == 0:
                # Parse rocm-smi output
                for line in result.stdout.split('\n'):
                    if 'Card series' in line or 'GPU' in line:
                        # Extract GPU model from line
                        model_match = re.search(r'([A-Za-z0-9\s]+[Rr]adeon|[A-Za-z0-9\s]+RX)', line)
                        if model_match:
                            gpu_info = GPUInfo(
                                model=model_match.group(1).strip(),
                                vendor="AMD"
                            )
                            gpus.append(gpu_info)
        except (subprocess.TimeoutExpired, FileNotFoundError):
            pass
        
        # Try reading from /sys/class/drm
        try:
            drm_path = '/sys/class/drm'
            if os.path.exists(drm_path):
                for card in os.listdir(drm_path):
                    if card.startswith('card') and os.path.isdir(f"{drm_path}/{card}"):
                        try:
                            with open(f"{drm_path}/{card}/device/vendor", 'r') as f:
                                vendor_id = f.read().strip()
                                if vendor_id == '0x1002':  # AMD vendor ID
                                    # Try to get GPU name
                                    try:
                                        with open(f"{drm_path}/{card}/device/device", 'r') as f:
                                            device_id = f.read().strip()
                                            # Map device ID to name (simplified)
                                            gpu_info = GPUInfo(
                                                model=f"AMD GPU ({device_id})",
                                                vendor="AMD"
                                            )
                                            gpus.append(gpu_info)
                                    except:
                                        gpu_info = GPUInfo(
                                            model="AMD GPU",
                                            vendor="AMD"
                                        )
                                        gpus.append(gpu_info)
                        except:
                            pass
        except:
            pass
        
        return gpus
    
    def _get_intel_gpus(self) -> List[GPUInfo]:
        """Get Intel GPU information."""
        gpus = []
        
        if self.system == "windows":
            gpus.extend(self._get_intel_windows_gpus())
        elif self.system == "linux":
            gpus.extend(self._get_intel_linux_gpus())
        elif self.system == "darwin":
            gpus.extend(self._get_intel_macos_gpus())
        
        return gpus
    
    def _get_intel_windows_gpus(self) -> List[GPUInfo]:
        """Get Intel GPU info on Windows."""
        gpus = []
        
        try:
            import wmi
            c = wmi.WMI()
            
            for gpu in c.Win32_VideoController():
                if 'Intel' in gpu.Name and ('HD' in gpu.Name or 'Iris' in gpu.Name or 'UHD' in gpu.Name):
                    gpu_info = GPUInfo(
                        model=gpu.Name,
                        vendor="Intel",
                        driver_version=gpu.DriverVersion
                    )
                    gpus.append(gpu_info)
                    
        except ImportError:
            pass
        
        return gpus
    
    def _get_intel_linux_gpus(self) -> List[GPUInfo]:
        """Get Intel GPU info on Linux."""
        gpus = []
        
        # Try reading from /sys/class/drm
        try:
            drm_path = '/sys/class/drm'
            if os.path.exists(drm_path):
                for card in os.listdir(drm_path):
                    if card.startswith('card') and os.path.isdir(f"{drm_path}/{card}"):
                        try:
                            with open(f"{drm_path}/{card}/device/vendor", 'r') as f:
                                vendor_id = f.read().strip()
                                if vendor_id == '0x8086':  # Intel vendor ID
                                    gpu_info = GPUInfo(
                                        model="Intel Integrated GPU",
                                        vendor="Intel"
                                    )
                                    gpus.append(gpu_info)
                        except:
                            pass
        except:
            pass
        
        return gpus
    
    def _get_intel_macos_gpus(self) -> List[GPUInfo]:
        """Get Intel GPU info on macOS."""
        gpus = []
        
        try:
            result = subprocess.run(['system_profiler', 'SPDisplaysDataType'], 
                                  capture_output=True, text=True)
            if result.returncode == 0:
                for line in result.stdout.split('\n'):
                    if 'Intel' in line and ('HD' in line or 'Iris' in line or 'UHD' in line):
                        model_match = re.search(r'Intel\s+([A-Za-z0-9\s]+)', line)
                        if model_match:
                            gpu_info = GPUInfo(
                                model=model_match.group(1).strip(),
                                vendor="Intel"
                            )
                            gpus.append(gpu_info)
        except Exception:
            pass
        
        return gpus
    
    def _get_gputil_gpus(self) -> List[GPUInfo]:
        """Get GPU info using GPUtil as fallback."""
        gpus = []
        
        try:
            gpus_list = GPUtil.getGPUs()
            for gpu in gpus_list:
                gpu_info = GPUInfo(
                    model=gpu.name,
                    vendor=self._extract_vendor_from_name(gpu.name),
                    vram_size=int(gpu.memoryTotal),
                    driver_version=None,
                    clock_speed=gpu.clock,
                    utilization=gpu.load * 100,
                    temperature=gpu.temperature
                )
                gpus.append(gpu_info)
        except Exception:
            pass
        
        return gpus
    
    def _extract_vendor_from_name(self, name: str) -> str:
        """Extract vendor from GPU name."""
        name_lower = name.lower()
        if 'nvidia' in name_lower or 'geforce' in name_lower or 'quadro' in name_lower or 'tesla' in name_lower:
            return "NVIDIA"
        elif 'amd' in name_lower or 'radeon' in name_lower or 'ati' in name_lower:
            return "AMD"
        elif 'intel' in name_lower:
            return "Intel"
        else:
            return "Unknown"
    
    def get_realtime_metrics(self) -> Dict:
        """Get real-time GPU metrics."""
        metrics = {}
        
        # Update existing GPU info with real-time data
        if NVML_AVAILABLE and NVML_INITIALIZED:
            try:
                device_count = pynvml.nvmlDeviceGetCount()
                gpu_metrics = []
                
                for i in range(device_count):
                    handle = pynvml.nvmlDeviceGetHandleByIndex(i)
                    
                    # Get utilization
                    try:
                        utilization = pynvml.nvmlDeviceGetUtilizationRates(handle)
                        gpu_util = utilization.gpu
                    except:
                        gpu_util = 0.0
                    
                    # Get temperature
                    try:
                        temp = pynvml.nvmlDeviceGetTemperature(handle, pynvml.NVML_TEMPERATURE_GPU)
                    except:
                        temp = None
                    
                    # Get memory usage
                    try:
                        memory_info = pynvml.nvmlDeviceGetMemoryInfo(handle)
                        memory_used = memory_info.used // (1024 * 1024)  # MB
                    except:
                        memory_used = None
                    
                    # Get power usage
                    try:
                        power = pynvml.nvmlDeviceGetPowerUsage(handle) / 1000.0  # mW to W
                    except:
                        power = None
                    
                    gpu_metrics.append({
                        'utilization': gpu_util,
                        'temperature': temp,
                        'memory_usage': memory_used,
                        'power_usage': power
                    })
                
                metrics['gpu_metrics'] = gpu_metrics
                
            except Exception:
                pass
        
        # Try GPUtil as fallback
        elif GPUTIL_AVAILABLE:
            try:
                gpus_list = GPUtil.getGPUs()
                gpu_metrics = []
                
                for gpu in gpus_list:
                    gpu_metrics.append({
                        'utilization': gpu.load * 100,
                        'temperature': gpu.temperature,
                        'memory_usage': int(gpu.memoryUsed),
                        'power_usage': None
                    })
                
                metrics['gpu_metrics'] = gpu_metrics
                
            except Exception:
                pass
        
        return metrics

__all__ = ['SSHClient', 'DeviceResult']

import concurrent.futures
from dataclasses import dataclass
from typing import List, Dict, Optional
from netmiko import ConnectHandler, NetmikoTimeoutException, NetmikoAuthenticationException


@dataclass
class DeviceResult:
    """设备采集结果"""
    ip: str
    success: bool
    config: str = ""
    error: str = ""


class SSHClient:
    """SSH 多线程客户端"""
    
    def __init__(self, username: str = "huawei", password: str = "Huawei@123",
                 timeout: int = 10, max_workers: int = 10):
        """
        初始化
        
        Args:
            username: SSH 用户名
            password: SSH 密码
            timeout: 连接超时时间（秒）
            max_workers: 最大并发线程数
        """
        self.username = username
        self.password = password
        self.timeout = timeout
        self.max_workers = max_workers
    
    def _get_config_from_device(self, ip: str) -> DeviceResult:
        """
        从单个设备采集配置
        
        Args:
            ip: 设备 IP
        
        Returns:
            DeviceResult: 采集结果
        """
        device = {
            "device_type": "huawei",
            "host": ip,
            "username": self.username,
            "password": self.password,
            "timeout": self.timeout,
        }
        
        result = DeviceResult(ip=ip, success=False)
        
        try:
            with ConnectHandler(**device) as conn:
                # 获取当前配置
                result.config = conn.send_command("display current-configuration")
                result.success = True
                
        except NetmikoTimeoutException:
            result.error = "连接超时"
        except NetmikoAuthenticationException:
            result.error = "认证失败（用户名或密码错误）"
        except Exception as e:
            result.error = f"未知错误: {str(e)}"
        
        return result
    
    def batch_collect(self, ip_list: List[str],
                     progress_callback=None) -> List[DeviceResult]:
        """
        批量采集多设备配置（多线程并发）
        
        Args:
            ip_list: IP 地址列表
            progress_callback: 进度回调函数 callback(current, total)
        
        Returns:
            List[DeviceResult]: 采集结果列表
        """
        results = []
        total = len(ip_list)
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            # 提交所有任务
            future_to_ip = {
                executor.submit(self._get_config_from_device, ip): ip
                for ip in ip_list
            }
            
            # 等待任务完成
            completed = 0
            for future in concurrent.futures.as_completed(future_to_ip):
                result = future.result()
                results.append(result)
                
                completed += 1
                if progress_callback:
                    progress_callback(completed, total)
        
        return results


if __name__ == "__main__":
    # 单元测试
    client = SSHClient()
    
    # 测试单设备
    print("测试单设备采集...")
    result = client._get_config_from_device("192.168.1.1")
    print(f"IP: {result.ip}, 成功: {result.success}")
    print(f"配置长度: {len(result.config)}")
    print(f"错误: {result.error}\n")
    
    # 测试多设备
    print("测试批量采集...")
    ips = ["192.168.1.1", "192.168.1.2", "192.168.1.3"]
    
    def progress(current, total):
        print(f"进度: {current}/{total} ({current/total*100:.1f}%)")
    
    results = client.batch_collect(ips, progress_callback=progress)
    
    for r in results:
        print(f"{r.ip}: {'成功' if r.success else r.error}")

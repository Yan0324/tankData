"""
网络管理器实现
实现INetworkManager接口，提供网络连接管理功能
MicroPython兼容版本 - 移除类型注解
"""

import time
from core.interfaces import INetworkManager


class NetworkManager(INetworkManager):
    """网络管理器实现"""
    
    def __init__(self):
        self._connected = False
        self._network_config = {}
        self._wlan = None
    
    def setup_network(self, config):
        """设置网络连接"""
        try:
            # 导入MicroPython的网络模块
            import network
            
            self._network_config = config.copy()
            self._wlan = network.WLAN(network.STA_IF)
            self._wlan.active(True)
            
            # 关键修正：先断开现有连接，再设置静态IP
            if self._wlan.isconnected():
                self._wlan.disconnect()
                time.sleep(1)
            
            # 设置静态IP（必须在连接前设置）
            if all(key in config for key in ['ip', 'netmask', 'gateway', 'dns']):
                self._wlan.ifconfig((config['ip'], config['netmask'], 
                                   config['gateway'], config['dns']))
            
            print(f'尝试连接WiFi: {config.get("ssid", "未知")}')
            
            # 连接WiFi
            self._wlan.connect(config.get('ssid', ''), config.get('password', ''))
            
            # 等待连接，增加超时时间
            max_wait = 30
            while max_wait > 0:
                if self._wlan.isconnected():
                    break
                max_wait -= 1
                time.sleep(1)
                print('.', end='')
            
            print()  # 换行
            
            if self._wlan.isconnected():
                current_ip = self._wlan.ifconfig()[0]
                print(f'WiFi连接成功! IP: {current_ip}')
                
                # 验证IP是否设置正确
                expected_ip = config.get('ip', '')
                if expected_ip and current_ip == expected_ip:
                    print('✅ 静态IP设置成功')
                else:
                    print(f'⚠️  静态IP设置失败，当前IP: {current_ip}')
                
                self._connected = True
                return True
            else:
                print('❌ WiFi连接失败!')
                self._connected = False
                return False
                
        except Exception as e:
            print(f"网络设置失败: {e}")
            self._connected = False
            return False
    
    def get_network_status(self):
        """获取网络状态"""
        try:
            if not self._wlan:
                return {
                    'connected': False,
                    'ip': '',
                    'ssid': '',
                    'error': '网络未初始化'
                }
            
            ifconfig = self._wlan.ifconfig()
            return {
                'connected': self._wlan.isconnected(),
                'ip': ifconfig[0] if ifconfig else '',
                'netmask': ifconfig[1] if len(ifconfig) > 1 else '',
                'gateway': ifconfig[2] if len(ifconfig) > 2 else '',
                'dns': ifconfig[3] if len(ifconfig) > 3 else '',
                'ssid': self._wlan.config('essid') if self._wlan.isconnected() else '',
                'signal_strength': self._wlan.status('rssi') if self._wlan.isconnected() else 0
            }
        except Exception as e:
            return {
                'connected': False,
                'ip': '',
                'ssid': '',
                'error': str(e)
            }
    
    def setup_network_with_fallback(self, config):
        """设置网络连接，带备用方案"""
        # 首先尝试使用静态IP
        if self.setup_network(config):
            return True
        
        # 备用方案：使用动态IP
        print("静态IP连接失败，尝试使用动态IP...")
        try:
            import network
            
            self._wlan = network.WLAN(network.STA_IF)
            self._wlan.active(True)
            self._wlan.connect(config.get('ssid', ''), config.get('password', ''))
            
            max_wait = 20
            while max_wait > 0 and not self._wlan.isconnected():
                max_wait -= 1
                time.sleep(1)
            
            if self._wlan.isconnected():
                current_ip = self._wlan.ifconfig()[0]
                print(f'动态IP连接成功: {current_ip}')
                # 更新配置中的IP为实际获取的IP
                config['ip'] = current_ip
                self._connected = True
                return True
            else:
                print("网络连接完全失败")
                self._connected = False
                return False
                
        except Exception as e:
            print(f"动态IP连接失败: {e}")
            self._connected = False
            return False

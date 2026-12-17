"""
Modbus工厂实现
实现抽象工厂模式，创建各种Modbus组件
MicroPython兼容版本 - 无ABC依赖
包含网络管理器，避免单独导入问题
"""

import time
from .interfaces import IModbusFactory, IModbusClient, IModbusServer, IDataProcessor


class NetworkManager:
    """网络管理器 - 整合到工厂中避免导入问题"""
    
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


class ModbusFactory(IModbusFactory):
    """Modbus工厂实现类 - 包含网络管理器"""
    
    def __init__(self):
        self._client_registry = {}
        self._server_registry = {}
        self._processor_registry = {}
        self.network_manager = NetworkManager()  # 直接在工厂中创建网络管理器
        self._initialize_registry()
    
    def _initialize_registry(self):
        """延迟初始化注册表"""
        # 延迟导入以避免循环依赖
        try:
            from modbus.tcp.client import ModbusTCPClient
            from modbus.tcp.server import ModbusTCPServer
            from modbus.rtu.client import ModbusRTUClient
            from data.processors import (
                Float32DataProcessor, 
                Int16DataProcessor,
                Uint16DataProcessor,
                Uint32DataProcessor,
                Int32DataProcessor,
                Float64DataProcessor,
                BoolDataProcessor,
                DefaultDataProcessor
            )
            
            self._client_registry.update({
                'tcp': ModbusTCPClient,
                'rtu': ModbusRTUClient
            })
            
            self._server_registry.update({
                'tcp': ModbusTCPServer
            })
            
            self._processor_registry.update({
                'float32': Float32DataProcessor,
                'int16': Int16DataProcessor,
                'uint16': Uint16DataProcessor,
                'uint32': Uint32DataProcessor,
                'int32': Int32DataProcessor,
                'float64': Float64DataProcessor,
                'bool': BoolDataProcessor,
                'default': DefaultDataProcessor
            })
        except ImportError as e:
            print(f"初始化注册表时出错: {e}")
    
    def create_client(self, protocol_type, **kwargs):
        """创建Modbus客户端"""
        client_class = self._client_registry.get(protocol_type.lower())
        if not client_class:
            raise ValueError(f"不支持的Modbus客户端协议: {protocol_type}")
        
        return client_class(**kwargs)
    
    def create_server(self, protocol_type, **kwargs):
        """创建Modbus服务器"""
        server_class = self._server_registry.get(protocol_type.lower())
        if not server_class:
            raise ValueError(f"不支持的Modbus服务器协议: {protocol_type}")
        
        return server_class(**kwargs)
    
    def create_data_processor(self, processor_type, **kwargs):
        """创建数据处理器"""
        # 确保注册表已初始化
        if not self._processor_registry:
            self._initialize_registry()
        
        processor_class = self._processor_registry.get(processor_type.lower())
        if not processor_class:
            raise ValueError(f"不支持的数据处理器类型: {processor_type}")
        
        # 确保processor_class是可调用的类，而不是其他东西
        if not callable(processor_class):
            raise TypeError(f"数据处理器类型 {processor_type} 不是可调用的类: {type(processor_class)}")
        
        # 创建处理器实例
        try:
            processor_instance = processor_class(**kwargs)
            
            # 验证处理器实例有必需的方法
            required_methods = ['process_sensor_data', 'validate_data']
            for method_name in required_methods:
                if not hasattr(processor_instance, method_name):
                    raise TypeError(f"数据处理器实例缺少必需的方法: {method_name}")
                if not callable(getattr(processor_instance, method_name)):
                    raise TypeError(f"数据处理器实例的方法 {method_name} 不可调用")
            
            # 额外检查：确保processor_instance不是字典
            if isinstance(processor_instance, dict):
                raise TypeError(f"数据处理器实例是字典而不是对象: {type(processor_instance)}")
            
            # 检查是否是Float32DataProcessor实例（或其他正确的类型）
            from data.processors import Float32DataProcessor
            if processor_type == 'float32' and not isinstance(processor_instance, Float32DataProcessor):
                raise TypeError(f"float32处理器不是Float32DataProcessor实例: {type(processor_instance)}")
            
            return processor_instance
        except Exception as e:
            raise ValueError(f"创建数据处理器实例失败: {e}")
    
    def register_client(self, protocol_type, client_class):
        """注册自定义客户端类型"""
        if not issubclass(client_class, IModbusClient):
            raise TypeError("客户端类必须实现IModbusClient接口")
        self._client_registry[protocol_type.lower()] = client_class
    
    def register_server(self, protocol_type, server_class):
        """注册自定义服务器类型"""
        if not issubclass(server_class, IModbusServer):
            raise TypeError("服务器类必须实现IModbusServer接口")
        self._server_registry[protocol_type.lower()] = server_class
    
    def register_processor(self, processor_type, processor_class):
        """注册自定义数据处理器类型"""
        if not issubclass(processor_class, IDataProcessor):
            raise TypeError("数据处理器类必须实现IDataProcessor接口")
        self._processor_registry[processor_type.lower()] = processor_class

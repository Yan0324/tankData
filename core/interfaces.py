"""
Modbus通信接口定义
定义接口类，确保代码的可扩展性和维护性
MicroPython兼容版本 - 无ABC依赖
"""


class IModbusProtocol:
    """Modbus协议接口类"""
    
    def connect(self):
        """连接设备"""
        raise NotImplementedError("子类必须实现connect方法")
    
    def disconnect(self):
        """断开连接"""
        raise NotImplementedError("子类必须实现disconnect方法")
    
    def is_connected(self):
        """检查连接状态"""
        raise NotImplementedError("子类必须实现is_connected方法")


class IModbusClient(IModbusProtocol):
    """Modbus客户端接口 - 支持所有常用功能码"""
    
    def read_coils(self, slave_addr, start_addr, num_coils):
        """读取线圈（功能码01）"""
        raise NotImplementedError("子类必须实现read_coils方法")
    
    def read_discrete_inputs(self, slave_addr, start_addr, num_inputs):
        """读取离散输入（功能码02）"""
        raise NotImplementedError("子类必须实现read_discrete_inputs方法")
    
    def read_holding_registers(self, slave_addr, start_addr, num_registers):
        """读取保持寄存器（功能码03）"""
        raise NotImplementedError("子类必须实现read_holding_registers方法")
    
    def read_input_registers(self, slave_addr, start_addr, num_registers):
        """读取输入寄存器（功能码04）"""
        raise NotImplementedError("子类必须实现read_input_registers方法")
    
    def write_single_coil(self, slave_addr, coil_addr, value):
        """写入单个线圈（功能码05）"""
        raise NotImplementedError("子类必须实现write_single_coil方法")
    
    def write_single_register(self, slave_addr, register_addr, value):
        """写入单个寄存器（功能码06）"""
        raise NotImplementedError("子类必须实现write_single_register方法")
    
    def write_multiple_coils(self, slave_addr, start_addr, values):
        """写入多个线圈（功能码15）"""
        raise NotImplementedError("子类必须实现write_multiple_coils方法")
    
    def write_multiple_registers(self, slave_addr, start_addr, values):
        """写入多个寄存器（功能码16）"""
        raise NotImplementedError("子类必须实现write_multiple_registers方法")
    
    def read_write_multiple_registers(self, slave_addr, read_addr, read_count, write_addr, write_values):
        """读写多个寄存器（功能码23）"""
        raise NotImplementedError("子类必须实现read_write_multiple_registers方法")


class IModbusServer(IModbusProtocol):
    """Modbus服务器接口"""
    
    def start(self):
        """启动服务器"""
        raise NotImplementedError("子类必须实现start方法")
    
    def stop(self):
        """停止服务器"""
        raise NotImplementedError("子类必须实现stop方法")
    
    def process_requests(self):
        """处理请求"""
        raise NotImplementedError("子类必须实现process_requests方法")
    
    def register_callback(self, address, count, callback):
        """注册回调函数"""
        raise NotImplementedError("子类必须实现register_callback方法")
    
    def register_holding_registers(self, address, count):
        """装饰器函数，注册保持寄存器回调"""
        raise NotImplementedError("子类必须实现register_holding_registers方法")


class IDataProcessor:
    """数据处理接口"""
    
    def process_sensor_data(self, raw_data):
        """处理传感器数据"""
        raise NotImplementedError("子类必须实现process_sensor_data方法")
    
    def validate_data(self, data):
        """验证数据有效性"""
        raise NotImplementedError("子类必须实现validate_data方法")


class INetworkManager:
    """网络管理接口"""
    
    def setup_network(self, config):
        """设置网络连接"""
        raise NotImplementedError("子类必须实现setup_network方法")
    
    def get_network_status(self):
        """获取网络状态"""
        raise NotImplementedError("子类必须实现get_network_status方法")


class IModbusFactory:
    """Modbus工厂接口"""
    
    def create_client(self, protocol_type, **kwargs):
        """创建Modbus客户端"""
        raise NotImplementedError("子类必须实现create_client方法")
    
    def create_server(self, protocol_type, **kwargs):
        """创建Modbus服务器"""
        raise NotImplementedError("子类必须实现create_server方法")
    
    def create_data_processor(self, processor_type):
        """创建数据处理器"""
        raise NotImplementedError("子类必须实现create_data_processor方法")

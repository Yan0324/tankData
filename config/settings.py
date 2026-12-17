"""
配置管理模块
集中管理所有配置参数
MicroPython兼容版本 - 移除类型注解
支持多传感器配置
"""

class AppConfig:
    """应用程序配置"""
    
    # 网络配置
    ESP_IP = '70.70.70.112'
    ESP_NETMASK = '255.255.255.0'  # 改为/24网络
    ESP_GATEWAY = '70.70.70.1'  # 网关应在同一网段
    ESP_DNS = '114.114.114.114'  # 保持不变
#     ESP_IP = '192.168.2.112'
#     ESP_NETMASK = '255.255.254.0'
#     ESP_GATEWAY = '192.168.3.254'
#     ESP_DNS = '114.114.114.114'
    WIFI_SSID = 'QT'  # 请修改为实际值
    WIFI_PASSWORD = 'QT7777in'  # 请修改为实际值
    
    # Modbus TCP配置
    MODBUS_TCP_PORT = 502
    SLAVE_ID = 1
    
    # Modbus RTU配置 - 连接传感器
    MODBUS_RTU_UART = 2
    MODBUS_RTU_BAUDRATE = 9600
    MODBUS_RTU_PARITY = None
    MODBUS_RTU_STOPBITS = 1
    
    # 传感器配置数组 - 支持多个传感器和多个数据点
    SENSORS = [
        # 示例1：雷达物位计 - 单个浮点数值（保持寄存器）
        {
            'id': 1,
            'name': 'radar_level',
            'description': '雷达物位计',
            'slave_addr': 0x01,           # 从站地址
            'function_code': 3,           # 功能码: 1=读线圈, 2=读离散输入, 3=读保持寄存器, 4=读输入寄存器
            'register_addr': 0x0000,      # 寄存器/线圈起始地址
            'num_registers': 2,           # 读取寄存器/线圈数量
            'data_points': [              # 数据点配置数组
                {
                    'name': 'level',      # 数据点名称
                    'data_type': 'float32',  # 数据类型
                    'word_order': 'ABCD',    # 字序改为ABCD（大端）
                    'scale_factor': 1000,    # 缩放因子
                    'offset': 4.20,           # 偏移量：计算 (4.2 - raw_value) * 1000
                    'unit': 'mm',           # 单位
                    'min_value': 0.0,       # 最小值
                    'max_value': 10000.0,   # 最大值
                    'register_offset': 0,   # 寄存器偏移（从起始地址开始）
                    'num_registers': 2,     # 该数据点需要的寄存器数量
                    'tcp_offset': 0         # TCP寄存器偏移
                }
            ],
            'tcp_base_addr': 0,           # TCP寄存器起始地址
            'enabled': True               # 是否启用
        },
        # 示例2：雷达液位计 - 单个浮点数值（保持寄存器）
        {
            'id': 2,
            'name': 'radar_level_2',
            'description': '雷达液位计2',
            'slave_addr': 0x02,           # 从站地址
            'function_code': 3,           # 功能码: 1=读线圈, 2=读离散输入, 3=读保持寄存器, 4=读输入寄存器
            'register_addr': 0x0000,      # 寄存器/线圈起始地址
            'num_registers': 2,           # 读取寄存器/线圈数量
            'data_points': [              # 数据点配置数组
                {
                    'name': 'level',      # 数据点名称
                    'data_type': 'float32',  # 数据类型
                    'word_order': 'ABCD',    # 字序改为ABCD
                    'scale_factor': 1000,    # 缩放因子
                    'offset': 4.019,           # 偏移量：计算 (4.0 - raw_value) * 1000
                    'unit': 'mm',           # 单位
                    'min_value': 0.0,       # 最小值
                    'max_value': 10000.0,   # 最大值
                    'register_offset': 0,   # 寄存器偏移（从起始地址开始）
                    'num_registers': 2,     # 该数据点需要的寄存器数量
                    'tcp_offset': 0         # TCP寄存器偏移
                }
            ],
            'tcp_base_addr': 2,           # TCP寄存器起始地址改为2（0-1被第一个传感器占用）
            'enabled': True               # 是否启用
        },
        # 第三个雷达物位计（现场设备，从站地址 0x03）
        # 协议依据《物位计RS485通讯协议20250214》：9600 8N1、功能码03、
        # 主变量 0x0000 = 距离(float, 大端, 2个寄存器)，从机地址范围 1-247。
        # 配置与上面两台雷达一致，只有 offset 是 3 号罐的安装高度。
        {
            'id': 7,                      # id 只需唯一：3-6 已被下面禁用的示例占用
            'name': 'radar_level_3',
            'description': '雷达物位计3',
            'slave_addr': 0x03,           # 从站地址
            'function_code': 3,           # 功能码: 3=读保持寄存器
            'register_addr': 0x0000,      # 距离寄存器
            'num_registers': 2,           # float 占 2 个寄存器
            'data_points': [
                {
                    'name': 'level',
                    'data_type': 'float32',
                    'word_order': 'ABCD',    # 大端
                    'scale_factor': 1000,
                    'offset': 4.398,         # 3号罐安装高度：液位(mm)=(4.398-距离)*1000
                    'unit': 'mm',
                    'min_value': 0.0,
                    'max_value': 10000.0,
                    'register_offset': 0,
                    'num_registers': 2,
                    'tcp_offset': 0
                }
            ],
            'tcp_base_addr': 4,           # TCP寄存器起始地址4（0-1、2-3 已被前两台占用）
            'enabled': True               # 是否启用
        },
        # 示例3：温湿度传感器 - 两个16位整数值（输入寄存器）
        {
            'id': 3,
            'name': 'temp_humidity',
            'description': '温湿度传感器',
            'slave_addr': 0x03,           # 注意：0x03 已被第三台雷达占用，启用本示例前请先改从站地址
            'function_code': 3,           # 功能码4：读取输入寄存器
            'register_addr': 0x0000,
            'num_registers': 2,           # 一次读取2个寄存器（温度和湿度）
            'data_points': [
                {
                    'name': 'temperature',
                    'data_type': 'int16',     # 16位有符号整数
                    'scale_factor': 10,       # 实际值 = 原始值 / 10
                    'unit': '°C',
                    'min_value': -40.0,
                    'max_value': 85.0,
                    'register_offset': 0,     # 从第0个寄存器开始
                    'num_registers': 1,       # 需要1个寄存器
                    'tcp_offset': 0
                },
                {
                    'name': 'humidity',
                    'data_type': 'uint16',    # 16位无符号整数
                    'scale_factor': 10,       # 实际值 = 原始值 / 10
                    'unit': '%RH',
                    'min_value': 0.0,
                    'max_value': 100.0,
                    'register_offset': 1,     # 从第1个寄存器开始
                    'num_registers': 1,       # 需要1个寄存器
                    'tcp_offset': 2           # TCP寄存器偏移2（为温度留出空间）
                }
            ],
            'tcp_base_addr': 6,           # 每个传感器占用多个TCP寄存器，从6开始（4-5被第三台雷达占用）
            'enabled': False              # 暂时禁用
        },
        # 示例4：数字量输入传感器 - 读离散输入（功能码02）
        {
            'id': 4,
            'name': 'digital_inputs',
            'description': '数字量输入传感器',
            'slave_addr': 0x04,
            'function_code': 2,           # 功能码2：读离散输入
            'register_addr': 0x0000,      # 离散输入起始地址
            'num_registers': 8,           # 读取8个离散输入（1个字节）
            'data_points': [
                {
                    'name': 'input1',
                    'data_type': 'bool',      # 布尔类型（线圈/离散输入）
                    'scale_factor': 1,
                    'unit': '',
                    'min_value': 0,
                    'max_value': 1,
                    'register_offset': 0,     # 第0位
                    'num_registers': 1,       # 1位
                    'tcp_offset': 0
                },
                {
                    'name': 'input2',
                    'data_type': 'bool',
                    'scale_factor': 1,
                    'unit': '',
                    'min_value': 0,
                    'max_value': 1,
                    'register_offset': 1,     # 第1位
                    'num_registers': 1,
                    'tcp_offset': 1
                },
                {
                    'name': 'input3',
                    'data_type': 'bool',
                    'scale_factor': 1,
                    'unit': '',
                    'min_value': 0,
                    'max_value': 1,
                    'register_offset': 2,     # 第2位
                    'num_registers': 1,
                    'tcp_offset': 2
                },
                {
                    'name': 'input4',
                    'data_type': 'bool',
                    'scale_factor': 1,
                    'unit': '',
                    'min_value': 0,
                    'max_value': 1,
                    'register_offset': 3,     # 第3位
                    'num_registers': 1,
                    'tcp_offset': 3
                }
            ],
            'tcp_base_addr': 8,           # 从8开始（6-7被温湿度传感器占用）
            'enabled': False
        },
        # 示例5：多参数传感器 - 混合数据类型
        {
            'id': 5,
            'name': 'multi_param',
            'description': '多参数传感器',
            'slave_addr': 0x05,
            'function_code': 3,
            'register_addr': 0x0010,
            'num_registers': 6,           # 一次读取6个寄存器
            'data_points': [
                {
                    'name': 'pressure',
                    'data_type': 'float32',
                    'word_order': 'ABCD',
                    'scale_factor': 1000,
                    'unit': 'kPa',
                    'min_value': 0.0,
                    'max_value': 1000.0,
                    'register_offset': 0,
                    'num_registers': 2,
                    'tcp_offset': 0
                },
                {
                    'name': 'flow_rate',
                    'data_type': 'uint32',
                    'word_order': 'ABCD',
                    'scale_factor': 1,
                    'unit': 'L/min',
                    'min_value': 0,
                    'max_value': 10000,
                    'register_offset': 2,
                    'num_registers': 2,
                    'tcp_offset': 2
                },
                {
                    'name': 'status',
                    'data_type': 'uint16',
                    'scale_factor': 1,
                    'unit': '',
                    'min_value': 0,
                    'max_value': 65535,
                    'register_offset': 4,
                    'num_registers': 1,
                    'tcp_offset': 4
                },
                {
                    'name': 'alarm',
                    'data_type': 'uint16',
                    'scale_factor': 1,
                    'unit': '',
                    'min_value': 0,
                    'max_value': 65535,
                    'register_offset': 5,
                    'num_registers': 1,
                    'tcp_offset': 5
                }
            ],
            'tcp_base_addr': 10,          # 从10开始（6-9被数字量输入传感器占用）
            'enabled': False
        },
        # 示例6：继电器状态 - 读线圈（功能码01）
        {
            'id': 6,
            'name': 'relay_status',
            'description': '继电器状态',
            'slave_addr': 0x06,
            'function_code': 1,           # 功能码1：读线圈
            'register_addr': 0x0000,      # 线圈起始地址
            'num_registers': 4,           # 读取4个线圈
            'data_points': [
                {
                    'name': 'relay1',
                    'data_type': 'bool',      # 布尔类型
                    'scale_factor': 1,
                    'unit': '',
                    'min_value': 0,
                    'max_value': 1,
                    'register_offset': 0,     # 第0个线圈
                    'num_registers': 1,
                    'tcp_offset': 0
                },
                {
                    'name': 'relay2',
                    'data_type': 'bool',
                    'scale_factor': 1,
                    'unit': '',
                    'min_value': 0,
                    'max_value': 1,
                    'register_offset': 1,     # 第1个线圈
                    'num_registers': 1,
                    'tcp_offset': 1
                },
                {
                    'name': 'relay3',
                    'data_type': 'bool',
                    'scale_factor': 1,
                    'unit': '',
                    'min_value': 0,
                    'max_value': 1,
                    'register_offset': 2,     # 第2个线圈
                    'num_registers': 1,
                    'tcp_offset': 2
                },
                {
                    'name': 'relay4',
                    'data_type': 'bool',
                    'scale_factor': 1,
                    'unit': '',
                    'min_value': 0,
                    'max_value': 1,
                    'register_offset': 3,     # 第3个线圈
                    'num_registers': 1,
                    'tcp_offset': 3
                }
            ],
            'tcp_base_addr': 14,          # 从14开始（10-13被多参数传感器占用）
            'enabled': False
        }
    ]
    
    # 每个传感器在TCP服务器中占用的寄存器数量
    REGISTERS_PER_SENSOR = 2  # [数据低16位, 数据高16位] - 不要timestamp/状态标志了
    
    # 数据读取配置
    READ_INTERVAL = 5  # 秒
    MAX_ERROR_COUNT = 3
    
    @classmethod
    def get_network_config(cls):
        """获取网络配置"""
        return {
            'ip': cls.ESP_IP,
            'netmask': cls.ESP_NETMASK,
            'gateway': cls.ESP_GATEWAY,
            'dns': cls.ESP_DNS,
            'ssid': cls.WIFI_SSID,
            'password': cls.WIFI_PASSWORD
        }
    
    @classmethod
    def get_modbus_tcp_config(cls):
        """获取Modbus TCP配置"""
        return {
            'slave_id': cls.SLAVE_ID,
            'host': cls.ESP_IP,
            'port': cls.MODBUS_TCP_PORT
        }
    
    @classmethod
    def get_modbus_rtu_config(cls):
        """获取Modbus RTU配置"""
        return {
            'uart_num': cls.MODBUS_RTU_UART,
            'baudrate': cls.MODBUS_RTU_BAUDRATE,
            'parity': cls.MODBUS_RTU_PARITY,
            'stopbits': cls.MODBUS_RTU_STOPBITS
        }
    
    @classmethod
    def get_enabled_sensors(cls):
        """获取所有启用的传感器配置"""
        return [sensor for sensor in cls.SENSORS if sensor.get('enabled', True)]
    
    @classmethod
    def get_sensor_by_id(cls, sensor_id):
        """根据ID获取传感器配置"""
        for sensor in cls.SENSORS:
            if sensor['id'] == sensor_id:
                return sensor
        return None
    
    @classmethod
    def get_total_registers_needed(cls):
        """计算需要的总寄存器数量"""
        enabled_sensors = cls.get_enabled_sensors()
        return len(enabled_sensors) * cls.REGISTERS_PER_SENSOR
    
    @classmethod
    def validate_sensor_config(cls):
        """验证传感器配置"""
        errors = []
        used_addresses = set()
        
        for sensor in cls.SENSORS:
            if not sensor.get('enabled', True):
                continue
                
            # 检查TCP地址冲突
            tcp_addr = sensor.get('tcp_base_addr', 0)
            for i in range(cls.REGISTERS_PER_SENSOR):
                addr = tcp_addr + i
                if addr in used_addresses:
                    errors.append(f"传感器 {sensor['name']} TCP地址冲突: {addr}")
                used_addresses.add(addr)
            
            # 检查数据点配置
            if 'data_points' not in sensor:
                errors.append(f"传感器 {sensor['name']} 缺少data_points配置")
                continue
            
            # 验证每个数据点
            for data_point in sensor['data_points']:
                data_type = data_point.get('data_type', 'default')
                num_registers = data_point.get('num_registers', 1)
                
                # 检查数据类型和寄存器数量匹配
                if data_type == 'float32' and num_registers != 2:
                    errors.append(f"传感器 {sensor['name']} 数据点 {data_point['name']}: float32类型需要2个寄存器，当前配置: {num_registers}")
                elif data_type == 'float64' and num_registers != 4:
                    errors.append(f"传感器 {sensor['name']} 数据点 {data_point['name']}: float64类型需要4个寄存器，当前配置: {num_registers}")
                elif data_type in ['uint32', 'int32'] and num_registers != 2:
                    errors.append(f"传感器 {sensor['name']} 数据点 {data_point['name']}: {data_type}类型需要2个寄存器，当前配置: {num_registers}")
                elif data_type in ['uint16', 'int16', 'bool'] and num_registers != 1:
                    errors.append(f"传感器 {sensor['name']} 数据点 {data_point['name']}: {data_type}类型需要1个寄存器，当前配置: {num_registers}")
            
            # 检查功能码是否支持
            function_code = sensor.get('function_code', 3)
            if function_code not in [1, 2, 3, 4]:
                errors.append(f"传感器 {sensor['name']} 不支持的功能码: {function_code}")
        
        return errors

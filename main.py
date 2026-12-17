"""
Modbus RTU转TCP网关主程序
基于工厂抽象类OO架构重构
支持多传感器配置（可配置1个或多个传感器）
"""

import time
import _thread
from core.factory import ModbusFactory
from config.settings import AppConfig
from utils.logger import info, success, failure, connection, data, network, sensor, modbus, error, warning


class ModbusGateway:
    """Modbus网关主类 - 支持多传感器配置"""
    
    def __init__(self):
        self.factory = ModbusFactory()
        self.network_manager = self.factory.network_manager
        self.rtu_client = None
        self.tcp_server = None
        self.data_processors = {}  # 传感器ID -> 数据处理器
        
        # 获取启用的传感器配置
        self.sensors_config = AppConfig.get_enabled_sensors()
        
        # 动态初始化寄存器
        total_registers = AppConfig.get_total_registers_needed()
        self.holding_registers = [0] * total_registers
        
        # 添加锁来保护holding_registers的访问
        self.registers_lock = _thread.allocate_lock()
        
        # 传感器状态跟踪
        self.sensor_states = {}  # 传感器ID -> {error_count, last_read_time, last_value}
        self.running = False
        
        # 初始化传感器状态
        for sensor_config in self.sensors_config:
            self.sensor_states[sensor_config['id']] = {
                'error_count': 0,
                'last_read_time': 0,
                'last_value': None,
                'last_valid_value': None
            }
    
    def initialize(self):
        """初始化网关"""
        info("=== 多传感器Modbus RTU转TCP网关启动 ===")
        info(f"配置了 {len(self.sensors_config)} 个传感器")
        
        # 验证配置
        config_errors = AppConfig.validate_sensor_config()
        if config_errors:
            for err in config_errors:
                error(err)
            return False
        
        # 1. 初始化网络
        if not self._setup_network():
            return False
        
        # 2. 初始化Modbus RTU客户端
        if not self._setup_modbus_rtu():
            return False
        
        # 3. 初始化Modbus TCP服务器
        if not self._setup_modbus_tcp():
            return False
        
        # 4. 初始化数据处理器
        self._setup_data_processors()
        
        # 5. 注册保持寄存器回调
        self._register_callbacks()
        
        info("等待EMS系统连接...")
        return True
    
    def _setup_data_processors(self):
        """为每个传感器的每个数据点初始化数据处理器"""
        for sensor_config in self.sensors_config:
            sensor_id = sensor_config['id']
            self.data_processors[sensor_id] = {}
            
            if 'data_points' not in sensor_config or len(sensor_config['data_points']) == 0:
                error(f"传感器 {sensor_config['name']} 没有配置数据点")
                continue
            
            for data_point in sensor_config['data_points']:
                data_point_name = data_point['name']
                processor_type = data_point.get('data_type', 'default')
                scale_factor = data_point.get('scale_factor', 1)
                word_order = data_point.get('word_order', 'ABCD')
                offset = data_point.get('offset', 0.0)  # 获取偏移量，默认为0.0
                
                try:
                    if processor_type == 'float32':
                        processor = self.factory.create_data_processor(
                            processor_type, 
                            scale_factor=scale_factor,
                            word_order=word_order,
                            offset=offset  # 传递偏移量参数
                        )
                    elif processor_type == 'uint16':
                        # uint16处理器使用byte_order参数
                        byte_order = 'big' if word_order in ['ABCD', 'BADC', 'BACD'] else 'little'
                        processor = self.factory.create_data_processor(
                            processor_type, 
                            scale_factor=scale_factor,
                            byte_order=byte_order
                        )
                    else:
                        processor = self.factory.create_data_processor(processor_type)
                    
                    self.data_processors[sensor_id][data_point_name] = processor
                    
                    # 调试：打印处理器类型和偏移量
                    info(f"传感器 {sensor_config['name']}.{data_point_name} 初始化: 类型={processor_type}, 字序={word_order}, 缩放={scale_factor}, 偏移={offset}, 处理器类型={type(processor)}")
                    
                    # 检查处理器是否有必需的方法
                    if not hasattr(processor, 'validate_data'):
                        error(f"警告: 处理器缺少validate_data方法: {type(processor)}")
                    elif not callable(getattr(processor, 'validate_data')):
                        error(f"警告: 处理器的validate_data不可调用: {type(getattr(processor, 'validate_data'))}")
                    
                except Exception as e:
                    error(f"初始化数据处理器失败: {sensor_config['name']}.{data_point_name}, 错误: {e}")
    
    def _setup_network(self):
        """设置网络连接"""
        network_config = AppConfig.get_network_config()
        
        # 使用备用方案设置网络
        if not self.network_manager.setup_network_with_fallback(network_config):
            failure("网络初始化失败，程序退出")
            return False
        
        # 更新配置中的IP为实际获取的IP
        network_status = self.network_manager.get_network_status()
        if network_status['connected']:
            AppConfig.ESP_IP = network_status['ip']
            network(f"当前IP地址: {AppConfig.ESP_IP}")
        
        return True
    
    def _setup_modbus_rtu(self):
        """设置Modbus RTU客户端"""
        try:
            rtu_config = AppConfig.get_modbus_rtu_config()
            self.rtu_client = self.factory.create_client('rtu', **rtu_config)
            
            if not self.rtu_client.connect():
                failure("Modbus RTU客户端连接失败")
                return False
            
            success("Modbus RTU客户端初始化完成")
            return True
            
        except Exception as e:
            failure(f"Modbus RTU初始化失败: {e}")
            return False
    
    def _setup_modbus_tcp(self):
        """设置Modbus TCP服务器"""
        try:
            tcp_config = AppConfig.get_modbus_tcp_config()
            self.tcp_server = self.factory.create_server('tcp', **tcp_config)
            
            if not self.tcp_server.start():
                failure("Modbus TCP服务器启动失败")
                return False
            
            success(f"Modbus TCP服务器已启动，监听 {AppConfig.ESP_IP}:{AppConfig.MODBUS_TCP_PORT}")
            return True
            
        except Exception as e:
            failure(f"Modbus TCP服务器启动失败: {e}")
            return False
    
    def _register_callbacks(self):
        """注册回调函数"""
        if not self.tcp_server:
            error("TCP服务器未初始化，无法注册回调")
            return
        
        total_registers = len(self.holding_registers)
        @self.tcp_server.register_holding_registers(address=0, count=total_registers)
        def get_holding_registers(instance, address, count):
            # 使用锁保护寄存器访问
            with self.registers_lock:
                return self.holding_registers[address:address+count]
    
    def read_all_sensors(self):
        """读取所有传感器数据"""
        success_count = 0
        
        for sensor_config in self.sensors_config:
            sensor_id = sensor_config['id']
            sensor_state = self.sensor_states[sensor_id]
            
            # 检查读取间隔
            current_time = time.time()
            if current_time - sensor_state['last_read_time'] < AppConfig.READ_INTERVAL:
                continue
            
            # 读取单个传感器
            read_success = self._read_single_sensor(sensor_config)
            
            if read_success:
                sensor_state['error_count'] = 0
                success_count += 1
            else:
                sensor_state['error_count'] += 1
                warning(f"传感器 {sensor_config['name']} 读取失败 ({sensor_state['error_count']}/{AppConfig.MAX_ERROR_COUNT})")
            
            sensor_state['last_read_time'] = current_time
        
        return success_count
    
    def _read_single_sensor(self, sensor_config):
        """读取单个传感器数据 - 支持多个数据点"""
        if not self.rtu_client:
            error("RTU客户端未初始化")
            self._mark_sensor_invalid(sensor_config)
            return False
        
        try:
            # 根据功能码读取数据
            function_code = sensor_config.get('function_code', 3)
            raw_data = None
            
            if function_code == 1:  # 读线圈
                raw_data = self.rtu_client.read_coils(
                    sensor_config['slave_addr'],
                    sensor_config['register_addr'],
                    sensor_config['num_registers']
                )
            elif function_code == 2:  # 读离散输入
                raw_data = self.rtu_client.read_discrete_inputs(
                    sensor_config['slave_addr'],
                    sensor_config['register_addr'],
                    sensor_config['num_registers']
                )
            elif function_code == 3:  # 读保持寄存器
                raw_data = self.rtu_client.read_holding_registers(
                    sensor_config['slave_addr'],
                    sensor_config['register_addr'],
                    sensor_config['num_registers']
                )
            elif function_code == 4:  # 读输入寄存器
                raw_data = self.rtu_client.read_input_registers(
                    sensor_config['slave_addr'],
                    sensor_config['register_addr'],
                    sensor_config['num_registers']
                )
            else:
                error(f"传感器 {sensor_config['name']} 不支持的功能码: {function_code}")
                self._mark_sensor_invalid(sensor_config)
                return False
            
            if raw_data is None:
                # 标记为无效数据
                self._mark_sensor_invalid(sensor_config)
                return False
            
            # 处理每个数据点
            success_count = 0
            total_data_points = len(sensor_config.get('data_points', []))
            
            for data_point in sensor_config.get('data_points', []):
                data_point_name = data_point['name']
                
                # 获取对应的数据处理器
                if sensor_config['id'] in self.data_processors and data_point_name in self.data_processors[sensor_config['id']]:
                    processor = self.data_processors[sensor_config['id']][data_point_name]
                else:
                    error(f"传感器 {sensor_config['name']}.{data_point_name} 没有对应的数据处理器")
                    continue
                
                # 提取该数据点的原始数据
                register_offset = data_point.get('register_offset', 0)
                num_registers = data_point.get('num_registers', 1)
                
                if isinstance(raw_data, list) and len(raw_data) >= register_offset + num_registers:
                    data_point_raw_data = raw_data[register_offset:register_offset + num_registers]
                else:
                    data_point_raw_data = raw_data
                
                # 处理数据
                processed_data = processor.process_sensor_data(data_point_raw_data)
                
                # 调试：检查processor类型
                if isinstance(processor, dict):
                    error(f"传感器 {sensor_config['name']}.{data_point_name} 的处理器是字典而不是对象: {type(processor)}")
                    # 尝试从字典获取处理器方法
                    if 'validate_data' in processor and callable(processor['validate_data']):
                        validate_func = processor['validate_data']
                    else:
                        error(f"字典处理器缺少validate_data方法")
                        continue
                else:
                    # 检查processor是否有validate_data属性
                    if not hasattr(processor, 'validate_data'):
                        error(f"处理器对象缺少validate_data属性: {type(processor)}")
                        continue
                    
                    # 直接调用processor.validate_data，避免中间变量
                    try:
                        if not processor.validate_data(processed_data):
                            error(f"传感器 {sensor_config['name']}.{data_point_name} 数据验证失败")
                            continue
                    except Exception as e:
                        error(f"数据验证时发生异常: {e}")
                        continue
                
                # 存储到TCP寄存器
                try:
                    self._store_sensor_data_point(sensor_config, data_point, processed_data)
                except Exception as e:
                    error(f"数据存储时发生异常: {e}")
                    continue
                
                # 记录日志
                try:
                    display_value = processed_data.get('display_value', processed_data.get('raw_value', 'N/A'))
                    unit = data_point.get('unit', '')
                    sensor(f"{sensor_config['name']}.{data_point_name}: {display_value} {unit}")
                except Exception as e:
                    error(f"记录日志时发生异常: {e}")
                    continue
                
                success_count += 1
            
            # 更新状态
            if success_count > 0:
                self.sensor_states[sensor_config['id']]['error_count'] = 0
                return True
            else:
                error(f"传感器 {sensor_config['name']} 所有数据点处理失败")
                self._mark_sensor_invalid(sensor_config)
                return False
            
        except Exception as e:
            error(f"传感器 {sensor_config['name']} 读取异常: {e}")
            self._mark_sensor_invalid(sensor_config)
            return False
    
    def _store_sensor_data_point(self, sensor_config, data_point, processed_data):
        """将单个数据点的数据存储到TCP寄存器"""
        tcp_base_addr = sensor_config['tcp_base_addr']
        tcp_offset = data_point.get('tcp_offset', 0)
        tcp_addr = tcp_base_addr + tcp_offset
        
        # 使用锁保护寄存器访问
        with self.registers_lock:
            # 根据数据类型存储数据
            data_type = data_point.get('data_type', 'default')
            
            # 优化：减少临时变量创建
            if data_type in ['float32', 'uint32', 'int32']:
                # 32位数据类型：需要2个寄存器
                if 'low_word' in processed_data and 'high_word' in processed_data:
                    self.holding_registers[tcp_addr] = processed_data['low_word']
                    self.holding_registers[tcp_addr + 1] = processed_data['high_word']
                elif 'processed_value' in processed_data:
                    # 直接计算，避免创建临时变量
                    value = processed_data['processed_value']
                    self.holding_registers[tcp_addr] = value & 0xFFFF
                    self.holding_registers[tcp_addr + 1] = (value >> 16) & 0xFFFF
            elif data_type in ['uint16', 'int16', 'bool']:
                # 16位数据类型：需要1个寄存器
                if 'low_word' in processed_data:
                    self.holding_registers[tcp_addr] = processed_data['low_word']
                elif 'processed_value' in processed_data:
                    self.holding_registers[tcp_addr] = processed_data['processed_value'] & 0xFFFF
            else:
                # 默认处理
                if 'processed_value' in processed_data:
                    value = processed_data['processed_value']
                    self.holding_registers[tcp_addr] = value & 0xFFFF
                    if tcp_addr + 1 < len(self.holding_registers):
                        self.holding_registers[tcp_addr + 1] = (value >> 16) & 0xFFFF
    
    def _mark_sensor_invalid(self, sensor_config):
        """标记传感器数据为无效

        注意：当前 TCP 寄存器布局是每个传感器连续 REGISTERS_PER_SENSOR(=2) 个寄存器，
        并没有独立的状态/有效位寄存器（见 AppConfig.REGISTERS_PER_SENSOR 注释）。
        因此不能再写 tcp_addr + 2：那会写到下一个传感器的数据区
        （例如地址0的传感器写2号寄存器，正好清掉第二个传感器的低字）。
        只有状态寄存器确实落在本传感器自己的地址块内时才清除，否则保持最后一次有效值。
        """
        tcp_base_addr = sensor_config['tcp_base_addr']
        block_end = tcp_base_addr + AppConfig.REGISTERS_PER_SENSOR
        sensor_state = self.sensor_states.get(sensor_config['id'])
        
        # 使用锁保护寄存器访问
        with self.registers_lock:
            # 遍历所有数据点，清除有效标志
            for data_point in sensor_config.get('data_points', []):
                tcp_offset = data_point.get('tcp_offset', 0)
                tcp_addr = tcp_base_addr + tcp_offset
                
                # 状态寄存器位置（如果将来布局里有的话）
                status_addr = tcp_addr + 2
                
                # 仅当状态寄存器属于本传感器自己的地址块时才操作，避免踩到别的传感器
                if tcp_base_addr <= status_addr < block_end and status_addr < len(self.holding_registers):
                    current_status = self.holding_registers[status_addr]
                    sensor_id = (current_status >> 8) & 0x3F
                    self.holding_registers[status_addr] = sensor_id << 8  # 只保留传感器ID，清除有效标志
                elif sensor_state is not None and sensor_state['error_count'] == 0:
                    # 没有状态寄存器可清除：保持最后有效值，只在故障首发时提示一次，避免刷屏
                    warning(f"传感器 {sensor_config['name']} 数据无效，保持最后一次有效值")
    
    def run(self):
        """运行网关主循环 - 使用多线程分离RTU读取和TCP处理"""
        if not self.initialize():
            return
        
        self.running = True
        
        # 启动TCP服务器处理线程 - 优化版本
        def tcp_server_thread():
            thread_id = _thread.get_ident() if hasattr(_thread, 'get_ident') else 'unknown'
            info(f"TCP服务器线程启动 (ID: {thread_id})")
            
            # 计数器，用于控制日志输出频率
            loop_count = 0
            
            while self.running:
                try:
                    if self.tcp_server:
                        # 更频繁地处理TCP请求，减少睡眠时间
                        self.tcp_server.process_requests()
                    else:
                        # TCP服务器未初始化，短暂等待
                        time.sleep(0.01)
                except Exception as e:
                    # 只记录重要错误，避免频繁输出
                    loop_count += 1
                    if loop_count % 100 == 0:  # 每100次循环输出一次错误
                        error(f"Modbus TCP处理异常 ({loop_count}): {e}")
                    # 短暂睡眠后继续
                    time.sleep(0.001)
                
                # 非常短暂的睡眠，提高响应性
                # 在MicroPython中，即使是很短的睡眠也能让出CPU
                time.sleep(0.001)
            
            info("TCP服务器线程停止")
        
        # 启动TCP服务器线程
        try:
            _thread.start_new_thread(tcp_server_thread, ())
            info("TCP服务器线程已启动")
        except Exception as e:
            error(f"启动TCP服务器线程失败: {e}")
            # 如果线程启动失败，回退到单线程模式
            warning("回退到单线程模式")
            return self._run_single_threaded()
        
        try:
            # 主线程负责传感器读取
            while self.running:
                # 读取所有传感器数据
                success_count = self.read_all_sensors()
                
                # 短暂睡眠，避免占用太多CPU
                time.sleep(0.1)
                
        except KeyboardInterrupt:
            info("程序被用户中断")
        except Exception as e:
            error("程序错误: %s" % str(e))
        finally:
            self.cleanup()
    
    def _run_single_threaded(self):
        """单线程运行模式（备用方案）"""
        info("使用单线程模式运行")
        self.running = True
        
        try:
            while self.running:
                # 读取所有传感器数据
                success_count = self.read_all_sensors()
                
                # 处理Modbus TCP请求
                if self.tcp_server:
                    try:
                        self.tcp_server.process_requests()
                    except Exception as e:
                        error("Modbus TCP处理异常: %s" % str(e))
                
                # 短暂睡眠
                time.sleep(0.05)
                
        except KeyboardInterrupt:
            info("程序被用户中断")
        except Exception as e:
            error("程序错误: %s" % str(e))
        finally:
            self.cleanup()
    
    def cleanup(self):
        """清理资源"""
        info("正在清理资源...")
        self.running = False
        
        # 给线程时间停止
        time.sleep(0.5)
        
        if self.rtu_client:
            try:
                self.rtu_client.disconnect()
                info("RTU客户端已断开连接")
            except Exception as e:
                error(f"断开RTU客户端连接时出错: {e}")
        
        if self.tcp_server:
            try:
                self.tcp_server.stop()
                info("TCP服务器已停止")
            except Exception as e:
                error(f"停止TCP服务器时出错: {e}")
        
        info("程序已退出")


def main():
    """主函数"""
    gateway = ModbusGateway()
    gateway.run()


# 程序入口
if __name__ == '__main__':
    main()

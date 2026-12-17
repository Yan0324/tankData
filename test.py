import network
import time
from machine import UART, Pin
import struct
import socket
import uModBusConst as Const

# ==================== Modbus TCP服务器类  test ====================
class ModbusTCPServer:
    def __init__(self, slave_id, host='0.0.0.0', port=502):
        self.slave_id = slave_id
        self.host = host
        self.port = port
        self.socket = None
        self.holding_registers = [0] * 100  # 100个保持寄存器
        self.callbacks = {}
        
    def register_holding_registers(self, address, count):
        """装饰器函数，注册保持寄存器回调"""
        def decorator(func):
            self.callbacks[(address, count)] = func
            return func
        return decorator
    
    def start(self):
        """启动Modbus TCP服务器"""
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.socket.bind((self.host, self.port))
        self.socket.listen(5)
        print(f"Modbus TCP服务器已启动，监听 {self.host}:{self.port}")
        
    def process(self):
        """处理Modbus TCP请求"""
        try:
            # 检查是否有新的连接（MicroPython兼容版本）
            self.socket.setblocking(False)  # 非阻塞模式
            try:
                client_socket, client_addr = self.socket.accept()
                print(f"✅ 已连接: {client_addr}")
                
                # 处理客户端请求
                self._handle_client(client_socket)
                client_socket.close()
                print(f"🔌 连接已关闭: {client_addr}")
                
            except OSError:
                # 没有新连接
                print("❌ 未收到连接")
                
        except Exception as e:
            print(f"❌ 处理Modbus TCP请求时出错: {e}")
    
    def _handle_client(self, client_socket):
        """处理单个客户端请求"""
        try:
            # 接收请求数据
            data = client_socket.recv(256)
            if not data:
                return
                
            # 打印收到的原始请求数据
            print(f"📥 收到请求数据: {data.hex()}")
            
            # 解析MBAP头
            if len(data) < Const.MBAP_HDR_LENGTH:
                print("❌ 请求数据长度不足")
                return
                
            trans_id, proto_id, length, unit_id = struct.unpack('>HHHB', data[:Const.MBAP_HDR_LENGTH])
            print(f"📋 MBAP头解析: 事务ID={trans_id}, 协议ID={proto_id}, 长度={length}, 单元ID={unit_id}")
            
            # 验证协议ID和单元ID
            if proto_id != 0:
                print(f"❌ 无效协议ID: {proto_id}")
                return
                
            if unit_id != self.slave_id:
                print(f"❌ 单元ID不匹配: 期望={self.slave_id}, 实际={unit_id}")
                return
                
            # 提取PDU
            pdu = data[Const.MBAP_HDR_LENGTH:Const.MBAP_HDR_LENGTH + length - 1]
            print(f"📦 PDU数据: {pdu.hex()}")
            
            if len(pdu) < 1:
                print("❌ PDU数据为空")
                return
                
            function_code = pdu[0]
            print(f"🔧 功能码: {function_code:02X}")
            
            # 处理读取保持寄存器请求（功能码03）
            if function_code == Const.READ_HOLDING_REGISTERS:
                print("🔄 处理读取保持寄存器请求")
                response = self._handle_read_holding_registers(pdu)
                if response:
                    # 构建MBAP响应头
                    mbap_header = struct.pack('>HHHB', trans_id, 0, len(response) + 1, self.slave_id)
                    full_response = mbap_header + response
                    print(f"📤 发送响应数据: {full_response.hex()}")
                    client_socket.send(full_response)
                    print("✅ 响应发送完成")
                else:
                    print("❌ 生成响应失败")
            else:
                print(f"⚠️  不支持的功能码: {function_code:02X}")
                    
        except Exception as e:
            print(f"❌ 处理客户端请求时出错: {e}")
    
    def _handle_read_holding_registers(self, pdu):
        """处理读取保持寄存器请求"""
        try:
            if len(pdu) < 5:
                return None
                
            # 解析请求：功能码 + 起始地址 + 寄存器数量
            function_code, start_addr, quantity = struct.unpack('>BHH', pdu[:5])
            
            # 检查寄存器范围
            if start_addr + quantity > len(self.holding_registers):
                # 返回异常响应
                return struct.pack('>BB', function_code + Const.ERROR_BIAS, Const.ILLEGAL_DATA_ADDRESS)
            
            # 调用注册的回调函数获取寄存器数据
            register_data = []
            for addr in range(start_addr, start_addr + quantity):
                # 查找匹配的回调函数
                data_found = False
                for (cb_start, cb_count), callback in self.callbacks.items():
                    if cb_start <= addr < cb_start + cb_count:
                        try:
                            cb_data = callback(self, addr, 1)
                            if cb_data and len(cb_data) > 0:
                                register_data.append(cb_data[0])
                                data_found = True
                                break
                        except:
                            pass
                
                # 如果没有找到回调函数，使用默认寄存器值
                if not data_found:
                    register_data.append(self.holding_registers[addr])
            
            # 构建响应：功能码 + 字节数 + 寄存器数据
            byte_count = quantity * 2
            response = struct.pack('>BB', function_code, byte_count)
            
            for value in register_data:
                response += struct.pack('>H', value & 0xFFFF)
                
            return response
            
        except Exception as e:
            print(f"处理读取保持寄存器请求时出错: {e}")
            return None

# ==================== 配置区域 ====================
# 网络配置
ESP_IP = '192.168.2.112'
ESP_NETMASK = '255.255.254.0'
ESP_GATEWAY = '192.168.3.254'
ESP_DNS = '114.114.114.114'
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

# 传感器Modbus参数
SENSOR_SLAVE_ADDR = 0x01
SENSOR_REGISTER_ADDR = 0x0000
SENSOR_NUM_REGISTERS = 2

# ==================== Modbus RTU读取函数 ====================
class ModbusRTUReader:
    def __init__(self, uart_num, baudrate, parity, stopbits):
        self.uart = UART(uart_num, baudrate=baudrate, parity=parity, stop=stopbits)
        self.uart.init(baudrate=baudrate, bits=8, parity=parity, stop=stopbits)
        
    def calculate_crc(self, data):
        """计算Modbus RTU CRC16校验码"""
        crc = 0xFFFF
        for byte in data:
            crc ^= byte
            for _ in range(8):
                if crc & 0x0001:
                    crc = (crc >> 1) ^ 0xA001
                else:
                    crc = crc >> 1
        return crc
    
    def read_holding_registers(self, slave_addr, reg_addr, num_registers):
        """读取保持寄存器（功能码03）"""
        # 构建请求报文
        request = bytearray([
            slave_addr,
            0x03,
            (reg_addr >> 8) & 0xFF,
            reg_addr & 0xFF,
            (num_registers >> 8) & 0xFF,
            num_registers & 0xFF
        ])
        
        # 计算CRC
        crc = self.calculate_crc(request)
        request.append(crc & 0xFF)
        request.append((crc >> 8) & 0xFF)
        
        # 清空接收缓冲区
        while self.uart.any():
            self.uart.read()
        
        # 发送请求
        self.uart.write(request)
        time.sleep(0.2)  # 增加等待时间
        
        # 读取响应
        if self.uart.any():
            response = self.uart.read()
            if response and len(response) >= 5:
                # 验证CRC
                received_crc = response[-2] | (response[-1] << 8)
                calculated_crc = self.calculate_crc(response[:-2])
                
                if received_crc == calculated_crc:
                    if response[1] == 0x03:
                        byte_count = response[2]
                        data_bytes = response[3:3+byte_count]
                        
                        if len(data_bytes) >= 4:
                            register_high = (data_bytes[0] << 8) | data_bytes[1]
                            register_low = (data_bytes[2] << 8) | data_bytes[3]
                            value = (register_high << 16) | register_low
                            return value
        return None

# ==================== 网络设置 ====================
def setup_network():
    """设置WiFi和静态IP - 修正版本"""
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    
    # 关键修正：先断开现有连接，再设置静态IP
    if wlan.isconnected():
        wlan.disconnect()
        time.sleep(1)
    
    # 设置静态IP（必须在连接前设置）
    wlan.ifconfig((ESP_IP, ESP_NETMASK, ESP_GATEWAY, ESP_DNS))
    
    print(f'尝试连接WiFi: {WIFI_SSID}')
    wlan.connect(WIFI_SSID, WIFI_PASSWORD)
    
    # 等待连接，增加超时时间
    max_wait = 30
    while max_wait > 0:
        if wlan.isconnected():
            break
        max_wait -= 1
        time.sleep(1)
        print('.', end='')
    
    print()  # 换行
    
    if wlan.isconnected():
        current_ip = wlan.ifconfig()[0]
        print(f'WiFi连接成功! IP: {current_ip}')
        
        # 验证IP是否设置正确
        if current_ip == ESP_IP:
            print('✅ 静态IP设置成功')
        else:
            print(f'⚠️  静态IP设置失败，当前IP: {current_ip}')
        return True
    else:
        print('❌ WiFi连接失败!')
        return False

# ==================== 主程序 ====================
def main():
    print("=== Modbus RTU转TCP网关启动 ===")
    
    # 1. 初始化网络
    if not setup_network():
        print("网络初始化失败，尝试使用动态IP...")
        # 备用方案：使用动态IP
        wlan = network.WLAN(network.STA_IF)
        wlan.active(True)
        wlan.connect(WIFI_SSID, WIFI_PASSWORD)
        
        max_wait = 20
        while max_wait > 0 and not wlan.isconnected():
            max_wait -= 1
            time.sleep(1)
        
        if wlan.isconnected():
            current_ip = wlan.ifconfig()[0]
            print(f'动态IP连接成功: {current_ip}')
            # 更新ESP_IP为实际获取的IP
            global ESP_IP
            ESP_IP = current_ip
        else:
            print("网络连接完全失败，程序退出")
            return
    
    # 2. 初始化Modbus RTU读取器
    try:
        rtu_reader = ModbusRTUReader(
            MODBUS_RTU_UART, 
            MODBUS_RTU_BAUDRATE, 
            MODBUS_RTU_PARITY, 
            MODBUS_RTU_STOPBITS
        )
        print("✅ Modbus RTU读取器初始化完成")
    except Exception as e:
        print(f"❌ Modbus RTU初始化失败: {e}")
        rtu_reader = None
    
    # 3. 创建Modbus TCP服务器
    try:
        tcp_server = ModbusTCPServer(slave_id=SLAVE_ID, host=ESP_IP, port=MODBUS_TCP_PORT)
        tcp_server.start()
        print(f"✅ Modbus TCP服务器已启动，监听 {ESP_IP}:{MODBUS_TCP_PORT}")
    except Exception as e:
        print(f"❌ Modbus TCP服务器启动失败: {e}")
        return
    
    # 4. 定义保持寄存器
    holding_registers = [0] * 10
    
    # 5. 注册保持寄存器回调函数
    @tcp_server.register_holding_registers(address=0, count=10)
    def get_holding_registers(instance, address, count):
        return holding_registers[address:address+count]
    
    print("等待EMS系统连接...")
    
    # 6. 主循环
    last_read_time = 0
    read_interval = 5
    error_count = 0
    max_errors = 3
    
    try:
        while True:
            current_time = time.time()
            
            # 定期读取传感器数据
            if current_time - last_read_time >= read_interval:
                if rtu_reader:
                    try:
                        sensor_value = rtu_reader.read_holding_registers(
                            SENSOR_SLAVE_ADDR, 
                            SENSOR_REGISTER_ADDR, 
                            SENSOR_NUM_REGISTERS
                        )
                        
                        if sensor_value is not None:
                            print(f"传感器原始值: {sensor_value}")
                            
                            # 存储到保持寄存器
                            holding_registers[0] = sensor_value & 0xFFFF
                            holding_registers[1] = (sensor_value >> 16) & 0xFFFF
                            
                            # 时间戳
                            timestamp = int(current_time)
                            holding_registers[2] = timestamp & 0xFFFF
                            holding_registers[3] = (timestamp >> 16) & 0xFFFF
                            
                            error_count = 0  # 重置错误计数
                        else:
                            error_count += 1
                            print(f"读取传感器失败 ({error_count}/{max_errors})")
                            
                    except Exception as e:
                        error_count += 1
                        print(f"传感器读取异常: {e}")
                
                last_read_time = current_time
                
                # 如果连续多次失败，使用模拟数据
                if error_count >= max_errors and rtu_reader:
                    print("使用模拟数据...")
                    holding_registers[0] = (int(current_time) % 100) + 100  # 模拟数据
                    holding_registers[1] = 0
            
            # 处理Modbus TCP请求
            try:
                tcp_server.process()
            except Exception as e:
                print(f"Modbus TCP处理异常: {e}")
            
            time.sleep(0.1)
            
    except KeyboardInterrupt:
        print("程序被用户中断")
    except Exception as e:
        print(f"程序错误: {e}")

# 程序入口
if __name__ == '__main__':
    main()

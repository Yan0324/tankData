"""
Modbus RTU客户端实现
基于test.py中的ModbusRTUReader重构，实现IModbusClient接口
MicroPython兼容版本 - 移除类型注解
"""

import time
from core.interfaces import IModbusClient
from modbus.constants import ModbusConstants
from utils.logger import info, error, warning, modbus, data


class ModbusRTUClient(IModbusClient):
    """Modbus RTU客户端实现"""
    
    def __init__(self, uart_num, baudrate=9600, parity=None, stopbits=1):
        self.uart_num = uart_num
        self.baudrate = baudrate
        self.parity = parity
        self.stopbits = stopbits
        self.uart = None
        self._connected = False
    
    def connect(self):
        """连接到Modbus RTU设备"""
        try:
            # 导入MicroPython的UART模块
            from machine import UART
            
            # 初始化UART
            self.uart = UART(self.uart_num, baudrate=self.baudrate, 
                           parity=self.parity, stop=self.stopbits)
            self.uart.init(baudrate=self.baudrate, bits=8, 
                          parity=self.parity, stop=self.stopbits)
            self._connected = True
            return True
        except Exception as e:
            print(f"连接Modbus RTU设备失败: {e}")
            self._connected = False
            return False
    
    def disconnect(self):
        """断开连接"""
        try:
            if self.uart:
                # 在MicroPython中，UART通常不需要显式关闭
                pass
            self._connected = False
            return True
        except Exception as e:
            print(f"断开连接失败: {e}")
            return False
    
    def is_connected(self):
        """检查连接状态"""
        return self._connected
    
    def read_holding_registers(self, slave_addr, start_addr, 
                             num_registers):
        """读取保持寄存器"""
        if not self._connected:
            raise ConnectionError("客户端未连接")
        
        try:
            # 构建请求报文
            request = bytearray([
                slave_addr,
                ModbusConstants.READ_HOLDING_REGISTERS,
                (start_addr >> 8) & 0xFF,
                start_addr & 0xFF,
                (num_registers >> 8) & 0xFF,
                num_registers & 0xFF
            ])
            
            # 计算CRC
            crc = ModbusConstants.calculate_crc16(request)
            request.append(crc & 0xFF)
            request.append((crc >> 8) & 0xFF)
            
            # 记录发送的报文
            modbus(f"📤 RTU发送报文: {request.hex().upper()}")
            
            # 清空接收缓冲区
            while self.uart.any():
                self.uart.read()
            
            # 发送请求
            self.uart.write(request)
            time.sleep(0.2)  # 增加等待时间
            
            # 读取响应
            if self.uart.any():
                response = self.uart.read()
                if response:
                    # 记录接收的报文
                    modbus(f"📥 RTU接收报文: {response.hex().upper()}")
                    
                    if len(response) >= 5:
                        # 验证CRC
                        received_crc = response[-2] | (response[-1] << 8)
                        calculated_crc = ModbusConstants.calculate_crc16(response[:-2])
                        
                        if received_crc == calculated_crc:
                            if response[1] == ModbusConstants.READ_HOLDING_REGISTERS:
                                byte_count = response[2]
                                data_bytes = response[3:3 + byte_count]
                                
                                # 转换为寄存器值列表
                                registers = []
                                for i in range(0, len(data_bytes), 2):
                                    if i + 1 < len(data_bytes):
                                        value = (data_bytes[i] << 8) | data_bytes[i + 1]
                                        registers.append(value)
                                
                                data(f"✅ RTU读取成功: 从站地址={slave_addr}, 起始地址={start_addr}, 数量={num_registers}, 数据={registers}")
                                return registers
                            else:
                                error(f"❌ RTU功能码错误: 期望={ModbusConstants.READ_HOLDING_REGISTERS:02X}, 实际={response[1]:02X}")
                        else:
                            error(f"❌ RTU CRC校验失败: 期望={calculated_crc:04X}, 实际={received_crc:04X}")
                    else:
                        error(f"❌ RTU响应长度不足: {len(response)}字节")
                else:
                    error("❌ RTU无响应")
            else:
                error("❌ RTU无数据可读")
            return None
            
        except Exception as e:
            error(f"❌ 读取保持寄存器失败: {e}")
            return None
    
    def read_input_registers(self, slave_addr, start_addr,
                           num_registers):
        """读取输入寄存器"""
        if not self._connected:
            raise ConnectionError("客户端未连接")
        
        try:
            # 构建请求报文
            request = bytearray([
                slave_addr,
                ModbusConstants.READ_INPUT_REGISTER,
                (start_addr >> 8) & 0xFF,
                start_addr & 0xFF,
                (num_registers >> 8) & 0xFF,
                num_registers & 0xFF
            ])
            
            # 计算CRC
            crc = ModbusConstants.calculate_crc16(request)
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
                    calculated_crc = ModbusConstants.calculate_crc16(response[:-2])
                    
                    if received_crc == calculated_crc:
                        if response[1] == ModbusConstants.READ_INPUT_REGISTER:
                            byte_count = response[2]
                            data_bytes = response[3:3 + byte_count]
                            
                            # 转换为寄存器值列表
                            registers = []
                            for i in range(0, len(data_bytes), 2):
                                if i + 1 < len(data_bytes):
                                    value = (data_bytes[i] << 8) | data_bytes[i + 1]
                                    registers.append(value)
                            
                            return registers
            return None
            
        except Exception as e:
            print(f"读取输入寄存器失败: {e}")
            return None
    
    def write_single_register(self, slave_addr, register_addr,
                            value):
        """写入单个寄存器"""
        if not self._connected:
            raise ConnectionError("客户端未连接")
        
        try:
            # 构建请求报文
            request = bytearray([
                slave_addr,
                ModbusConstants.WRITE_SINGLE_REGISTER,
                (register_addr >> 8) & 0xFF,
                register_addr & 0xFF,
                (value >> 8) & 0xFF,
                value & 0xFF
            ])
            
            # 计算CRC
            crc = ModbusConstants.calculate_crc16(request)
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
                if response and len(response) >= 8:
                    # 验证CRC
                    received_crc = response[-2] | (response[-1] << 8)
                    calculated_crc = ModbusConstants.calculate_crc16(response[:-2])
                    
                    if received_crc == calculated_crc:
                        if response[1] == ModbusConstants.WRITE_SINGLE_REGISTER:
                            # 验证响应数据
                            resp_addr = (response[2] << 8) | response[3]
                            resp_value = (response[4] << 8) | response[5]
                            return resp_addr == register_addr and resp_value == value
            return False
            
        except Exception as e:
            print(f"写入单个寄存器失败: {e}")
            return False
    
    def write_multiple_registers(self, slave_addr, start_addr,
                               values):
        """写入多个寄存器"""
        if not self._connected:
            raise ConnectionError("客户端未连接")
        
        try:
            quantity = len(values)
            byte_count = quantity * 2
            
            # 构建请求报文
            request = bytearray([
                slave_addr,
                ModbusConstants.WRITE_MULTIPLE_REGISTERS,
                (start_addr >> 8) & 0xFF,
                start_addr & 0xFF,
                (quantity >> 8) & 0xFF,
                quantity & 0xFF,
                byte_count
            ])
            
            # 添加寄存器数据
            for value in values:
                request.append((value >> 8) & 0xFF)
                request.append(value & 0xFF)
            
            # 计算CRC
            crc = ModbusConstants.calculate_crc16(request)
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
                if response and len(response) >= 8:
                    # 验证CRC
                    received_crc = response[-2] | (response[-1] << 8)
                    calculated_crc = ModbusConstants.calculate_crc16(response[:-2])
                    
                    if received_crc == calculated_crc:
                        if response[1] == ModbusConstants.WRITE_MULTIPLE_REGISTERS:
                            # 验证响应数据
                            resp_addr = (response[2] << 8) | response[3]
                            resp_quantity = (response[4] << 8) | response[5]
                            return resp_addr == start_addr and resp_quantity == quantity
            return False
            
        except Exception as e:
            print(f"写入多个寄存器失败: {e}")
            return False
    
    def read_coils(self, slave_addr, start_addr, num_coils):
        """读取线圈（功能码01）"""
        if not self._connected or not self.uart:
            raise ConnectionError("客户端未连接")
        
        try:
            # 构建请求报文
            request = bytearray([
                slave_addr,
                ModbusConstants.READ_COILS,
                (start_addr >> 8) & 0xFF,
                start_addr & 0xFF,
                (num_coils >> 8) & 0xFF,
                num_coils & 0xFF
            ])
            
            # 计算CRC
            crc = ModbusConstants.calculate_crc16(request)
            request.append(crc & 0xFF)
            request.append((crc >> 8) & 0xFF)
            
            # 清空接收缓冲区
            if self.uart:
                while self.uart.any():
                    self.uart.read()
            
            # 发送请求
            if self.uart:
                self.uart.write(request)
                time.sleep(0.2)
            
            # 读取响应
            if self.uart and self.uart.any():
                response = self.uart.read()
                if response and len(response) >= 5:
                    # 验证CRC
                    received_crc = response[-2] | (response[-1] << 8)
                    calculated_crc = ModbusConstants.calculate_crc16(response[:-2])
                    
                    if received_crc == calculated_crc:
                        if response[1] == ModbusConstants.READ_COILS:
                            byte_count = response[2]
                            data_bytes = response[3:3 + byte_count]
                            
                            # 转换为位列表
                            bits = []
                            for byte in data_bytes:
                                for i in range(8):
                                    if len(bits) < num_coils:
                                        bits.append((byte >> i) & 0x01)
                                    else:
                                        break
                            
                            return bits[:num_coils]
            return None
            
        except Exception as e:
            print(f"读取线圈失败: {e}")
            return None
    
    def read_discrete_inputs(self, slave_addr, start_addr, num_inputs):
        """读取离散输入（功能码02）"""
        if not self._connected or not self.uart:
            raise ConnectionError("客户端未连接")
        
        try:
            # 构建请求报文
            request = bytearray([
                slave_addr,
                ModbusConstants.READ_DISCRETE_INPUTS,
                (start_addr >> 8) & 0xFF,
                start_addr & 0xFF,
                (num_inputs >> 8) & 0xFF,
                num_inputs & 0xFF
            ])
            
            # 计算CRC
            crc = ModbusConstants.calculate_crc16(request)
            request.append(crc & 0xFF)
            request.append((crc >> 8) & 0xFF)
            
            # 清空接收缓冲区
            if self.uart:
                while self.uart.any():
                    self.uart.read()
            
            # 发送请求
            if self.uart:
                self.uart.write(request)
                time.sleep(0.2)
            
            # 读取响应
            if self.uart and self.uart.any():
                response = self.uart.read()
                if response and len(response) >= 5:
                    # 验证CRC
                    received_crc = response[-2] | (response[-1] << 8)
                    calculated_crc = ModbusConstants.calculate_crc16(response[:-2])
                    
                    if received_crc == calculated_crc:
                        if response[1] == ModbusConstants.READ_DISCRETE_INPUTS:
                            byte_count = response[2]
                            data_bytes = response[3:3 + byte_count]
                            
                            # 转换为位列表
                            bits = []
                            for byte in data_bytes:
                                for i in range(8):
                                    if len(bits) < num_inputs:
                                        bits.append((byte >> i) & 0x01)
                                    else:
                                        break
                            
                            return bits[:num_inputs]
            return None
            
        except Exception as e:
            print(f"读取离散输入失败: {e}")
            return None
    
    def write_single_coil(self, slave_addr, coil_addr, value):
        """写入单个线圈（功能码05）"""
        if not self._connected or not self.uart:
            raise ConnectionError("客户端未连接")
        
        try:
            # 线圈值：0xFF00=ON, 0x0000=OFF
            coil_value = 0xFF00 if value else 0x0000
            
            # 构建请求报文
            request = bytearray([
                slave_addr,
                ModbusConstants.WRITE_SINGLE_COIL,
                (coil_addr >> 8) & 0xFF,
                coil_addr & 0xFF,
                (coil_value >> 8) & 0xFF,
                coil_value & 0xFF
            ])
            
            # 计算CRC
            crc = ModbusConstants.calculate_crc16(request)
            request.append(crc & 0xFF)
            request.append((crc >> 8) & 0xFF)
            
            # 清空接收缓冲区
            if self.uart:
                while self.uart.any():
                    self.uart.read()
            
            # 发送请求
            if self.uart:
                self.uart.write(request)
                time.sleep(0.2)
            
            # 读取响应
            if self.uart and self.uart.any():
                response = self.uart.read()
                if response and len(response) >= 8:
                    # 验证CRC
                    received_crc = response[-2] | (response[-1] << 8)
                    calculated_crc = ModbusConstants.calculate_crc16(response[:-2])
                    
                    if received_crc == calculated_crc:
                        if response[1] == ModbusConstants.WRITE_SINGLE_COIL:
                            # 验证响应数据
                            resp_addr = (response[2] << 8) | response[3]
                            resp_value = (response[4] << 8) | response[5]
                            return resp_addr == coil_addr and resp_value == coil_value
            return False
            
        except Exception as e:
            print(f"写入单个线圈失败: {e}")
            return False
    
    def write_multiple_coils(self, slave_addr, start_addr, values):
        """写入多个线圈（功能码15）"""
        if not self._connected:
            raise ConnectionError("客户端未连接")
        
        try:
            quantity = len(values)
            byte_count = (quantity + 7) // 8  # 计算需要的字节数
            
            # 构建请求报文
            request = bytearray([
                slave_addr,
                ModbusConstants.WRITE_MULTIPLE_COILS,
                (start_addr >> 8) & 0xFF,
                start_addr & 0xFF,
                (quantity >> 8) & 0xFF,
                quantity & 0xFF,
                byte_count
            ])
            
            # 添加线圈数据
            for i in range(0, quantity, 8):
                byte_value = 0
                for j in range(8):
                    if i + j < quantity:
                        if values[i + j]:
                            byte_value |= (1 << j)
                request.append(byte_value)
            
            # 计算CRC
            crc = ModbusConstants.calculate_crc16(request)
            request.append(crc & 0xFF)
            request.append((crc >> 8) & 0xFF)
            
            # 清空接收缓冲区
            while self.uart.any():
                self.uart.read()
            
            # 发送请求
            self.uart.write(request)
            time.sleep(0.2)
            
            # 读取响应
            if self.uart.any():
                response = self.uart.read()
                if response and len(response) >= 8:
                    # 验证CRC
                    received_crc = response[-2] | (response[-1] << 8)
                    calculated_crc = ModbusConstants.calculate_crc16(response[:-2])
                    
                    if received_crc == calculated_crc:
                        if response[1] == ModbusConstants.WRITE_MULTIPLE_COILS:
                            # 验证响应数据
                            resp_addr = (response[2] << 8) | response[3]
                            resp_quantity = (response[4] << 8) | response[5]
                            return resp_addr == start_addr and resp_quantity == quantity
            return False
            
        except Exception as e:
            print(f"写入多个线圈失败: {e}")
            return False
    
    def read_write_multiple_registers(self, slave_addr, read_addr, read_count, write_addr, write_values):
        """读写多个寄存器（功能码23）"""
        if not self._connected:
            raise ConnectionError("客户端未连接")
        
        try:
            write_quantity = len(write_values)
            write_byte_count = write_quantity * 2
            
            # 构建请求报文
            request = bytearray([
                slave_addr,
                ModbusConstants.READ_WRITE_MULTIPLE_REGISTERS,
                (read_addr >> 8) & 0xFF,
                read_addr & 0xFF,
                (read_count >> 8) & 0xFF,
                read_count & 0xFF,
                (write_addr >> 8) & 0xFF,
                write_addr & 0xFF,
                (write_quantity >> 8) & 0xFF,
                write_quantity & 0xFF,
                write_byte_count
            ])
            
            # 添加写入数据
            for value in write_values:
                request.append((value >> 8) & 0xFF)
                request.append(value & 0xFF)
            
            # 计算CRC
            crc = ModbusConstants.calculate_crc16(request)
            request.append(crc & 0xFF)
            request.append((crc >> 8) & 0xFF)
            
            # 清空接收缓冲区
            while self.uart.any():
                self.uart.read()
            
            # 发送请求
            self.uart.write(request)
            time.sleep(0.3)  # 增加等待时间
            
            # 读取响应
            if self.uart.any():
                response = self.uart.read()
                if response and len(response) >= 5:
                    # 验证CRC
                    received_crc = response[-2] | (response[-1] << 8)
                    calculated_crc = ModbusConstants.calculate_crc16(response[:-2])
                    
                    if received_crc == calculated_crc:
                        if response[1] == ModbusConstants.READ_WRITE_MULTIPLE_REGISTERS:
                            byte_count = response[2]
                            data_bytes = response[3:3 + byte_count]
                            
                            # 转换为寄存器值列表
                            registers = []
                            for i in range(0, len(data_bytes), 2):
                                if i + 1 < len(data_bytes):
                                    value = (data_bytes[i] << 8) | data_bytes[i + 1]
                                    registers.append(value)
                            
                            return registers[:read_count]
            return None
            
        except Exception as e:
            print(f"读写多个寄存器失败: {e}")
            return None

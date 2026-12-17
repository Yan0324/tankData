"""
Modbus TCP客户端实现
基于现有的uModBusTCP重构，实现IModbusClient接口
MicroPython兼容版本 - 移除类型注解
"""

import socket
import struct
import random
from core.interfaces import IModbusClient
from modbus.constants import ModbusConstants


class ModbusTCPClient(IModbusClient):
    """Modbus TCP客户端实现"""
    
    def __init__(self, host, port=502, timeout=5.0):
        self.host = host
        self.port = port
        self.timeout = timeout
        self._socket = None
        self._connected = False
    
    def connect(self):
        """连接到Modbus TCP服务器"""
        try:
            self._socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self._socket.settimeout(self.timeout)
            self._socket.connect((self.host, self.port))
            self._connected = True
            return True
        except Exception as e:
            print(f"连接Modbus TCP服务器失败: {e}")
            self._connected = False
            return False
    
    def disconnect(self):
        """断开连接"""
        try:
            if self._socket:
                self._socket.close()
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
            # 构建请求PDU
            pdu = struct.pack('>BHH', ModbusConstants.READ_HOLDING_REGISTERS, 
                            start_addr, num_registers)
            
            # 发送请求并接收响应
            response = self._send_receive(slave_addr, pdu, count=True)
            if not response:
                return None
            
            # 解析响应数据
            byte_count = response[0]
            data_bytes = response[1:1 + byte_count]
            
            if len(data_bytes) != num_registers * 2:
                return None
            
            # 转换为寄存器值列表
            registers = []
            for i in range(0, len(data_bytes), 2):
                value = (data_bytes[i] << 8) | data_bytes[i + 1]
                registers.append(value)
            
            return registers
            
        except Exception as e:
            print(f"读取保持寄存器失败: {e}")
            return None
    
    def read_input_registers(self, slave_addr, start_addr,
                           num_registers):
        """读取输入寄存器"""
        if not self._connected:
            raise ConnectionError("客户端未连接")
        
        try:
            # 构建请求PDU
            pdu = struct.pack('>BHH', ModbusConstants.READ_INPUT_REGISTER, 
                            start_addr, num_registers)
            
            # 发送请求并接收响应
            response = self._send_receive(slave_addr, pdu, count=True)
            if not response:
                return None
            
            # 解析响应数据
            byte_count = response[0]
            data_bytes = response[1:1 + byte_count]
            
            if len(data_bytes) != num_registers * 2:
                return None
            
            # 转换为寄存器值列表
            registers = []
            for i in range(0, len(data_bytes), 2):
                value = (data_bytes[i] << 8) | data_bytes[i + 1]
                registers.append(value)
            
            return registers
            
        except Exception as e:
            print(f"读取输入寄存器失败: {e}")
            return None
    
    def write_single_register(self, slave_addr, register_addr,
                            value):
        """写入单个寄存器"""
        if not self._connected:
            raise ConnectionError("客户端未连接")
        
        try:
            # 构建请求PDU
            pdu = struct.pack('>BHH', ModbusConstants.WRITE_SINGLE_REGISTER, 
                            register_addr, value)
            
            # 发送请求并接收响应
            response = self._send_receive(slave_addr, pdu, count=False)
            if not response:
                return False
            
            # 验证响应
            resp_addr, resp_value = struct.unpack('>HH', response)
            return resp_addr == register_addr and resp_value == value
            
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
            
            # 构建请求PDU
            pdu_header = struct.pack('>BHHB', ModbusConstants.WRITE_MULTIPLE_REGISTERS, 
                                   start_addr, quantity, byte_count)
            
            # 添加寄存器数据
            pdu_data = b''
            for value in values:
                pdu_data += struct.pack('>H', value)
            
            pdu = pdu_header + pdu_data
            
            # 发送请求并接收响应
            response = self._send_receive(slave_addr, pdu, count=False)
            if not response:
                return False
            
            # 验证响应
            resp_addr, resp_quantity = struct.unpack('>HH', response)
            return resp_addr == start_addr and resp_quantity == quantity
            
        except Exception as e:
            print(f"写入多个寄存器失败: {e}")
            return False
    
    def _create_mbap_header(self, slave_id, pdu):
        """创建MBAP头"""
        trans_id = random.randint(0, 65535)
        length = len(pdu) + 1  # PDU长度 + 单元ID
        mbap_header = struct.pack('>HHHB', trans_id, 0, length, slave_id)
        return mbap_header, trans_id
    
    def _validate_response_header(self, response, trans_id, 
                                slave_id, function_code, count):
        """验证响应头"""
        try:
            if len(response) < ModbusConstants.MBAP_HDR_LENGTH + 1:
                return None
            
            # 解析MBAP头
            rec_tid, rec_pid, rec_len, rec_uid, rec_fc = struct.unpack(
                '>HHHBB', response[:ModbusConstants.MBAP_HDR_LENGTH + 1]
            )
            
            # 验证事务ID
            if trans_id != rec_tid:
                return None
            
            # 验证协议ID
            if rec_pid != 0:
                return None
            
            # 验证单元ID
            if slave_id != rec_uid:
                return None
            
            # 检查异常响应
            if rec_fc == (function_code + ModbusConstants.ERROR_BIAS):
                return None
            
            # 提取PDU数据
            hdr_length = (ModbusConstants.MBAP_HDR_LENGTH + 2) if count else (ModbusConstants.MBAP_HDR_LENGTH + 1)
            return response[hdr_length:]
            
        except Exception:
            return None
    
    def _send_receive(self, slave_id, pdu, count):
        """发送请求并接收响应"""
        try:
            # 创建MBAP头
            mbap_header, trans_id = self._create_mbap_header(slave_id, pdu)
            
            # 发送请求
            self._socket.send(mbap_header + pdu)
            
            # 接收响应
            response = self._socket.recv(256)
            
            # 验证响应头
            return self._validate_response_header(response, trans_id, slave_id, pdu[0], count)
            
        except Exception as e:
            print(f"发送接收数据失败: {e}")
            return None

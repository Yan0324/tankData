"""
Modbus TCP服务器实现
基于test.py中的ModbusTCPServer重构，实现IModbusServer接口
MicroPython兼容版本 - 移除类型注解
"""

import socket
import struct
import time
from core.interfaces import IModbusServer
from modbus.constants import ModbusConstants


class ModbusTCPServer(IModbusServer):
    """Modbus TCP服务器实现"""
    
    def __init__(self, slave_id, host='0.0.0.0', port=502):
        self.slave_id = slave_id
        self.host = host
        self.port = port
        self._socket = None
        self._running = False
        self._connected = False
        self.holding_registers = [0] * 100  # 100个保持寄存器
        self.callbacks = {}
    
    def connect(self):
        """启动服务器连接"""
        return self.start()
    
    def disconnect(self):
        """停止服务器"""
        return self.stop()
    
    def is_connected(self):
        """检查服务器状态"""
        return self._running
    
    def start(self):
        """启动Modbus TCP服务器"""
        try:
            self._socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self._socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self._socket.bind((self.host, self.port))
            self._socket.listen(5)
            
            # 设置socket为非阻塞模式（只在启动时设置一次）
            self._socket.setblocking(False)
            
            self._running = True
            self._connected = True
            print(f"Modbus TCP服务器已启动，监听 {self.host}:{self.port}")
            return True
        except Exception as e:
            print(f"启动Modbus TCP服务器失败: {e}")
            self._running = False
            self._connected = False
            return False
    
    def stop(self):
        """停止Modbus TCP服务器"""
        try:
            if self._socket:
                self._socket.close()
            self._running = False
            self._connected = False
            print("Modbus TCP服务器已停止")
            return True
        except Exception as e:
            print(f"停止Modbus TCP服务器失败: {e}")
            return False
    
    def process_requests(self):
        """处理Modbus TCP请求"""
        if not self._running or not self._socket:
            return
        
        try:
            # 检查是否有新的连接（socket已经在start()中设置为非阻塞）
            try:
                client_socket, client_addr = self._socket.accept()
                print(f"✅ 已连接: {client_addr}")
                
                # 处理客户端请求
                try:
                    self._handle_client(client_socket)
                except Exception as e:
                    print(f"❌ 处理客户端请求时出错: {e}")
                finally:
                    # 确保socket被关闭
                    try:
                        client_socket.close()
                    except:
                        pass
                    print(f"🔌 连接已关闭: {client_addr}")
                
            except OSError:
                # 没有新连接 - 这是正常的，因为socket是非阻塞的
                pass
                
        except Exception as e:
            print(f"❌ 处理Modbus TCP请求时出错: {e}")
    
    def register_callback(self, address, count, callback):
        """注册保持寄存器回调函数"""
        self.callbacks[(address, count)] = callback
    
    def register_holding_registers(self, address, count):
        """装饰器函数，注册保持寄存器回调"""
        def decorator(func):
            self.callbacks[(address, count)] = func
            return func
        return decorator
    
    def _handle_client(self, client_socket):
        """处理单个客户端请求"""
        try:
            # MicroPython兼容：设置socket超时（如果可用）
            # 增加超时时间，避免因数据采集阻塞而超时
            try:
                # 尝试使用settimeout方法，增加到5秒
                client_socket.settimeout(5.0)
            except AttributeError:
                # MicroPython可能不支持settimeout，使用非阻塞模式
                client_socket.setblocking(False)
            
            # 接收请求数据
            data = client_socket.recv(256)
            if not data:
                return
                
            # 打印收到的原始请求数据
            print(f"📥 收到请求数据: {data.hex()}")
            
            # 解析MBAP头
            if len(data) < ModbusConstants.MBAP_HDR_LENGTH:
                print("❌ 请求数据长度不足")
                return
                
            trans_id, proto_id, length, unit_id = struct.unpack(
                '>HHHB', data[:ModbusConstants.MBAP_HDR_LENGTH]
            )
            print(f"📋 MBAP头解析: 事务ID={trans_id}, 协议ID={proto_id}, 长度={length}, 单元ID={unit_id}")
            
            # 验证协议ID和单元ID
            if proto_id != 0:
                print(f"❌ 无效协议ID: {proto_id}")
                return
                
            if unit_id != self.slave_id:
                print(f"❌ 单元ID不匹配: 期望={self.slave_id}, 实际={unit_id}")
                return
                
            # 提取PDU
            pdu = data[ModbusConstants.MBAP_HDR_LENGTH:ModbusConstants.MBAP_HDR_LENGTH + length - 1]
            print(f"📦 PDU数据: {pdu.hex()}")
            
            if len(pdu) < 1:
                print("❌ PDU数据为空")
                return
                
            function_code = pdu[0]
            print(f"🔧 功能码: {function_code:02X}")
            
            # 处理读取保持寄存器请求（功能码03）
            if function_code == ModbusConstants.READ_HOLDING_REGISTERS:
                print("🔄 处理读取保持寄存器请求")
                response = self._handle_read_holding_registers(pdu)
                if response:
                    # 构建MBAP响应头
                    mbap_header = struct.pack('>HHHB', trans_id, 0, len(response) + 1, self.slave_id)
                    full_response = mbap_header + response
                    print(f"📤 发送响应数据: {full_response.hex()}")
                    try:
                        client_socket.send(full_response)
                        print("✅ 响应发送完成")
                    except Exception as e:
                        print(f"❌ 发送响应失败: {e}")
                else:
                    print("❌ 生成响应失败")
            else:
                print(f"⚠️  不支持的功能码: {function_code:02X}")
                    
        except OSError as e:
            # MicroPython中的超时/非阻塞错误
            if "timed out" in str(e) or "EAGAIN" in str(e):
                print("⏰ 客户端请求超时")
            else:
                print(f"❌ 处理客户端请求时出错: {e}")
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
                return struct.pack('>BB', function_code + ModbusConstants.ERROR_BIAS, 
                                 ModbusConstants.ILLEGAL_DATA_ADDRESS)
            
            # 调用注册的回调函数获取寄存器数据
            register_data = []
            
            # 首先尝试使用回调函数获取整个范围的数据
            data_found = False
            for (cb_start, cb_count), callback in self.callbacks.items():
                # 检查回调是否覆盖整个请求范围
                if cb_start <= start_addr and (cb_start + cb_count) >= (start_addr + quantity):
                    try:
                        cb_data = callback(self, start_addr, quantity)
                        if cb_data and len(cb_data) >= quantity:
                            register_data = cb_data
                            data_found = True
                            break
                    except Exception as e:
                        print(f"调用回调函数失败: {e}")
                        continue
            
            # 如果没有找到覆盖整个范围的回调，尝试组合多个回调或使用默认值
            if not data_found:
                # 尝试使用多个回调组合
                for addr in range(start_addr, start_addr + quantity):
                    addr_found = False
                    for (cb_start, cb_count), callback in self.callbacks.items():
                        if cb_start <= addr < cb_start + cb_count:
                            try:
                                cb_data = callback(self, addr, 1)
                                if cb_data and len(cb_data) > 0:
                                    register_data.append(cb_data[0])
                                    addr_found = True
                                    break
                            except:
                                pass
                    
                    # 如果没有找到回调函数，使用默认寄存器值
                    if not addr_found:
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

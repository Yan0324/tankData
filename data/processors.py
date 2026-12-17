"""
数据处理器实现
实现IDataProcessor接口，提供数据处理功能
MicroPython兼容版本 - 移除类型注解
支持多传感器配置和多种数据类型
"""

import time
import struct
from core.interfaces import IDataProcessor


class Float32DataProcessor(IDataProcessor):
    """IEEE 754 32位浮点数处理器 - 支持6种字序和偏移计算"""
    
    def __init__(self, scale_factor=1000, word_order='ABCD', offset=0.0):
        self.scale_factor = scale_factor
        self.word_order = word_order.upper()  # 转换为大写
        self.offset = offset  # 偏移量：计算 (offset - raw_value) * scale_factor
        self._last_valid_data = None
        self._error_count = 0
        self._max_errors = 3
    
    def process_sensor_data(self, raw_data):
        """处理32位浮点数传感器数据 - 支持6种字序"""
        try:
            if raw_data is None:
                self._error_count += 1
                return self._get_fallback_data()
            
            # 处理寄存器列表数据
            if isinstance(raw_data, list) and len(raw_data) >= 2:
                # Modbus RTU返回的寄存器列表：[寄存器A, 寄存器B]
                # 其中A和B各为16位，组成32位浮点数
                reg_a = raw_data[0] if len(raw_data) > 0 else 0
                reg_b = raw_data[1] if len(raw_data) > 1 else 0
                
                # 根据字序组合32位整数
                combined = self._combine_words(reg_a, reg_b, self.word_order)
                
                # 解码IEEE 754浮点数
                float_value = self._decode_ieee754(combined)
                
                # 调试信息（已禁用以减少控制台输出）
                # print(f"调试: 寄存器A=0x{reg_a:04X}({reg_a}), 寄存器B=0x{reg_b:04X}({reg_b})")
                # print(f"调试: 字序={self.word_order}, 组合值=0x{combined:08X}")
                # print(f"调试: 解码浮点数={float_value}")
                
                # 应用偏移计算：计算 (offset - raw_value) * scale_factor
                # 例如：第一个传感器 offset=4.2，第二个传感器 offset=4.0
                offset_value = self.offset - float_value
                
                # 应用缩放因子转换为整数
                processed_value = int(round(offset_value * self.scale_factor))
                
                # 将整数拆分为高16位和低16位
                low_word_result = processed_value & 0xFFFF
                high_word_result = (processed_value >> 16) & 0xFFFF
                
                # 检查数据范围
                in_range = True
                display_value = float_value
                
                processed_data = {
                    'raw_value': float_value,           # 原始浮点数值
                    'display_value': display_value,     # 显示值
                    'processed_value': processed_value, # 处理后的整数值
                    'low_word': low_word_result,        # 处理后低16位
                    'high_word': high_word_result,      # 处理后高16位
                    'is_valid': True,
                    'in_range': in_range,
                    'error_count': self._error_count
                }
                
                # 重置错误计数
                if self._error_count > 0:
                    self._error_count = 0
                
                self._last_valid_data = processed_data
                return processed_data
            
            else:
                self._error_count += 1
                return self._get_fallback_data()
                
        except Exception as e:
            # 使用更简洁的错误信息
            # print(f"处理浮点数传感器数据时出错: {e}")
            self._error_count += 1
            return self._get_fallback_data()
    
    def _combine_words(self, reg_a, reg_b, word_order):
        """根据字序组合两个16位寄存器为32位整数 - 支持所有24种排列"""
        # 提取每个寄存器的字节
        a_high = (reg_a >> 8) & 0xFF  # A寄存器高字节
        a_low = reg_a & 0xFF          # A寄存器低字节
        b_high = (reg_b >> 8) & 0xFF  # B寄存器高字节
        b_low = reg_b & 0xFF          # B寄存器低字节
        
        # 根据字序组合 - 支持所有24种排列
        if word_order == 'ABCD':
            # ABCD: A高字节, A低字节, B高字节, B低字节
            return (a_high << 24) | (a_low << 16) | (b_high << 8) | b_low
        elif word_order == 'ABDC':
            # ABDC: A高字节, A低字节, B低字节, B高字节
            return (a_high << 24) | (a_low << 16) | (b_low << 8) | b_high
        elif word_order == 'ACBD':
            # ACBD: A高字节, B高字节, A低字节, B低字节
            return (a_high << 24) | (b_high << 16) | (a_low << 8) | b_low
        elif word_order == 'ACDB':
            # ACDB: A高字节, B高字节, B低字节, A低字节
            return (a_high << 24) | (b_high << 16) | (b_low << 8) | a_low
        elif word_order == 'ADBC':
            # ADBC: A高字节, B低字节, A低字节, B高字节
            return (a_high << 24) | (b_low << 16) | (a_low << 8) | b_high
        elif word_order == 'ADCB':
            # ADCB: A高字节, B低字节, B高字节, A低字节
            return (a_high << 24) | (b_low << 16) | (b_high << 8) | a_low
        elif word_order == 'BACD':
            # BACD: A低字节, A高字节, B高字节, B低字节
            return (a_low << 24) | (a_high << 16) | (b_high << 8) | b_low
        elif word_order == 'BADC':
            # BADC: A低字节, A高字节, B低字节, B高字节
            return (a_low << 24) | (a_high << 16) | (b_low << 8) | b_high
        elif word_order == 'BCAD':
            # BCAD: A低字节, B高字节, A高字节, B低字节
            return (a_low << 24) | (b_high << 16) | (a_high << 8) | b_low
        elif word_order == 'BCDA':
            # BCDA: A低字节, B高字节, B低字节, A高字节
            return (a_low << 24) | (b_high << 16) | (b_low << 8) | a_high
        elif word_order == 'BDAC':
            # BDAC: A低字节, B低字节, A高字节, B高字节
            return (a_low << 24) | (b_low << 16) | (a_high << 8) | b_high
        elif word_order == 'BDCA':
            # BDCA: A低字节, B低字节, B高字节, A高字节
            return (a_low << 24) | (b_low << 16) | (b_high << 8) | a_high
        elif word_order == 'CABD':
            # CABD: B高字节, A高字节, A低字节, B低字节
            return (b_high << 24) | (a_high << 16) | (a_low << 8) | b_low
        elif word_order == 'CADB':
            # CADB: B高字节, A高字节, B低字节, A低字节
            return (b_high << 24) | (a_high << 16) | (b_low << 8) | a_low
        elif word_order == 'CBAD':
            # CBAD: B高字节, A低字节, A高字节, B低字节
            return (b_high << 24) | (a_low << 16) | (a_high << 8) | b_low
        elif word_order == 'CBDA':
            # CBDA: B高字节, A低字节, B低字节, A高字节
            return (b_high << 24) | (a_low << 16) | (b_low << 8) | a_high
        elif word_order == 'CDAB':
            # CDAB: B高字节, B低字节, A高字节, A低字节
            return (b_high << 24) | (b_low << 16) | (a_high << 8) | a_low
        elif word_order == 'CDBA':
            # CDBA: B高字节, B低字节, A低字节, A高字节
            return (b_high << 24) | (b_low << 16) | (a_low << 8) | a_high
        elif word_order == 'DABC':
            # DABC: B低字节, A高字节, A低字节, B高字节
            return (b_low << 24) | (a_high << 16) | (a_low << 8) | b_high
        elif word_order == 'DACB':
            # DACB: B低字节, A高字节, B高字节, A低字节
            return (b_low << 24) | (a_high << 16) | (b_high << 8) | a_low
        elif word_order == 'DBAC':
            # DBAC: B低字节, A低字节, A高字节, B高字节
            return (b_low << 24) | (a_low << 16) | (a_high << 8) | b_high
        elif word_order == 'DBCA':
            # DBCA: B低字节, A低字节, B高字节, A高字节
            return (b_low << 24) | (a_low << 16) | (b_high << 8) | a_high
        elif word_order == 'DCAB':
            # DCAB: B低字节, B高字节, A高字节, A低字节
            return (b_low << 24) | (b_high << 16) | (a_high << 8) | a_low
        elif word_order == 'DCBA':
            # DCBA: B低字节, B高字节, A低字节, A高字节
            return (b_low << 24) | (b_high << 16) | (a_low << 8) | a_high
        else:
            # 默认使用ABCD
            # print(f"警告: 未知字序 '{word_order}'，使用默认ABCD")
            return (a_high << 24) | (a_low << 16) | (b_high << 8) | b_low
    
    def _decode_ieee754(self, combined):
        """解码IEEE 754 32位浮点数"""
        # 使用struct模块解码，更准确
        try:
            # 将32位整数转换为字节
            bytes_data = combined.to_bytes(4, byteorder='big')
            # 解码为浮点数
            float_value = struct.unpack('>f', bytes_data)[0]
            return float_value
        except:
            # 备用方法：手动解码
            # 符号位 (1位)
            sign = -1 if (combined >> 31) & 1 else 1
            
            # 指数位 (8位)
            exponent = (combined >> 23) & 0xFF
            
            # 尾数位 (23位)
            mantissa = combined & 0x7FFFFF
            
            # 特殊值处理
            if exponent == 0:
                if mantissa == 0:
                    return 0.0  # 零
                else:
                    # 非规格化数
                    return sign * (mantissa / (2.0 ** 23)) * (2.0 ** (-126))
            elif exponent == 0xFF:
                if mantissa == 0:
                    return float('inf') * sign  # 无穷大
                else:
                    return float('nan')  # NaN
            
            # 规格化数
            return sign * (1.0 + mantissa / (2.0 ** 23)) * (2.0 ** (exponent - 127))
    
    def validate_data(self, data):
        """验证数据有效性"""
        # 导入日志函数
        from utils.logger import error
        
        try:
            if data is None:
                return False
            
            if not isinstance(data, dict):
                error(f"validate_data: 数据不是字典: {type(data)}")
                return False
            
            # 直接访问字典键，避免使用.get()方法
            # 因为.get()方法可能被覆盖或有问题
            try:
                is_valid = data['is_valid']
            except KeyError:
                is_valid = False
            
            try:
                in_range = data['in_range']
            except KeyError:
                in_range = True
            
            # 确保值是布尔类型
            if not isinstance(is_valid, bool):
                is_valid = False
            if not isinstance(in_range, bool):
                in_range = True
            
            return bool(is_valid and in_range)
        except Exception as e:
            # 记录错误但不抛出异常
            error(f"validate_data异常: {e}, 数据类型: {type(data)}")
            return False
    
    def _get_fallback_data(self):
        """获取回退数据"""
        if self._last_valid_data:
            fallback_data = self._last_valid_data.copy()
            fallback_data['is_valid'] = False
            fallback_data['error_count'] = self._error_count
            fallback_data['timestamp'] = int(time.time())
            return fallback_data

class Int16DataProcessor(IDataProcessor):
    """16位有符号整数处理器"""
    
    def __init__(self, scale_factor=1, byte_order='big'):
        self.scale_factor = scale_factor
        self.byte_order = byte_order
        self._last_valid_data = None
        self._error_count = 0
    
    def process_sensor_data(self, raw_data):
        """处理16位有符号整数传感器数据"""
        try:
            if raw_data is None:
                self._error_count += 1
                return self._get_fallback_data()
            
            # 处理寄存器列表数据
            if isinstance(raw_data, list) and len(raw_data) >= 1:
                raw_value = raw_data[0]
                
                # 转换为有符号整数（Modbus寄存器是无符号的）
                if raw_value >= 0x8000:  # 如果最高位为1，表示负数
                    signed_value = raw_value - 0x10000
                else:
                    signed_value = raw_value
                
                # 应用缩放因子
                processed_value = int(round(signed_value * self.scale_factor))
                
                # 16位整数只需低16位，高16位为0
                low_word = processed_value & 0xFFFF
                high_word = 0
                
                processed_data = {
                    'raw_value': signed_value,
                    'display_value': signed_value / self.scale_factor if self.scale_factor != 1 else signed_value,
                    'processed_value': processed_value,
                    'low_word': low_word,
                    'high_word': high_word,
                    'is_valid': True,
                    'in_range': True,
                    'error_count': self._error_count
                }
                
                # 重置错误计数
                if self._error_count > 0:
                    self._error_count = 0
                
                self._last_valid_data = processed_data
                return processed_data
            
            else:
                self._error_count += 1
                return self._get_fallback_data()
                
        except Exception as e:
            print(f"处理有符号整数传感器数据时出错: {e}")
            self._error_count += 1
            return self._get_fallback_data()
    
    def validate_data(self, data):
        """验证数据有效性"""
        if data is None:
            return False
        
        if isinstance(data, dict):
            return data.get('is_valid', False)
        
        return True
    
    def _get_fallback_data(self):
        """获取回退数据"""
        if self._last_valid_data:
            fallback_data = self._last_valid_data.copy()
            fallback_data['is_valid'] = False
            fallback_data['error_count'] = self._error_count
            fallback_data['timestamp'] = int(time.time())
            return fallback_data

class Uint16DataProcessor(IDataProcessor):
    """16位无符号整数处理器"""
    
    def __init__(self, scale_factor=1, byte_order='big'):
        self.scale_factor = scale_factor
        self.byte_order = byte_order
        self._last_valid_data = None
        self._error_count = 0
    
    def process_sensor_data(self, raw_data):
        """处理16位整数传感器数据"""
        try:
            if raw_data is None:
                self._error_count += 1
                return self._get_fallback_data()
            
            # 处理寄存器列表数据
            if isinstance(raw_data, list) and len(raw_data) >= 1:
                raw_value = raw_data[0]
                
                # 应用缩放因子
                processed_value = int(round(raw_value * self.scale_factor))
                
                # 16位整数只需低16位，高16位为0
                low_word = processed_value & 0xFFFF
                high_word = 0
                
                processed_data = {
                    'raw_value': raw_value,
                    'display_value': raw_value / self.scale_factor if self.scale_factor != 1 else raw_value,
                    'processed_value': processed_value,
                    'low_word': low_word,
                    'high_word': high_word,
                    'is_valid': True,
                    'in_range': True,
                    'error_count': self._error_count
                }
                
                # 重置错误计数
                if self._error_count > 0:
                    self._error_count = 0
                
                self._last_valid_data = processed_data
                return processed_data
            
            else:
                self._error_count += 1
                return self._get_fallback_data()
                
        except Exception as e:
            print(f"处理整数传感器数据时出错: {e}")
            self._error_count += 1
            return self._get_fallback_data()
    
    def validate_data(self, data):
        """验证数据有效性"""
        if data is None:
            return False
        
        if isinstance(data, dict):
            return data.get('is_valid', False)
        
        return True
    
    def _get_fallback_data(self):
        """获取回退数据"""
        if self._last_valid_data:
            fallback_data = self._last_valid_data.copy()
            fallback_data['is_valid'] = False
            fallback_data['error_count'] = self._error_count
            fallback_data['timestamp'] = int(time.time())
            return fallback_data

class Uint32DataProcessor(IDataProcessor):
    """32位无符号整数处理器"""
    
    def __init__(self, scale_factor=1, word_order='ABCD'):
        self.scale_factor = scale_factor
        self.word_order = word_order.upper()
        self._last_valid_data = None
        self._error_count = 0
    
    def process_sensor_data(self, raw_data):
        """处理32位无符号整数传感器数据"""
        try:
            if raw_data is None:
                self._error_count += 1
                return self._get_fallback_data()
            
            # 处理寄存器列表数据
            if isinstance(raw_data, list) and len(raw_data) >= 2:
                reg_a = raw_data[0] if len(raw_data) > 0 else 0
                reg_b = raw_data[1] if len(raw_data) > 1 else 0
                
                # 根据字序组合32位整数
                combined = self._combine_words(reg_a, reg_b, self.word_order)
                
                # 应用缩放因子
                processed_value = int(round(combined * self.scale_factor))
                
                # 将整数拆分为高16位和低16位
                low_word = processed_value & 0xFFFF
                high_word = (processed_value >> 16) & 0xFFFF
                
                processed_data = {
                    'raw_value': combined,
                    'display_value': combined / self.scale_factor if self.scale_factor != 1 else combined,
                    'processed_value': processed_value,
                    'low_word': low_word,
                    'high_word': high_word,
                    'is_valid': True,
                    'in_range': True,
                    'error_count': self._error_count
                }
                
                # 重置错误计数
                if self._error_count > 0:
                    self._error_count = 0
                
                self._last_valid_data = processed_data
                return processed_data
            
            else:
                self._error_count += 1
                return self._get_fallback_data()
                
        except Exception as e:
            print(f"处理32位无符号整数传感器数据时出错: {e}")
            self._error_count += 1
            return self._get_fallback_data()
    
    def _combine_words(self, reg_a, reg_b, word_order):
        """根据字序组合两个16位寄存器为32位整数"""
        # 复用Float32DataProcessor中的组合方法
        processor = Float32DataProcessor()
        return processor._combine_words(reg_a, reg_b, word_order)
    
    def validate_data(self, data):
        """验证数据有效性"""
        if data is None:
            return False
        
        if isinstance(data, dict):
            return data.get('is_valid', False)
        
        return True
    
    def _get_fallback_data(self):
        """获取回退数据"""
        if self._last_valid_data:
            fallback_data = self._last_valid_data.copy()
            fallback_data['is_valid'] = False
            fallback_data['error_count'] = self._error_count
            fallback_data['timestamp'] = int(time.time())
            return fallback_data

class Int32DataProcessor(IDataProcessor):
    """32位有符号整数处理器"""
    
    def __init__(self, scale_factor=1, word_order='ABCD'):
        self.scale_factor = scale_factor
        self.word_order = word_order.upper()
        self._last_valid_data = None
        self._error_count = 0
    
    def process_sensor_data(self, raw_data):
        """处理32位有符号整数传感器数据"""
        try:
            if raw_data is None:
                self._error_count += 1
                return self._get_fallback_data()
            
            # 处理寄存器列表数据
            if isinstance(raw_data, list) and len(raw_data) >= 2:
                reg_a = raw_data[0] if len(raw_data) > 0 else 0
                reg_b = raw_data[1] if len(raw_data) > 1 else 0
                
                # 根据字序组合32位整数
                combined = self._combine_words(reg_a, reg_b, self.word_order)
                
                # 转换为有符号整数
                if combined >= 0x80000000:  # 如果最高位为1，表示负数
                    signed_value = combined - 0x100000000
                else:
                    signed_value = combined
                
                # 应用缩放因子
                processed_value = int(round(signed_value * self.scale_factor))
                
                # 将整数拆分为高16位和低16位
                low_word = processed_value & 0xFFFF
                high_word = (processed_value >> 16) & 0xFFFF
                
                processed_data = {
                    'raw_value': signed_value,
                    'display_value': signed_value / self.scale_factor if self.scale_factor != 1 else signed_value,
                    'processed_value': processed_value,
                    'low_word': low_word,
                    'high_word': high_word,
                    'is_valid': True,
                    'in_range': True,
                    'error_count': self._error_count
                }
                
                # 重置错误计数
                if self._error_count > 0:
                    self._error_count = 0
                
                self._last_valid_data = processed_data
                return processed_data
            
            else:
                self._error_count += 1
                return self._get_fallback_data()
                
        except Exception as e:
            print(f"处理32位有符号整数传感器数据时出错: {e}")
            self._error_count += 1
            return self._get_fallback_data()
    
    def _combine_words(self, reg_a, reg_b, word_order):
        """根据字序组合两个16位寄存器为32位整数"""
        # 复用Float32DataProcessor中的组合方法
        processor = Float32DataProcessor()
        return processor._combine_words(reg_a, reg_b, word_order)
    
    def validate_data(self, data):
        """验证数据有效性"""
        if data is None:
            return False
        
        if isinstance(data, dict):
            return data.get('is_valid', False)
        
        return True
    
    def _get_fallback_data(self):
        """获取回退数据"""
        if self._last_valid_data:
            fallback_data = self._last_valid_data.copy()
            fallback_data['is_valid'] = False
            fallback_data['error_count'] = self._error_count
            fallback_data['timestamp'] = int(time.time())
            return fallback_data
       

class Float64DataProcessor(IDataProcessor):
    """IEEE 754双精度浮点数处理器（64位）"""
    
    def __init__(self, scale_factor=1, word_order='ABCDEFGH'):
        self.scale_factor = scale_factor
        self.word_order = word_order.upper()
        self._last_valid_data = None
        self._error_count = 0
    
    def process_sensor_data(self, raw_data):
        """处理64位双精度浮点数传感器数据"""
        try:
            if raw_data is None:
                self._error_count += 1
                return self._get_fallback_data()
            
            # 处理寄存器列表数据（64位需要4个16位寄存器）
            if isinstance(raw_data, list) and len(raw_data) >= 4:
                # 根据字序组合64位整数
                combined = self._combine_words(raw_data, self.word_order)
                
                # 解码IEEE 754双精度浮点数
                float_value = self._decode_ieee754(combined)
                
                # 应用缩放因子转换为整数
                processed_value = int(round(float_value * self.scale_factor))
                
                # 将64位整数拆分为4个16位寄存器
                words = []
                for i in range(4):
                    word = (processed_value >> (16 * (3 - i))) & 0xFFFF
                    words.append(word)
                
                processed_data = {
                    'raw_value': float_value,
                    'display_value': float_value,
                    'processed_value': processed_value,
                    'low_word': words[0],
                    'high_word': words[1],
                    'word2': words[2],
                    'word3': words[3],
                    'is_valid': True,
                    'in_range': True,
                    'error_count': self._error_count
                }
                
                # 重置错误计数
                if self._error_count > 0:
                    self._error_count = 0
                
                self._last_valid_data = processed_data
                return processed_data
            
            else:
                self._error_count += 1
                return self._get_fallback_data()
                
        except Exception as e:
            print(f"处理双精度浮点数传感器数据时出错: {e}")
            self._error_count += 1
            return self._get_fallback_data()
    
    def _combine_words(self, registers, word_order):
        """根据字序组合4个16位寄存器为64位整数"""
        # 64位浮点数有8个字节，对应4个16位寄存器
        # 简化处理：只支持ABCDEFGH顺序（大端）
        if len(registers) < 4:
            return 0
        
        # 默认使用大端顺序：寄存器0高16位，寄存器1低16位，寄存器2高16位，寄存器3低16位
        combined = 0
        for i in range(4):
            combined = (combined << 16) | (registers[i] & 0xFFFF)
        return combined
    
    def _decode_ieee754(self, combined):
        """解码IEEE 754 64位双精度浮点数"""
        try:
            # 将64位整数转换为字节
            bytes_data = combined.to_bytes(8, byteorder='big')
            # 解码为双精度浮点数
            float_value = struct.unpack('>d', bytes_data)[0]
            return float_value
        except:
            # 备用方法：手动解码（简化版）
            # 符号位 (1位)
            sign = -1 if (combined >> 63) & 1 else 1
            
            # 指数位 (11位)
            exponent = (combined >> 52) & 0x7FF
            
            # 尾数位 (52位)
            mantissa = combined & 0xFFFFFFFFFFFFF
            
            # 特殊值处理
            if exponent == 0:
                if mantissa == 0:
                    return 0.0  # 零
                else:
                    # 非规格化数
                    return sign * (mantissa / (2.0 ** 52)) * (2.0 ** (-1022))
            elif exponent == 0x7FF:
                if mantissa == 0:
                    return float('inf') * sign  # 无穷大
                else:
                    return float('nan')  # NaN
            
            # 规格化数
            return sign * (1.0 + mantissa / (2.0 ** 52)) * (2.0 ** (exponent - 1023))
    
    def validate_data(self, data):
        """验证数据有效性"""
        if data is None:
            return False
        
        if isinstance(data, dict):
            return data.get('is_valid', False) and data.get('in_range', True)
        
        return False
    
    def _get_fallback_data(self):
        """获取回退数据"""
        if self._last_valid_data:
            fallback_data = self._last_valid_data.copy()
            fallback_data['is_valid'] = False
            fallback_data['error_count'] = self._error_count
            fallback_data['timestamp'] = int(time.time())
            return fallback_data

class BoolDataProcessor(IDataProcessor):
    """布尔类型处理器（用于线圈和离散输入）"""
    
    def __init__(self, scale_factor=1, bit_offset=0):
        self.scale_factor = scale_factor
        self.bit_offset = bit_offset  # 位偏移（0-15）
        self._last_valid_data = None
        self._error_count = 0
    
    def process_sensor_data(self, raw_data):
        """处理布尔类型传感器数据（线圈或离散输入）"""
        try:
            if raw_data is None:
                self._error_count += 1
                return self._get_fallback_data()
            
            # 处理寄存器列表数据（线圈/离散输入返回的是位列表）
            if isinstance(raw_data, list) and len(raw_data) > 0:
                # 如果是位列表，直接获取对应位的值
                if self.bit_offset < len(raw_data):
                    bit_value = raw_data[self.bit_offset]
                else:
                    bit_value = 0
                
                # 转换为布尔值
                bool_value = bool(bit_value)
                
                # 应用缩放因子（通常为1）
                processed_value = int(round(bool_value * self.scale_factor))
                
                # 布尔值只需低16位，高16位为0
                low_word = 1 if bool_value else 0
                high_word = 0
                
                processed_data = {
                    'raw_value': bool_value,
                    'display_value': bool_value,
                    'processed_value': processed_value,
                    'low_word': low_word,
                    'high_word': high_word,
                    'is_valid': True,
                    'in_range': True,
                    'error_count': self._error_count
                }
                
                # 重置错误计数
                if self._error_count > 0:
                    self._error_count = 0
                
                self._last_valid_data = processed_data
                return processed_data
            
            # 处理字节数据（Modbus返回的字节数组）
            elif isinstance(raw_data, bytes) and len(raw_data) > 0:
                # 计算字节索引和位索引
                byte_index = self.bit_offset // 8
                bit_index = self.bit_offset % 8
                
                if byte_index < len(raw_data):
                    byte_value = raw_data[byte_index]
                    bit_value = (byte_value >> bit_index) & 0x01
                else:
                    bit_value = 0
                
                bool_value = bool(bit_value)
                processed_value = int(round(bool_value * self.scale_factor))
                
                processed_data = {
                    'raw_value': bool_value,
                    'display_value': bool_value,
                    'processed_value': processed_value,
                    'low_word': 1 if bool_value else 0,
                    'high_word': 0,
                    'is_valid': True,
                    'in_range': True,
                    'error_count': self._error_count
                }
                
                if self._error_count > 0:
                    self._error_count = 0
                
                self._last_valid_data = processed_data
                return processed_data
            
            else:
                self._error_count += 1
                return self._get_fallback_data()
                
        except Exception as e:
            print(f"处理布尔类型传感器数据时出错: {e}")
            self._error_count += 1
            return self._get_fallback_data()
    
    def validate_data(self, data):
        """验证数据有效性"""
        if data is None:
            return False
        
        if isinstance(data, dict):
            return data.get('is_valid', False)
        
        return True
    
    def _get_fallback_data(self):
        """获取回退数据"""
        if self._last_valid_data:
            fallback_data = self._last_valid_data.copy()
            fallback_data['is_valid'] = False
            fallback_data['error_count'] = self._error_count
            fallback_data['timestamp'] = int(time.time())
            return fallback_data
  


class DefaultDataProcessor(IDataProcessor):
    """默认数据处理器"""
    
    def process_sensor_data(self, raw_data):
        """处理传感器数据"""
        return {
            'raw_value': raw_data,
            'is_valid': raw_data is not None
        }
    
    def validate_data(self, data):
        """验证数据有效性"""
        return data is not None

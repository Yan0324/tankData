"""
MicroPython日志管理模块
轻量级日志系统，支持文件记录和控制台输出
支持自动清理功能
"""

import time
import os


class MicroLogger:
    """MicroPython日志管理器"""
    
    def __init__(self, name: str = "ModbusGateway", log_file: str = "modbus.log", enable_file_logging: bool = False):
        self.name = name
        self.log_file = log_file
        self.enable_file_logging = enable_file_logging  # 控制是否启用文件记录
        
        if self.enable_file_logging:
            self.last_cleanup_time = 0
            self.cleanup_interval = 3600  # 1小时清理一次
            self.max_log_size = 100 * 1024  # 100KB
            self._ensure_log_file()
    
    def _ensure_log_file(self):
        """确保日志文件存在"""
        # 只有在启用文件记录时才创建文件
        if not self.enable_file_logging:
            return
            
        try:
            # 尝试创建或打开日志文件
            with open(self.log_file, 'a') as f:
                pass
        except:
            # 如果文件操作失败，使用内存日志
            pass
    
    def _check_and_cleanup_log(self):
        """检查并清理日志文件"""
        # 只有在启用文件记录时才执行清理
        if not self.enable_file_logging:
            return
            
        current_time = time.time()
        
        # 检查是否需要清理（每小时一次）
        if current_time - self.last_cleanup_time >= self.cleanup_interval:
            try:
                # 检查文件大小
                if os.path.exists(self.log_file):
                    file_size = os.stat(self.log_file)[6]  # 获取文件大小
                    
                    # 如果文件超过最大大小，清空文件
                    if file_size > self.max_log_size:
                        with open(self.log_file, 'w') as f:
                            f.write(f"=== 日志文件已清理 (原大小: {file_size} bytes) ===\n")
                        print(f"日志文件已清理，原大小: {file_size} bytes")
                
                self.last_cleanup_time = current_time
                
            except Exception as e:
                # 清理失败不影响正常日志记录
                print(f"日志清理失败: {e}")
    
    def _write_log(self, level: str, message: str):
        """写入日志到文件和控制台"""
        timestamp = time.localtime()
        time_str = "{:04d}-{:02d}-{:02d} {:02d}:{:02d}:{:02d}".format(
            timestamp[0], timestamp[1], timestamp[2],
            timestamp[3], timestamp[4], timestamp[5]
        )
        
        log_entry = f"{time_str} - {self.name} - {level} - {message}"
        
        # 输出到控制台（类似print但更专业）
        print(log_entry)
        
        # 只有在启用文件记录时才写入文件
        if self.enable_file_logging:
            # 检查是否需要清理日志
            self._check_and_cleanup_log()
            
            # 写入到文件
            try:
                with open(self.log_file, 'a') as f:
                    f.write(log_entry + '\n')
            except:
                # 文件写入失败时忽略，至少保证控制台输出
                pass
    
    def debug(self, message: str):
        """调试级别日志"""
        self._write_log("DEBUG", message)
    
    def info(self, message: str):
        """信息级别日志"""
        self._write_log("INFO", message)
    
    def warning(self, message: str):
        """警告级别日志"""
        self._write_log("WARNING", message)
    
    def error(self, message: str):
        """错误级别日志"""
        self._write_log("ERROR", message)
    
    def success(self, message: str):
        """成功信息"""
        self._write_log("SUCCESS", f"✅ {message}")
    
    def failure(self, message: str):
        """失败信息"""
        self._write_log("FAILURE", f"❌ {message}")
    
    def connection(self, message: str):
        """连接相关日志"""
        self._write_log("CONNECTION", f"🔌 {message}")
    
    def data(self, message: str):
        """数据相关日志"""
        self._write_log("DATA", f"📊 {message}")
    
    def network(self, message: str):
        """网络相关日志"""
        self._write_log("NETWORK", f"🌐 {message}")
    
    def sensor(self, message: str):
        """传感器相关日志"""
        self._write_log("SENSOR", f"📡 {message}")
    
    def modbus(self, message: str):
        """Modbus协议相关日志"""
        self._write_log("MODBUS", f"🔧 {message}")


# 全局日志实例
_logger_instance = None


def get_logger(name: str = "ModbusGateway") -> MicroLogger:
    """获取日志管理器实例"""
    global _logger_instance
    if _logger_instance is None:
        _logger_instance = MicroLogger(name, enable_file_logging=False)  # 默认不启用文件记录
    return _logger_instance


# 便捷函数
def debug(msg: str):
    get_logger().debug(msg)

def info(msg: str):
    get_logger().info(msg)

def warning(msg: str):
    get_logger().warning(msg)

def error(msg: str):
    get_logger().error(msg)

def success(msg: str):
    get_logger().success(msg)

def failure(msg: str):
    get_logger().failure(msg)

def connection(msg: str):
    get_logger().connection(msg)

def data(msg: str):
    get_logger().data(msg)

def network(msg: str):
    get_logger().network(msg)

def sensor(msg: str):
    get_logger().sensor(msg)

def modbus(msg: str):
    get_logger().modbus(msg)

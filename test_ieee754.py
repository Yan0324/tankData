"""
IEEE 754 32位浮点数解码测试
专门测试报文 010304400BF0DF9BA9 的解码
"""

def decode_ieee754(combined):
    """解码IEEE 754 32位浮点数"""
    # IEEE 754 32位浮点数解码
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

def test_hex_string(hex_string):
    """测试16进制字符串解码"""
    print(f"测试报文: {hex_string}")
    
    # 解析报文
    # 010304400BF0DF9BA9
    # 01: 从站地址
    # 03: 功能码
    # 04: 字节数
    # 400BF0DF: 数据部分
    # 9BA9: CRC
    
    data_part = hex_string[6:14]  # 提取数据部分 400BF0DF
    print(f"数据部分: {data_part}")
    
    # 将16进制字符串转换为整数
    combined = int(data_part, 16)
    print(f"32位整数: {combined:08X}")
    
    # 解码为浮点数
    float_value = decode_ieee754(combined)
    print(f"解码结果: {float_value}")
    
    # 尝试不同的字节序
    # 将数据部分拆分为两个16位寄存器
    high_word = int(data_part[0:4], 16)  # 400B
    low_word = int(data_part[4:8], 16)   # F0DF
    
    print(f"高16位: {high_word:04X}")
    print(f"低16位: {low_word:04X}")
    
    # 方法1: 高16位在前，低16位在后
    combined1 = (high_word << 16) | low_word
    float1 = decode_ieee754(combined1)
    print(f"方法1 (高前低后): {combined1:08X} -> {float1}")
    
    # 方法2: 低16位在前，高16位在后
    combined2 = (low_word << 16) | high_word
    float2 = decode_ieee754(combined2)
    print(f"方法2 (低前高后): {combined2:08X} -> {float2}")
    
    # 方法3: 字节交换
    # 400BF0DF 的字节顺序可能是 F0DF400B
    swapped = int(data_part[4:8] + data_part[0:4], 16)
    float3 = decode_ieee754(swapped)
    print(f"方法3 (字节交换): {swapped:08X} -> {float3}")
    
    return float1, float2, float3

# 测试您的报文
if __name__ == "__main__":
    hex_string = "010304400BF0DF9BA9"
    result1, result2, result3 = test_hex_string(hex_string)
    
    print("\n" + "="*50)
    print("分析结果:")
    print(f"方法1 (高前低后): {result1}")
    print(f"方法2 (低前高后): {result2}")
    print(f"方法3 (字节交换): {result3}")
    
    # 检查哪个结果接近2.186
    target = 2.186
    print(f"\n目标值: {target}")
    for i, result in enumerate([result1, result2, result3], 1):
        diff = abs(result - target)
        print(f"方法{i} 差异: {diff}")

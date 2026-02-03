#!/usr/bin/env python3
# 创建更复杂的测试图片

import struct
import zlib

def create_pattern_png(filepath, width=400, height=400, pattern_type=0):
    """创建带有不同图案的 PNG"""
    def png_chunk(chunk_type, data):
        chunk = chunk_type + data
        crc = zlib.crc32(chunk) & 0xffffffff
        return struct.pack(">I", len(data)) + chunk + struct.pack(">I", crc)

    # IHDR
    ihdr_data = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    ihdr = png_chunk(b'IHDR', ihdr_data)

    # 创建不同图案
    raw_data = b''
    for y in range(height):
        raw_data += b'\x00'  # filter byte
        for x in range(width):
            if pattern_type == 0:  # 红色渐变
                r = int(255 * x / width)
                g = 0
                b = 0
            elif pattern_type == 1:  # 蓝色对角线
                r = 0
                g = int(128 * y / height)
                b = int(255 * (x + y) / (width + height))
            elif pattern_type == 2:  # 绿色棋盘格
                checker = ((x // 50) + (y // 50)) % 2
                r = 0
                g = 200 if checker else 100
                b = 50 if checker else 150
            elif pattern_type == 3:  # 紫色圆形图案
                cx, cy = width // 2, height // 2
                dist = ((x - cx) ** 2 + (y - cy) ** 2) ** 0.5
                r = int(255 * (1 - dist / (width // 2)))
                g = 0
                b = int(200 * (dist / (width // 2)))
            else:  # 随机噪点风格
                import random
                random.seed(x * y)
                r = random.randint(0, 255)
                g = random.randint(0, 255)
                b = random.randint(0, 255)
            
            r = max(0, min(255, r))
            g = max(0, min(255, g))
            b = max(0, min(255, b))
            raw_data += bytes([r, g, b])

    compressed = zlib.compress(raw_data)
    idat = png_chunk(b'IDAT', compressed)
    iend = png_chunk(b'IEND', b'')

    with open(filepath, 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n')
        f.write(ihdr)
        f.write(idat)
        f.write(iend)

    print(f"Created: {filepath} (pattern {pattern_type})")

if __name__ == "__main__":
    # 禁止图片 - 红色渐变
    create_pattern_png("app/banned_avatars/banned_pattern.png", 400, 400, 0)
    # 测试图片 - 不同图案
    create_pattern_png("data/test_blue_diagonal.png", 400, 400, 1)
    create_pattern_png("data/test_green_checker.png", 400, 400, 2)
    create_pattern_png("data/test_purple_circle.png", 400, 400, 3)
    print("Done!")

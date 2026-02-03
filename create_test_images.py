#!/usr/bin/env python3
# 创建测试图片 - 使用纯 Python 方式

def create_simple_png(filepath, width=400, height=400, r=255, g=0, b=0):
    """创建一个简单的 PNG 图片"""
    # PNG 文件格式 - 极简实现
    import struct
    import zlib

    def png_chunk(chunk_type, data):
        chunk = chunk_type + data
        crc = zlib.crc32(chunk) & 0xffffffff
        return struct.pack(">I", len(data)) + chunk + struct.pack(">I", crc)

    # IHDR chunk
    ihdr_data = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    ihdr = png_chunk(b'IHDR', ihdr_data)

    # IDAT chunk - 创建纯色图片
    raw_data = b''
    for y in range(height):
        raw_data += b'\x00'  # filter byte
        for x in range(width):
            raw_data += bytes([r, g, b])

    compressed = zlib.compress(raw_data)
    idat = png_chunk(b'IDAT', compressed)

    # IEND chunk
    iend = png_chunk(b'IEND', b'')

    # Write file
    with open(filepath, 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n')
        f.write(ihdr)
        f.write(idat)
        f.write(iend)

    print(f"Created: {filepath} ({width}x{height})")

if __name__ == "__main__":
    # 创建禁止图片 (红色)
    create_simple_png("app/banned_avatars/test_banned.png", 400, 400, 255, 0, 0)
    # 创建安全图片 (绿色)
    create_simple_png("data/test_safe.png", 400, 400, 0, 255, 0)
    # 创建另一个测试图片 (蓝色)
    create_simple_png("data/test_normal.png", 400, 400, 0, 0, 255)
    print("Done!")

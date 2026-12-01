"""Read the TXT and BNR entries of a local WA2 KCAP script archive."""

import struct


class Archive:
    def __init__(self, path):
        self.data = path.read_bytes()
        if len(self.data) < 16 or self.data[:4] != b"KCAP":
            raise ValueError("请选择 KCAP 格式的日文 script.pak")
        count, = struct.unpack_from("<I", self.data, 12)
        end = 16 + 44 * count
        if end > len(self.data):
            raise ValueError("KCAP 目录不完整")
        self.entries = {}
        for pos in range(16, end, 44):
            flag, name, _, _, start, length = struct.unpack_from("<I24s4I", self.data, pos)
            name = name.rstrip(b"\0").decode("cp932").lower()
            if name in self.entries or start + length > len(self.data) or start < end:
                raise ValueError("无效的 KCAP 目录项")
            self.entries[name] = flag, start, length

    def read(self, name):
        flag, start, length = self.entries[name]
        entry = self.data[start:start + length]
        if not flag:
            return entry
        if length < 8:
            raise ValueError("压缩条目缺少头部")
        packed, size = struct.unpack_from("<II", entry)
        limit = length if packed + 8 == length else packed
        if not 8 <= limit <= length or size > 32 * 1024 * 1024:
            raise ValueError("不支持的剧本条目长度")
        ring = bytearray(b" " * 4078 + bytes(18))
        written, pos = 4078, 8
        output = bytearray()
        while len(output) < size:
            if pos >= limit:
                raise ValueError("压缩剧本提前结束")
            flags = entry[pos]
            pos += 1
            for bit in range(8):
                if len(output) == size:
                    break
                if pos >= limit:
                    raise ValueError("不完整的压缩数据")
                first = entry[pos]
                pos += 1
                if flags & (1 << bit):
                    output.append(first)
                    ring[written & 4095] = first
                    written += 1
                    continue
                if pos >= limit:
                    raise ValueError("不完整的回溯数据")
                second = entry[pos]
                pos += 1
                offset = first | ((second & 240) << 4)
                run = (second & 15) + 3
                if len(output) + run > size:
                    raise ValueError("解压数据超出条目长度")
                for n in range(run):
                    value = ring[(offset + n) & 4095]
                    output.append(value)
                    ring[written & 4095] = value
                    written += 1
        return bytes(output)

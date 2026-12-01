"""Reader for the LZO-compressed BGDATA v2 dataset distributed with practice 3."""

import ctypes
import ctypes.util
from pathlib import Path
from struct import Struct, unpack_from
from zipfile import ZipFile

UINT16 = Struct("<H")
UINT32 = Struct("<I")
ROW_COUNT = Struct("<Q")
ROW_FIELDS = Struct("<4q3d")
FIELDS = ("code", "client", "item", "group", "quantity", "amount", "date_serial")


def read_input(path):
    if path.suffix.lower() != ".zip":
        return path.read_bytes()
    with ZipFile(path) as archive:
        matches = [name for name in archive.namelist()
                   if Path(name).name == "transactions_diy.lgd"]
        if len(matches) != 1:
            raise ValueError("В архиве должен быть один файл transactions_diy.lgd")
        return archive.read(matches[0])


def packed_size(data, position):
    value, = UINT16.unpack_from(data, position)
    position += 2
    if value & 0x8000:
        high, = UINT16.unpack_from(data, position)
        value = (value & 0x7fff) + (high << 15)
        position += 2
    return value, position


def decompress(data):
    if data[:16] != b"BGDATA\x02\x00\x02\x00\x01\x00\x00\x00\x00\x00":
        raise ValueError("Ожидается исходный transactions_diy.lgd (BGDATA v2 / LZO)")
    library = ctypes.util.find_library("lzo2")
    if not library:
        raise RuntimeError("Установите liblzo2 или запустите расчёт из CSV")
    lzo = ctypes.CDLL(library).lzo1x_decompress_safe
    lzo.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_void_p,
                    ctypes.POINTER(ctypes.c_size_t), ctypes.c_void_p]
    lzo.restype = ctypes.c_int
    position = 16
    result = bytearray()
    while position < len(data):
        compressed_size, start = packed_size(data, position)
        end = start + compressed_size
        size, start = packed_size(data, start)
        if not start < end <= len(data) or not 0 < size <= 131072:
            raise ValueError("Повреждён заголовок блока LGD")
        # The file stores LZO blocks without the end-of-stream marker.
        block = data[start:end] + b"\x11\x00\x00"
        output = ctypes.create_string_buffer(size)
        output_size = ctypes.c_size_t(size)
        if lzo(block, len(block), output, ctypes.byref(output_size), None) or output_size.value != size:
            raise ValueError("Не удалось распаковать блок LGD")
        result.extend(output.raw)
        position = end
    return result


def transactions(path):
    data = decompress(read_input(path))
    header_size, count = unpack_from("<II", data)
    if header_size != 307 or count != 7:
        raise ValueError("Структура LGD отличается от файла практики №3")
    for marker in ("TrDte", "Code", "ClientID", "Item", "ItemGroup", "Quantity", "Amount"):
        if marker.encode("utf-16-le") not in data[:header_size + 5]:
            raise ValueError(f"В заголовке LGD отсутствует поле {marker}")

    expected, = ROW_COUNT.unpack_from(data, header_size + 5)
    position = header_size + 13
    for _ in range(expected):
        size, = UINT32.unpack_from(data, position)
        start = position + 4
        end = start + size
        if size < ROW_FIELDS.size or end > len(data):
            raise ValueError("Некорректная длина записи LGD")
        code, client, item, group, quantity, amount, date = ROW_FIELDS.unpack_from(data, start)
        strings = []
        for offset in (code, client, item, group):
            if offset == -1:
                strings.append(None)
                continue
            field = start + offset
            if offset < ROW_FIELDS.size or field + 4 > end:
                raise ValueError("Некорректное смещение строки LGD")
            length, = UINT32.unpack_from(data, field)
            if field + 4 + length * 2 > end:
                raise ValueError("Некорректная длина строки LGD")
            strings.append(data[field + 4:field + 4 + length * 2].decode("utf-16-le"))
        yield (*strings, quantity, amount, date)
        position = end
    if position != len(data):
        raise ValueError("Число записей LGD не совпало с заголовком")

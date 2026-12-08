from struct import Struct

from .extent import PAGE, PAGES
from .wire_crc import TRAILER

MAGIC = b'RST1'
HEADER = Struct('<4sIBBHI')
STRIP = Struct('<BBI')
RAW = 0
REPEAT = 1


def layout(frame):
    magic, block, count, flags, reserved, body_size = HEADER.unpack_from(frame)
    body_end = HEADER.size + body_size
    order_end = body_end + count
    used = order_end + TRAILER.size
    if (magic != MAGIC or count > PAGES or flags or reserved
            or ((used + PAGE - 1) // PAGE) * PAGE != len(frame)):
        raise ValueError('bad strip envelope')
    strips = []
    identities = set()
    total = 0
    pos = HEADER.size
    for _ in range(count):
        if pos + STRIP.size > body_end:
            raise ValueError('short strip header')
        identity, mode, samples = STRIP.unpack_from(frame, pos)
        pos += STRIP.size
        if identity in identities or mode not in (RAW, REPEAT) or not samples:
            raise ValueError('bad strip descriptor')
        total += samples
        end = pos + (2 * samples if mode == RAW else 2)
        if end > body_end or 2 * total > PAGES * PAGE:
            raise ValueError('strip out of bounds')
        identities.add(identity)
        strips.append((identity, mode, samples, pos))
        pos = end
    order = tuple(frame[body_end:order_end])
    if pos != body_end or set(order) != identities:
        raise ValueError('bad strip order')
    return block, total, strips, order

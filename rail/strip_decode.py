from .counts import signed_counts
from .measurement import Extremes
from .strip_format import RAW, layout
from .wire_crc import verify


def prepare(frame, arena):
    block, count, strips, _ = layout(frame)
    sealed = verify(frame)
    samples = bytearray()
    for _, mode, size, start in strips:
        if mode == RAW:
            samples.extend(frame[start:start + 2 * size])
        else:
            samples.extend(bytes(frame[start:start + 2]) * size)
    extremes = Extremes()
    extremes.add(signed_counts(samples))
    arena.write(0, samples)
    return extremes.receipt(block), sealed

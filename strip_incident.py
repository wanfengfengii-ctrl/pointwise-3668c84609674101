import json
import random
from struct import Struct
import tracemalloc
from zlib import crc32

from rail.extent import PAGE
from rail.measurement import Receipt
from rail.strip_station import StripStation

MARKER = 'RAIL_STRIP_BOARD_MISMATCH'
HEADER = Struct('<4sIBBHI')
ROW = Struct('<BBI')


def make_frame(block, rows, order):
    body = b''.join(ROW.pack(identity, mode, size) + data
                    for identity, mode, size, data in rows)
    head = HEADER.pack(b'RST1', block, len(rows), 0, 0, len(body))
    data = bytearray(head + body + bytes(order))
    data.extend(bytes((-(len(data) + 4)) % PAGE))
    data.extend(crc32(data).to_bytes(4, 'little'))
    return data


def near_full():
    band_size = 245760
    rng = random.Random(912)
    a = b'\x0b\x00\x00\x80' + rng.randbytes(band_size - 4)
    b = b'\x16\x00\xff\x7f' + rng.randbytes(band_size - 4)
    c = b'\xf9\xff'
    wire = make_frame(41, ((3, 1, 16380, c), (1, 0, band_size // 2, a),
                           (2, 0, band_size // 2, b)), (1, 2, 3))
    return wire, a + b + c * 16380


class BoardLog:
    def __init__(self):
        self.expected = memoryview(b'')
        self.first = None
        self.matches = False
        self.calls = 0

    def take(self, view):
        self.calls += 1
        self.matches = view == self.expected
        self.first = int.from_bytes(view[:2], 'little', signed=True) if view else None


def send(station, wire, pages, log, stride=32749, extra_cuts=()):
    if not station.begin(pages):
        raise RuntimeError('fixture transfer unexpectedly busy')
    view = memoryview(wire)
    marks = (1, 15, 17, 23)
    stops = sorted({*marks, *extra_cuts, *range(marks[-1] + stride, len(view), stride),
                    len(view) - 1, len(view)})
    sent = 0
    paused = None
    initial = log.calls
    for stop in stops:
        if sent < stop <= len(view):
            station.feed(bytes(view[sent:stop]))
            sent = stop
        if stop == 17:
            paused = not station.board.ready and initial == log.calls
    station.board.sent()
    before_finish = log.calls - initial
    receipt = station.finish()
    return receipt, paused, before_finish


def incident(stride=32749):
    wire, expected = near_full()
    bad = bytearray(wire)
    bad[-1] ^= 1
    log = BoardLog()
    log.expected = memoryview(expected)
    station = StripStation(log.take)
    order_cut = HEADER.size + 3 * ROW.size + 2 + 2 * 245760 + 1
    rejected, paused_bad, bad_before_finish = send(station, bad, 8, log, stride, (order_cut,))
    bad_reads = log.calls
    bad_ready = station.board.ready
    tracemalloc.start()
    try:
        receipt, paused_good, good_before_finish = send(station, wire, 8, log, stride, (order_cut,))
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    return {'rejected_bad': rejected is None, 'paused_bad': paused_bad,
            'bad_reads': bad_reads, 'bad_ready': bad_ready, 'bad_before_finish': bad_before_finish,
            'paused_good': paused_good, 'good_reads': log.calls - bad_reads,
            'good_before_finish': good_before_finish, 'good_first': log.first,
            'good_raw': log.matches, 'good_receipt': receipt == Receipt(41, len(expected) // 2, 65535),
            'peak_traced_bytes': peak}


def main():
    report = incident()
    print(json.dumps(report, sort_keys=True))
    bad_read = report['rejected_bad'] and report['bad_reads'] > 0
    wrong_order = report['good_receipt'] and report['good_reads'] == 1 and not report['good_raw']
    if bad_read or wrong_order:
        observed = [label for label, hit in (('read-rejected', bad_read), ('wrong-order', wrong_order)) if hit]
        print(MARKER, ','.join(observed))
        return 1
    good = (report['rejected_bad'] and report['paused_bad'] and report['paused_good']
            and not report['bad_ready'] and report['bad_reads'] == 0 and report['good_raw']
            and report['good_receipt'] and report['good_reads'] == 1)
    return 0 if good else 1


if __name__ == '__main__':
    raise SystemExit(main())

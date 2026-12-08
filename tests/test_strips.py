import unittest
from struct import pack_into
from zlib import crc32

from rail.extent import PAGE
from rail.measurement import Receipt
from rail.strip_station import StripStation
from strip_incident import BoardLog, incident, make_frame, send


class NormalStrips(unittest.TestCase):
    def test_literal_then_repeat_in_arrival_order(self):
        log = BoardLog()
        station = StripStation(log.take)
        log.expected = memoryview(b'\xfe\xff\x03\x00\x03\x00')
        wire = make_frame(7, ((1, 0, 1, b'\xfe\xff'), (2, 1, 2, b'\x03\x00')), (1, 2))
        receipt, paused, _ = send(station, wire, 1, log)
        self.assertTrue(paused)
        self.assertEqual(receipt, Receipt(7, 3, 5))
        self.assertEqual(log.calls, 1)
        self.assertTrue(log.matches)

    def test_empty_is_one_delivery_with_missing_peak(self):
        log = BoardLog()
        station = StripStation(log.take)
        receipt, _, _ = send(station, make_frame(8, (), ()), 1, log)
        self.assertEqual(receipt, Receipt(8, 0, None))
        self.assertEqual(log.calls, 1)
        self.assertTrue(log.matches)


class StripHandoff(unittest.TestCase):
    def test_rejected_then_reordered_across_full_fragments(self):
        result = incident(PAGE)
        self.assertTrue(result['paused_bad'] and result['paused_good'], result)
        self.assertTrue(result['rejected_bad'], result)
        self.assertEqual((result['bad_reads'], result['bad_ready']), (0, False), result)
        self.assertEqual(result['good_reads'], 1, result)
        self.assertTrue(result['good_raw'] and result['good_receipt'], result)

    def test_malformed_envelopes_do_not_start_board(self):
        log = BoardLog()
        station = StripStation(log.take)
        sample = b'\xff\xff'
        log.expected = memoryview(sample)
        good = make_frame(9, ((1, 0, 1, sample),), (1,))
        duplicate = make_frame(9, ((1, 0, 1, sample), (1, 1, 1, sample)), (1, 1))
        missing = make_frame(9, ((1, 0, 1, sample),), (2,))
        cases = {'duplicate': duplicate, 'missing': missing, 'short': good[:-1],
                 'long': good + b'x', 'expansion': make_frame(9, ((1, 1, 262145, sample),), (1,))}
        for name, offset, value in (('magic', 0, 0), ('flags', 9, 1), ('mode', 17, 2),
                                    ('body-length', 12, 0xff)):
            data = bytearray(good)
            data[offset] = value
            pack_into('<I', data, len(data) - 4, crc32(memoryview(data)[:-4]))
            cases[name] = data
        for name, wire in cases.items():
            with self.subTest(name=name):
                calls = log.calls
                receipt, _, _ = send(station, wire, 1, log)
                self.assertIsNone(receipt)
                self.assertEqual(log.calls, calls)
                self.assertFalse(station.board.ready)
                receipt, _, _ = send(station, good, 1, log)
                self.assertEqual(receipt, Receipt(9, 1, 0))
                self.assertEqual(log.calls, calls + 1)
                self.assertTrue(log.matches)

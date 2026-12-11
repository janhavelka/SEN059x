#!/usr/bin/env python3
"""Offline unittest of CRC/reference RTU vectors, no external dependencies."""
from pathlib import Path
from contextlib import redirect_stdout
import csv
import importlib.util
import io
import sys
import unittest
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'examples' / 'python' / 'sen059x_probe.py'
spec = importlib.util.spec_from_file_location('sen059x_probe', SRC)
sensor = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sensor)


class TestVendorVectors(unittest.TestCase):
    def test_every_vector_crc(self):
        vectors = ROOT / 'docs' / 'reference' / 'protocol' / 'modbus_vectors.csv'
        with vectors.open(encoding='utf-8', newline='') as fp:
            rows = list(csv.DictReader(fp))
        self.assertGreaterEqual(len(rows), 6)
        for row in rows:
            with self.subTest(case=row['case']):
                for field in ('request_hex', 'response_hex'):
                    frame = bytes.fromhex(row[field])
                    self.assertGreaterEqual(len(frame), 5)
                    crc = sensor.crc16_modbus(frame[:-2])
                    self.assertEqual((frame[-2], frame[-1]), (crc & 255, crc >> 8))

    def test_direct_read_requests(self):
        self.assertEqual(sensor.make_read(1, 0x0101), bytes.fromhex('01 03 01 01 00 01 D4 36'))
        self.assertEqual(sensor.make_read(1, 0x0102), bytes.fromhex('01 03 01 02 00 01 24 36'))

    def test_reject_broadcast(self):
        for val in (0, 248, 255):
            with self.assertRaises(ValueError):
                sensor.make_read(val, 0x0101)

    def test_vendor_address_typo(self):
        correct = bytes.fromhex('01 06 02 00 00 05 48 71')
        self.assertEqual(sensor.with_crc(correct[:-2]), correct)
        self.assertEqual(len(correct), 8)


class BenchPort:
    """Nonblocking serial port delivering chunks at specified transaction times."""

    def __init__(self, arrivals=(), baudrate=115200):
        self.arrivals = list(arrivals)
        self.baudrate = baudrate
        self.now = 0.0
        self.buffer = bytearray()
        self.written = []
        self.write_time = 0.0
        self.write_count = 8

    @property
    def in_waiting(self):
        while self.arrivals and self.arrivals[0][0] <= self.now:
            self.buffer.extend(self.arrivals.pop(0)[1])
        return len(self.buffer)

    def read(self, count):
        size = min(count, self.in_waiting)
        chunk = bytes(self.buffer[:size])
        del self.buffer[:size]
        return chunk

    def write(self, data):
        self.now += self.write_time
        self.written.append(data)
        return self.write_count

    def sleep(self, duration):
        self.now += duration


class TestBenchTransactions(unittest.TestCase):
    def read(self, port, timeout=0.1, *, trace=None):
        with patch.object(sensor.time, 'monotonic', lambda: port.now), patch.object(
                sensor.time, 'sleep', port.sleep):
            return sensor.read_register(port, 1, 0x0101, timeout, trace=trace)

    def test_fragmented_response_and_slow_baud_frame_gap(self):
        frame = bytes.fromhex('01 03 02 02 EF F8 A8')
        port = BenchPort([(0.012, frame[:4]), (0.016, frame[4:])], baudrate=4800)
        self.assertEqual(self.read(port), 751)
        self.assertEqual(port.written, [bytes.fromhex('01 03 01 01 00 01 D4 36')])
        self.assertGreaterEqual(port.now - 0.016, 3.5 * 10 / 4800)

    def test_trailing_byte_rejects_valid_prefix(self):
        frame = bytes.fromhex('01 03 02 02 EF F8 A8')
        port = BenchPort([(0.005, frame), (0.006, b'\xff')])
        with self.assertRaisesRegex(ValueError, 'Overlong'):
            self.read(port)

    def test_usb_split_at_fast_baud_uses_relative_timeout(self):
        frame = bytes.fromhex('01 03 02 02 EF F8 A8')
        port = BenchPort([(100.001, frame[:2]), (100.021, frame[2:])])
        port.now = 100.0
        with patch.object(sensor.time, 'monotonic', lambda: port.now), patch.object(
                sensor.time, 'sleep', port.sleep):
            self.assertEqual(sensor.read_response(port, 1, timeout_seconds=0.05), 751)

    def test_fragmented_exception_and_trailing_byte(self):
        frame = sensor.with_crc(bytes.fromhex('01 83 02'))
        for suffix, message in ((b'', 'exception code 0x02'), (b'\xff', 'Overlong')):
            port = BenchPort([(0.003, frame[:1]), (0.020, frame[1:]),
                              (0.021, suffix)])
            with self.subTest(suffix=suffix), self.assertRaisesRegex(ValueError, message):
                self.read(port)

    def test_validate_exception_crc_and_address_before_code(self):
        for frame, message in (
                (sensor.with_crc(bytes.fromhex('01 83 02')), 'exception code 0x02'),
                (sensor.with_crc(bytes.fromhex('02 83 02')), 'Wrong address'),
                (bytes.fromhex('01 83 02 00 00'), 'Bad CRC')):
            with self.subTest(frame=frame), self.assertRaisesRegex(ValueError, message):
                self.read(BenchPort([(0.005, frame)]))

    def test_malformed_normal_replies(self):
        for payload, message in (
                ('01 03 01 02 EF', 'Unexpected data length'),
                ('01 04 02 02 EF', 'Unexpected response header')):
            frame = sensor.with_crc(bytes.fromhex(payload))
            with self.subTest(payload=payload), self.assertRaisesRegex(ValueError, message):
                self.read(BenchPort([(0.005, frame)]))

    def test_truncated_response_waits_for_deadline(self):
        port = BenchPort([(0.003, bytes.fromhex('01 03 02 02 EF'))])
        with self.assertRaises(TimeoutError):
            self.read(port, timeout=0.030)
        self.assertAlmostEqual(port.now, 0.030)

    def test_timeout_includes_write_and_frame_completion(self):
        frame = bytes.fromhex('01 03 02 02 EF F8 A8')
        for at in (0.0095, 0.014):
            port = BenchPort([(at, frame)])
            port.write_time = 0.008
            with self.subTest(at=at), self.assertRaises(TimeoutError):
                self.read(port, timeout=0.01)

    def test_reject_stale_data_and_partial_write(self):
        port = BenchPort([(0, bytes.fromhex('01 03 02 02 EF F8 A8'))])
        with self.assertRaisesRegex(ValueError, 'before request'):
            self.read(port)
        self.assertFalse(port.written)
        port = BenchPort()
        port.write_count = 6
        with self.assertRaisesRegex(OSError, 'Incomplete request write'):
            self.read(port)

    def test_trace_records_real_prefix_and_observed_response(self):
        request = bytes.fromhex('01 03 01 01 00 01 D4 36')
        frame = bytes.fromhex('01 03 02 02 EF F8 A8')
        cases = (
            ('valid', [(0.01, frame[:3]), (0.02, frame[3:])], 8, None, frame),
            ('bad CRC', [(0.01, frame[:-1] + b'\x00')], 8, ValueError, frame[:-1] + b'\x00'),
            ('overlong', [(0.01, frame + b'\xff' * 8)], 8, ValueError, frame + b'\xff'),
            ('incomplete', [(0.01, frame[:5])], 8, TimeoutError, frame[:5]),
            ('no response', [], 8, TimeoutError, b''),
            ('short write', [], 6, OSError, None),
        )
        for label, arrivals, write_count, error, observed in cases:
            with self.subTest(case=label):
                port = BenchPort(arrivals)
                port.write_count = write_count
                records = []

                if error is None:
                    self.assertEqual(self.read(port, trace=records), 751)
                else:
                    with self.assertRaises(error):
                        self.read(port, trace=records)
                expected = [('TX accepted', request[:write_count])]
                if observed is not None:
                    expected.append(('RX observed', observed))
                self.assertEqual(records, expected)


class TestProbePresentation(unittest.TestCase):
    def test_model_boundaries_and_temperature_quality(self):
        for model, minimum, maximum in (('SEN0591', 20, 3000), ('SEN0592', 30, 5000)):
            for mode in ('processed', 'realtime'):
                with self.subTest(model=model, mode=mode):
                    for valid in (minimum, maximum):
                        self.assertEqual(sensor.format_measurement(model, mode, valid), f'{valid} mm')
                    for invalid in (minimum - 1, maximum + 1, 0xFFFE, 0xFFFF):
                        self.assertEqual(sensor.format_measurement(model, mode, invalid),
                                         'out-of-profile distance')
            for word, temperature in ((0, '0.0 °C'), (300, '30.0 °C'), (650, '65.0 °C'),
                                      (299, 'unexpected temperature quantization'),
                                      (651, 'ambiguous temperature'), (0xFFFF, 'ambiguous temperature')):
                self.assertEqual(sensor.format_measurement(model, 'temperature', word), temperature)
            for word in (0, 28750, 40000, 0xFFFC, 0xFFFF):
                self.assertEqual(sensor.format_measurement(model, 'echo', word), f'{word} us')

    def test_status_word_matrix(self):
        # Only the SEN0592 bench rows (real-time and echo 0xFFFD) report no target. Echo
        # 0xFFFD and 0xFFFE are status words elsewhere; distances keep their rating check.
        cases = {
            ('SEN0592', 'realtime', 0xFFFD): 'no target (0xFFFD)',
            ('SEN0592', 'echo', 0xFFFD): 'no target (0xFFFD)',
            ('SEN0592', 'processed', 0xFFFD): 'out-of-profile distance',
            ('SEN0592', 'echo', 0xFFFE): 'echo status word 0xFFFE',
            ('SEN0591', 'realtime', 0xFFFD): 'out-of-profile distance',
            ('SEN0591', 'processed', 0xFFFD): 'out-of-profile distance',
            ('SEN0591', 'echo', 0xFFFD): 'echo status word 0xFFFD',
            ('SEN0591', 'echo', 0xFFFE): 'echo status word 0xFFFE',
            ('SEN0591', 'temperature', 0xFFFD): 'ambiguous temperature',
            ('SEN0592', 'temperature', 0xFFFD): 'ambiguous temperature',
        }
        for (model, mode, word), text in cases.items():
            with self.subTest(model=model, mode=mode, word=hex(word)):
                self.assertEqual(sensor.format_measurement(model, mode, word), text)

    def test_cli_trace_labels_and_host_elapsed(self):
        frame = bytes.fromhex('01 03 02 02 EF F8 A8')
        port = BenchPort([(0.01, frame)])
        serial = MagicMock()
        serial.Serial.return_value.__enter__.return_value = port
        out = io.StringIO()
        arguments = ['sen059x_probe.py', '--port', 'fake', '--model', 'SEN0592', '--trace']
        with patch.object(sys, 'argv', arguments), patch.dict(sys.modules, {'serial': serial}), \
                patch.object(sensor.time, 'monotonic', lambda: port.now), \
                patch.object(sensor.time, 'sleep', port.sleep), redirect_stdout(out):
            sensor.main()
        self.assertIn('host TX accepted: 01 03 01 01 00 01 d4 36', out.getvalue())
        self.assertIn('host RX observed: 01 03 02 02 ef f8 a8', out.getvalue())
        self.assertIn('realtime: 751 mm, raw=751, host_elapsed=0.012s', out.getvalue())


if __name__ == '__main__':
    unittest.main(verbosity=2)

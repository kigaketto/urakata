"""🧪 パスワード生成・なんでも変換のテスト。"""

import unittest

from kigaketto_urakata import convert, password_gen


class PasswordTest(unittest.TestCase):
    def test_no_confusing_chars(self):
        for _ in range(50):
            password = password_gen.generate_password(24, symbols=True)
            self.assertEqual(len(password), 24)
            self.assertFalse(set(password) & password_gen.CONFUSING)

    def test_contains_each_class(self):
        password = password_gen.generate_password(16, symbols=True)
        self.assertTrue(any(c.islower() for c in password))
        self.assertTrue(any(c.isupper() for c in password))
        self.assertTrue(any(c.isdigit() for c in password))
        self.assertTrue(any(c in password_gen.SYMBOLS for c in password))

    def test_passphrase(self):
        phrase = password_gen.generate_passphrase(4, separator="-", digit=True)
        parts = phrase.split("-")
        self.assertEqual(len(parts), 5)
        self.assertTrue(parts[-1].isdigit())
        self.assertTrue(all(part in password_gen.WORDS for part in parts[:-1]))

    def test_invalid(self):
        with self.assertRaises(ValueError):
            password_gen.generate_password(3)
        with self.assertRaises(ValueError):
            password_gen.generate_passphrase(1)


class ConvertTest(unittest.TestCase):
    def test_timestamp_seconds(self):
        text = convert.convert_value("1700000000")
        self.assertIn("JST: 2023-11-15 07:13:20", text)
        self.assertIn("16進数", text)

    def test_timestamp_millis(self):
        text = convert.convert_value("1700000000000")
        self.assertIn("ミリ秒", text)
        self.assertIn("2023-11-15", text)

    def test_color_hex(self):
        text = convert.convert_value("#3a7bd5")
        self.assertIn("rgb(58, 123, 213)", text)
        self.assertIn("hsl(", text)

    def test_color_rgb(self):
        text = convert.convert_value("rgb(255, 136, 0)")
        self.assertIn("#ff8800", text)

    def test_length_unit(self):
        text = convert.convert_value("150cm")
        self.assertIn("1.5 m", text)
        self.assertIn("1,500 mm", text)

    def test_bytes_unit(self):
        text = convert.convert_value("500MB")
        self.assertIn("500,000,000 b", text)
        self.assertIn("人間向け", text)

    def test_temperature(self):
        text = convert.convert_value("100C")
        self.assertIn("212 °F", text)

    def test_radix(self):
        text = convert.convert_value("0xFF")
        self.assertIn("10進数: 255", text)
        self.assertIn("2進数: 0b11111111", text)

    def test_datetime_string(self):
        text = convert.convert_value("2026-01-01 00:00:00")
        self.assertIn("Unix秒:", text)
        self.assertIn("UTC: 2025-12-31 15:00:00", text)

    def test_unknown(self):
        self.assertIn("解釈できませんでした", convert.convert_value("こんにちは"))


if __name__ == "__main__":
    unittest.main()

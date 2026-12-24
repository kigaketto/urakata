"""📌 読み間違えないパスワード生成。"""

from __future__ import annotations

import secrets
import string

# 🔤 紛らわしい文字（0/O、1/l/I、| など）を除いた文字集合
LOWER = "".join(c for c in string.ascii_lowercase if c not in "lo")
UPPER = "".join(c for c in string.ascii_uppercase if c not in "IO")
DIGITS = "".join(c for c in string.digits if c not in "01")
SYMBOLS = "!#$%&*+-=?@_"
CONFUSING = set("0O1lI|")

# 📖 単語方式用の単語リスト（読み間違いにくい短い英単語）
WORDS = (
    "apple river stone cloud maple ocean tiger piano lemon coral "
    "amber breeze cedar dolphin ember falcon garden harbor island jungle "
    "kitten lagoon meadow nectar orchard pepper quartz rocket saddle temple "
    "umbrella valley walnut yellow zephyr anchor beacon cactus desert eagle "
    "forest glacier honey ivory jasmine kettle lantern magnet nutmeg onyx "
    "papaya quiver ribbon sunset turtle urban velvet willow xenon yogurt "
    "zebra apricot basil canyon daisy eclipse fennel granite hazel indigo "
    "juniper koala lilac mango nutria opal poppy quill raven saffron "
    "tulip ursula violet wren xylem yarrow zinnia almond birch clover "
    "dahlia elder fig grove heather iris juniper2 kiwi lotus mint"
).replace("juniper2", "juniper").split()


def generate_password(length: int = 16, symbols: bool = False) -> str:
    """📌 紛らわしい文字を含まないパスワードを生成する。"""
    if length < 4:
        raise ValueError("長さは4以上で指定してください")
    pools = [LOWER, UPPER, DIGITS] + ([SYMBOLS] if symbols else [])
    chars = [secrets.choice(pool) for pool in pools]  # 💡 各種別を最低1文字
    alphabet = "".join(pools)
    chars += [secrets.choice(alphabet) for _ in range(length - len(chars))]
    # 💡 先頭に種別が偏らないよう混ぜる
    for i in range(len(chars) - 1, 0, -1):
        j = secrets.randbelow(i + 1)
        chars[i], chars[j] = chars[j], chars[i]
    return "".join(chars)


def generate_passphrase(words: int = 4, separator: str = "-",
                        capitalize: bool = False, digit: bool = False) -> str:
    """📌 単語組み合わせ方式のパスフレーズを生成する。"""
    if words < 2:
        raise ValueError("単語数は2以上で指定してください")
    chosen = [secrets.choice(WORDS) for _ in range(words)]
    if capitalize:
        chosen = [word.capitalize() for word in chosen]
    phrase = separator.join(chosen)
    if digit:
        phrase += separator + str(secrets.choice(DIGITS))
    return phrase

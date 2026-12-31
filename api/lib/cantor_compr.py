"""
Data Cantor Compression. v1.0.0
by Delve Delos Santos Jr. | under MIT license

Python port. Data is interchangeable with the JavaScript version, which
counts in UTF-16 code units, so the checksum and markers do the same here.
"""

import json
import math
import re
import struct

__version__ = "1.0.0"
__all__ = ["compress", "decompress"]

BASE = 0x3400  # start of the CJK block; U+3400..U+9FFF is fully assigned
ASCII = 96     # char codes 32..127 become values 0..95
SLOTS = 21     # values 96..116 are used by the lookup
PAD = 117      # fills the last pair of an odd-length run
MAX = 117      # largest value that pairs safely

# Stored as-is: CJK ideographs and Chinese punctuation.
LITERAL = re.compile("[\u3001-\u303f\u3400-\u9fff\uff01-\uff60\U00020000-\U0003ffff]")

HEADER = re.compile(r"#=(\d{1,10})(?:,|(?=;))", re.ASCII)
LOOKUP_ENTRY = re.compile(r"(\d{1,2})=(\d{3,7})", re.ASCII)
SURROGATE = re.compile("[\ud800-\udfff]")


def _units(text):
    """Split text into UTF-16 code units, one character per unit."""
    raw = text.encode("utf-16-le", "surrogatepass")
    return "".join(map(chr, struct.unpack("<%dH" % (len(raw) // 2), raw)))


def _join_surrogates(text):
    """Merge surrogate pairs back into single characters."""
    return text.encode("utf-16-le", "surrogatepass").decode("utf-16-le", "surrogatepass")


def _pair(a, b):
    """Cantor pairing: two values (0..117) -> one character (U+3400..U+9FDC)."""
    return chr(BASE + (a + b) * (a + b + 1) // 2 + b)


def _fail(reason):
    raise ValueError("MALFORMED_DATA: " + reason)


def _checksum(text):
    """FNV-1a. Catches accidental damage, not deliberate tampering."""
    value = 0x811C9DC5
    for unit in _units(text):
        value = ((value ^ ord(unit)) * 0x01000193) & 0xFFFFFFFF
    return value


def _unpair(char):
    z = ord(char) - BASE
    if z < 0:
        _fail("character out of range")
    w = (math.isqrt(8 * z + 1) - 1) // 2
    b = z - w * (w + 1) // 2
    if b > MAX or w - b > MAX:
        _fail("character out of range")
    return w - b, b


def _to_json(data):
    """Equivalent of JavaScript's JSON.stringify."""
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    # Lone surrogates are written as escapes.
    return SURROGATE.sub(lambda m: "\\u%04x" % ord(m.group()), _join_surrogates(text))


def compress(data):
    """
    data -> "#=<checksum>,<key>=<charcode>,...,@=<markers>;<compressed>"

    Each marker is pair(gap, length): skip "gap" paired characters,
    then the next "length" characters are stored as-is.
    data must be JSON-serializable (NaN and Infinity are rejected).
    """
    chars = _to_json(data)

    # Count the non-ASCII characters.
    counts = {}
    for c in chars:
        code = ord(c)
        if code > 127 and not LITERAL.fullmatch(c):
            counts[code] = counts.get(code, 0) + 1

    # Give a slot only to characters where a lookup entry is shorter than escaping.
    def saving(entry):
        code, n = entry
        return n * ((12 if code > 0xFFFF else 6) / 2 - 0.5) - (len(str(code)) + 4)

    worthwhile = [e for e in counts.items() if saving(e) > 0]
    worthwhile.sort(key=saving, reverse=True)
    picked = [code for code, _ in worthwhile[:SLOTS]]
    slots = {code: i for i, code in enumerate(picked)}

    out, values, literal, markers = [], [], [], []
    gap = 0  # paired chars since the last as-is run

    def pack():
        nonlocal gap
        if len(values) % 2:
            values.append(PAD)
        out.extend(_pair(values[i], values[i + 1]) for i in range(0, len(values), 2))
        gap += len(values) // 2
        values.clear()

    # Writes the current as-is run and its marker. Big numbers take several markers.
    def flush():
        nonlocal gap
        if not literal:
            return
        run = "".join(literal)
        g, n = gap, len(_units(run))
        while g > MAX:
            markers.append(_pair(MAX, 0))
            g -= MAX
        while n > MAX:
            markers.append(_pair(g, MAX))
            n -= MAX
            g = 0
        markers.append(_pair(g, n))
        out.append(run)
        literal.clear()
        gap = 0

    for c in chars:
        if LITERAL.fullmatch(c):
            if not literal:
                pack()
            literal.append(c)
            continue
        flush()

        code = ord(c)
        if code <= 127:
            values.append(code - 32)
        elif code in slots:
            values.append(ASCII + slots[code])
        else:
            for unit in _units(c):
                values.extend(ord(e) - 32 for e in "\\u%04x" % ord(unit))
    flush()
    pack()

    lookup = ["%d=%d" % (i, code) for i, code in enumerate(picked)]
    if markers:
        lookup.append("@=" + "".join(markers))
    body = ",".join(lookup) + ";" + "".join(out)
    return "#=%d%s%s" % (_checksum(body), "," if lookup else "", body)


def decompress(raw):
    """Reverse of compress(). Raises ValueError on damaged input."""
    if not isinstance(raw, str):
        _fail("not a string")

    header = HEADER.match(raw)
    if not header:
        _fail("missing checksum")
    body = raw[header.end():]
    if str(_checksum(body)) != header.group(1):
        _fail("checksum mismatch")

    split = body.find(";")
    if split < 0:
        _fail("missing ';'")

    lookup = {}
    markers = ""
    for entry in body[:split].split(",") if split else []:
        if entry.startswith("@=") and len(entry) > 2 and not markers:
            markers = entry[2:]
            continue
        match = LOOKUP_ENTRY.fullmatch(entry)
        if not match:
            _fail("bad lookup entry")
        slot, code = int(match.group(1)), int(match.group(2))
        if slot >= SLOTS or slot in lookup or code < 128 or code > 0x10FFFF:
            _fail("bad lookup entry")
        lookup[slot] = code

    def to_char(value):
        if value < ASCII:
            return chr(value + 32)
        if value - ASCII not in lookup:
            _fail("unknown lookup slot")
        return chr(lookup[value - ASCII])

    data = _units(body[split + 1:])
    out, run = [], []
    pos = 0

    def unpack(packed):
        for char in packed:
            a, b = _unpair(char)
            out.append(to_char(a))  # PAD is not valid here, so to_char rejects it
            if b != PAD:
                out.append(to_char(b))

    # Checked as a whole, because a long run may be split inside a surrogate pair.
    def end_run():
        text = _join_surrogates("".join(run))
        if not all(LITERAL.fullmatch(c) for c in text):
            _fail("bad as-is run")
        out.append(text)
        run.clear()

    for marker in markers:
        skip, length = _unpair(marker)
        if pos + skip + length > len(data):
            _fail("marker past the end")
        if skip:
            end_run()
            unpack(data[pos:pos + skip])
            pos += skip
        run.append(data[pos:pos + length])
        pos += length
    end_run()
    unpack(data[pos:])

    def reject_constant(name):
        _fail("invalid JSON")

    try:
        return json.loads(_join_surrogates("".join(out)), parse_constant=reject_constant)
    except json.JSONDecodeError:
        _fail("invalid JSON")

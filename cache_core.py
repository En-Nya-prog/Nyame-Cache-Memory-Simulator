"""Cache engine: address decoding, direct-mapped / N-way set-associative cache, LRU.
Standard library only. No I/O here, so the CLI and the GUI share the same logic."""
from collections import OrderedDict
from dataclasses import dataclass
from math import log2


def is_pow2(n):
    return n > 0 and n & (n - 1) == 0


def parse_trace(lines):

    """Return (addresses, errors). Errors are (line_number, text, reason)."""
    
    addrs, errors = [], []
    for i, raw in enumerate(lines, 1):
        s = raw.split("#")[0].strip()
        if not s:
            continue
        try:
            addrs.append(int(s, 16))
        except ValueError:
            errors.append((i, s, "not a valid hexadecimal address"))
    return addrs, errors


@dataclass
class Access:
    n: int
    address: int
    tag: int
    index: int
    offset: int
    hit: bool
    evicted_tag: object = None   # tag removed from the set on a miss, if any


class Cache:
    def __init__(self, cache_size, block_size, ways=1, address_bits=16):
        for name, v in (("cache size", cache_size), ("block size", block_size), ("ways", ways)):
            if not is_pow2(v):
                raise ValueError(f"{name} must be a power of 2 (got {v})")
        if cache_size < block_size * ways:
            raise ValueError("cache size must be at least block size x ways")
        self.cache_size, self.block_size, self.ways = cache_size, block_size, ways
        self.num_sets = cache_size // (block_size * ways)
        self.offset_bits = int(log2(block_size))
        self.index_bits = int(log2(self.num_sets))
        self.address_bits = address_bits
        self.reset()

    def reset(self):
        # one OrderedDict per set: keys are tags, order = LRU (first) -> MRU (last)
        self.sets = [OrderedDict() for _ in range(self.num_sets)]
        self.hits = self.misses = 0
        self.log = []

    def decode(self, address):
        offset = address & (self.block_size - 1)
        index = (address >> self.offset_bits) & (self.num_sets - 1)
        tag = address >> (self.offset_bits + self.index_bits)
        return tag, index, offset

    def access(self, address):
        tag, index, offset = self.decode(address)
        s = self.sets[index]
        evicted = None
        if tag in s:
            s.move_to_end(tag)
            hit = True
            self.hits += 1
        else:
            hit = False
            self.misses += 1
            if len(s) >= self.ways:
                evicted, _ = s.popitem(last=False)
            s[tag] = True
        rec = Access(len(self.log) + 1, address, tag, index, offset, hit, evicted)
        self.log.append(rec)
        return rec

    def run(self, addresses):
        return [self.access(a) for a in addresses]

    @property
    def total(self):
        return self.hits + self.misses

    @property
    def hit_rate(self):
        return 100.0 * self.hits / self.total if self.total else 0.0

    @property
    def kind(self):
        if self.ways == 1:
            return "direct-mapped"
        if self.num_sets == 1:
            return "fully associative"
        return f"{self.ways}-way set-associative"

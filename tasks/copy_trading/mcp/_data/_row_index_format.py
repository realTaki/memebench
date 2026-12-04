"""Binary format for the canonical MEMEBench row indexes."""

import struct

MAGIC=b'MBIDX001'
HEADER=struct.Struct('<8sIIQQQ32s')
U64=struct.Struct('<Q')
def align(n,a=64):return (n+a-1)//a*a
def layout(width,keys,postings):
    names=align(HEADER.size);offs=align(names+width*keys);rows=align(offs+8*(keys+1))
    return names,offs,rows,rows+4*postings

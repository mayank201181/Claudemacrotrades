"""Read selected sheets from official BIFF8 releases, reusing the desk's OLE and RK decoding."""
import struct
from pub_bot_debt import workbook_file,rk,u16,u32


def records(buf,offset=0):
    while offset+4<=len(buf):
        code,size=struct.unpack_from('<HH',buf,offset)
        start=offset+4
        yield code,buf[start:start+size]
        offset=start+size
        if code==0x000a:break


class StringBlocks:
    def __init__(self,blocks):
        self.blocks=blocks;self.i=0;self.p=0

    def remaining(self):
        return len(self.blocks[self.i])-self.p

    def advance(self):
        self.i+=1;self.p=0
        if self.i>=len(self.blocks):raise ValueError('Truncated BIFF shared strings')

    def take(self,n):
        chunks=[]
        while n:
            if not self.remaining():self.advance()
            size=min(n,self.remaining())
            chunks.append(self.blocks[self.i][self.p:self.p+size]);self.p+=size;n-=size
        return b''.join(chunks)

    def strings(self):
        counts=self.take(8);number=u32(counts,4)
        for _ in range(number):
            n=u16(self.take(2),0);flags=self.take(1)[0]
            runs=u16(self.take(2),0) if flags&8 else 0
            extension=u32(self.take(4),0) if flags&4 else 0
            wide=flags&1;text=[]
            while n:
                if not self.remaining():
                    self.advance();wide=self.take(1)[0]&1
                width=2 if wide else 1
                chars=min(n,self.remaining()//width)
                if not chars:raise ValueError('BIFF string split inside a character')
                text.append(self.take(chars*width).decode('utf-16le' if wide else 'latin1',errors='replace'));n-=chars
            self.take(runs*4+extension)
            yield ''.join(text)


def sheets(body):
    wb=workbook_file(body)
    names=[];blocks=[];collect=False
    for code,data in records(wb):
        if code==0x85:
            width=2 if data[7]&1 else 1
            names.append((data[8:8+data[6]*width].decode('utf-16le' if width==2 else 'latin1'),u32(data,0)))
        if code==0xfc:blocks=[data];collect=True
        elif collect and code==0x3c:blocks.append(data)
        else:collect=False
    strings=list(StringBlocks(blocks).strings()) if blocks else []
    result={}
    for name,offset in names:
        cells={}
        for code,d in records(wb,offset):
            if code not in (0x0203,0xfd,0x027e,0xbd,0x06):continue
            row,col=struct.unpack_from('<HH',d)
            if code==0xfd:value=strings[u32(d,6)]
            elif code==0x203:value=struct.unpack_from('<d',d,6)[0]
            elif code==0x27e:value=rk(d[6:10])
            elif code==0xbd:
                for j in range(4,len(d)-2,6):cells[row,col+(j-4)//6]=rk(d[j+2:j+6])
                continue
            else:
                if d[12:14]==b'\xff\xff':continue
                value=struct.unpack_from('<d',d,6)[0]
            cells[row,col]=value
        result[name]=cells
    return result

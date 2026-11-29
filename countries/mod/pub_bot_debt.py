"""Read Thailand's published SDDS BIFF8 external debt sheet, with explicit table/units checks.
Only non-encrypted BIFF8, a normal OLE stream and a single-record string table are supported.
Unexpected layout changes fail closed and leave the production last-good value intact.
"""
import calendar,re,struct
from datetime import date
def u16(b,o):return struct.unpack_from('<H',b,o)[0]
def u32(b,o):return struct.unpack_from('<I',b,o)[0]
def workbook_file(b):
 if b[:8]!=bytes.fromhex('d0cf11e0a1b11ae1'):raise ValueError('BOT file is not an OLE spreadsheet')
 size=1<<u16(b,30);sector=lambda i:b[(i+1)*size:(i+2)*size]
 fids=[i for i in struct.unpack_from('<109I',b,76) if i<0xfffffffa]
 if len(fids)!=u32(b,44):raise ValueError('Unsupported extended FAT')
 fat=[v for i in fids for v in struct.unpack('<'+str(size//4)+'I',sector(i))]
 def read(first):
  result=[];seen=set()
  while first<0xfffffffa:
   if first in seen or first>=len(fat):raise ValueError('Invalid workbook allocation')
   seen.add(first);result.append(sector(first));first=fat[first]
  return b''.join(result)
 entries=read(u32(b,48))
 for k in range(0,len(entries),128):
  e=entries[k:k+128];name=e[:max(0,u16(e,64)-2)].decode('utf-16le',errors='replace')
  if name in ('Workbook','Book'):
   length=struct.unpack_from('<Q',e,120)[0]
   if length<u32(b,56):raise ValueError('Unsupported mini-stream')
   return read(u32(e,116))[:length]
 raise ValueError('Missing workbook stream')
def rk(data):
 number=u32(data,0)
 if number&2:x=struct.unpack('<i',data[:4])[0]>>2
 else:x=struct.unpack('<d',struct.pack('<II',0,number&0xfffffffc))[0]
 return x/100 if number&1 else x
def sst(data):
 count=u32(data,4);off=8;strings=[]
 for _ in range(count):
  n=u16(data,off);flags=data[off+2];off+=3;runs=0;more=0
  if flags&8:runs=u16(data,off);off+=2
  if flags&4:more=u32(data,off);off+=4
  n*=2 if flags&1 else 1;end=off+n
  if end>len(data):raise ValueError('Unsupported split BIFF string table')
  strings.append(data[off:end].decode('utf-16le' if flags&1 else 'latin1'));off=end+4*runs+more
 return strings
def table(b):
 wb=workbook_file(b);off=0;strings=[];worksheet=False;cells={}
 while off+4<=len(wb):
  code,n=struct.unpack_from('<HH',wb,off);off+=4;d=wb[off:off+n];off+=n
  if code==0x0809:worksheet=u16(d,2)==0x10
  if code==0xfc:strings=sst(d)
  if not worksheet or code not in (0x0203,0xfd,0x027e,0xbd,0x06):continue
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
 return cells
def parse(body,row):
 grid=table(body)
 if grid.get((1,0))!='(Millions of US$)':raise ValueError('BOT currency/scale changed')
 kind=row['params']['kind'];wanted='external debt' if kind=='total' else 'short-term'
 selected=[r for (r,c),v in grid.items() if c==1 and isinstance(v,str) and v.strip().lower()==wanted]
 if kind=='short':
  totals=[r for (r,c),v in grid.items() if c==1 and isinstance(v,str) and v.strip().lower()=='gross external debt']
  if len(totals)!=1:raise ValueError('Missing BOT combined maturity summary')
  selected=[r for r in selected if r>totals[0]]
 if len(selected)!=1:raise ValueError('Unexpected BOT total/original maturity row')
 current=None;out=[]
 for c in sorted(c for r,c in grid if r==3):
  if (2,c) in grid:current=int(grid[2,c])
  m=re.fullmatch('Q([1-4])',str(grid[3,c]).strip())
  if m and current is not None and all((n,c) in grid for n in selected):
   month=int(m[1])*3;day=calendar.monthrange(current,month)[1];out.append((date(current,month,day).isoformat(),sum(float(grid[n,c]) for n in selected)*10**6))
 return out if row["params"].get("full_history") else out[-24:]

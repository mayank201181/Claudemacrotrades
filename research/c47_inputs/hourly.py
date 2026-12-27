import json,subprocess,sys,time,os
S="""EURUSD=X GBPUSD=X AUDUSD=X NZDUSD=X JPY=X CAD=X CHF=X SEK=X NOK=X CNH=X KRW=X TWD=X SGD=X INR=X IDR=X MYR=X THB=X PHP=X MXN=X BRL=X ZAR=X
ES=F NQ=F RTY=F ZT=F ZF=F ZN=F ZB=F GC=F SI=F HG=F CL=F BZ=F NG=F TTF=F NKD=F NIY=F DX-Y.NYB ^VIX ^GSPC ^NDX ^SOX ^N225 ^KS11 ^TWII ^HSI ^HSCE 000300.SS ^NSEI ^STI ^AXJO ^JKSE ^KLSE PSEI.PS ^SET.BK ^GDAXI ^STOXX50E ^FTSE ^OMX ^SSMI ^GSPTSE KRE XLE HYG TIP LQD ^KQ11 ^NZ50 000001.SS""".split()
now=int(time.time())
for s in S:
    for iv,rng in (("60m","range=730d"),("1d",f"period1=1262304000&period2={now}")):
        f=f"/tmp/w/px/{s.replace('^','_')}_{iv}.json"
        for h in ("query1","query2"):
            r=subprocess.run(["curl","-s","--max-time","60","-o",f,"-w","%{http_code}","-A","Mozilla/5.0",f"https://{h}.finance.yahoo.com/v8/finance/chart/{s.replace('^','%5E')}?interval={iv}&{rng}"],capture_output=True,text=True)
            if r.stdout=="200": break
            time.sleep(2)
        try:
            j=json.load(open(f))["chart"]["result"][0]; n=len(j["timestamp"])
        except Exception as e: n=f"FAIL {r.stdout}"
        print(s,iv,n,flush=True)

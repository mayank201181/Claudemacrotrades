"""OECD Mexico money-index convention on Banxico's current nominal end-month stocks."""
from am35 import mexican_table

def parse(body,row):
    code=row['params']['series']
    if code not in ('SF311408','SF311438'):
        raise ValueError('Expected Banxico M1 or M4')
    points=mexican_table(body,code)
    levels={};dates={}
    for date,value in points:
        month_number=int(date[:4])*12+int(date[5:7])-1
        if month_number in levels or value<=0:
            raise ValueError('Invalid Banxico monetary stock')
        levels[month_number]=value
        dates[month_number]=date
    # OECD converts end-of-period stocks to arithmetic proxy monthly averages before indexing.
    sums={t:v+levels[t-1] for t,v in levels.items() if t-1 in levels}
    return [(dates[t],100*(v/sums[t-12]-1)) for t,v in sorted(sums.items()) if t-12 in sums]

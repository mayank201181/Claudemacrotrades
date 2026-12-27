# key: (country, tier-one?, name, [history sources], candidates-group, forward (TradingView country,title) , forward event_cal types)
FF='FF';C3='C3';EL='EL'
T={}
def t(k,c,name,src,tv=None,cal=None,major=False,grp=None): T[k]=dict(c=c,name=name,src=src,tv=tv or [],cal=cal or [],major=major,grp=grp or c)
u=lambda *x:[(FF,'USD',i) for i in x]
t('US_FOMC','US','Fed decision',u('Federal Funds Rate'),[('US','Interest Rate')],['US_FOMC_DECISION'],True)
t('US_NFP','US','US payrolls',u('Non-Farm Employment Change'),[('US','Non Farm Payrolls')],['US_NFP'],True)
t('US_CPI','US','US CPI',u('Core CPI m/m'),[('US','Core Inflation Rate MoM'),('US','Inflation Rate YoY')],['US_CPI'],True)
t('US_PCE','US','US core PCE',u('Core PCE Price Index m/m'),[('US','Core PCE Price Index MoM')],['US_PCE'])
t('US_PPI','US','US PPI',u('Core PPI m/m'),[('US','PPI MoM')],['US_PPI'])
t('US_RETAIL','US','US retail sales',u('Core Retail Sales m/m'),[('US','Retail Sales MoM')],['US_RETAIL_SALES'])
t('US_ISM_M','US','US ISM manufacturing',u('ISM Manufacturing PMI'),[('US','ISM Manufacturing PMI')],['US_ISM_MFG'])
t('US_ISM_S','US','US ISM services',u('ISM Services PMI','ISM Non-Manufacturing PMI'),[('US','ISM Services PMI')])
t('US_JOLTS','US','US job openings (JOLTS)',u('JOLTS Job Openings'),[('US','JOLTs Job Openings')],['US_JOLTS'])
t('US_ADP','US','US ADP jobs',u('ADP Non-Farm Employment Change'),[('US','ADP Employment Change')])
t('US_CLAIMS','US','US jobless claims',u('Unemployment Claims'),[('US','Initial Jobless Claims')])
t('US_GDP','US','US GDP, first estimate',u('Advance GDP q/q'),[('US','GDP Growth Rate QoQ Adv')],['US_GDP_ADV'])
t('US_CONF','US','US consumer confidence',u('CB Consumer Confidence'),[('US','CB Consumer Confidence')])
t('US_UMICH','US','Michigan sentiment, preliminary',u('Prelim UoM Consumer Sentiment'),[('US','Michigan Consumer Sentiment Prel')])
t('US_CHICAGO','US','Chicago PMI',u('Chicago PMI'),[('US','Chicago PMI')])
t('US_EMPIRE','US','Empire State survey',u('Empire State Manufacturing Index'),[('US','NY Empire State Manufacturing Index')])
t('US_PHILLY','US','Philadelphia Fed survey',u('Philly Fed Manufacturing Index'),[('US','Philadelphia Fed Manufacturing Index')])
t('US_PMI','US','US flash PMI',u('Flash Services PMI'),[('US','S&P Global Services PMI Flash')])
t('US_DURABLES','US','US durable goods',u('Core Durable Goods Orders m/m'),[('US','Durable Goods Orders MoM')])
t('US_ECI','US','US employment cost index',u('Employment Cost Index q/q'),[('US','Employment Cost Index QoQ')])
t('US_MINUTES','US','Fed minutes',u('FOMC Meeting Minutes'),[('US','FOMC Minutes')],['US_FOMC_MINUTES'])
t('US_CHAIR','US','Fed Chair speaks',u('Fed Chair Powell Speaks','Fed Chair Warsh Speaks','Fed Chairman Warsh Speaks'))
t('US_GOODS','US','US goods trade',u('Goods Trade Balance'),[('US','Goods Trade Balance Adv')])
t('US_HOMES','US','US pending home sales',u('Pending Home Sales m/m'),[('US','Pending Home Sales MoM')])
t('US_30Y','US','US 30-year auction',u('30-y Bond Auction'),[('US','30-Year Bond Auction Allotted at High')])
t('US_10Y','US','US 10-year auction',u('10-y Bond Auction'),[('US','10-Year Note Auction Allotted at High')])
t('US_REFUND','US','US refunding statement',[(EL,'US_REFUNDING_STATEMENT')],[],['US_REFUNDING_STATEMENT'])
t('US_EIA','US','US crude stocks',u('Crude Oil Inventories'),[('US','EIA Crude Oil Stocks Change')],['US_EIA_CRUDE'],grp='OIL')
t('OPEC','Global','OPEC+ meeting',[(FF,'All','OPEC Meetings'),(FF,'All','OPEC-JMMC Meetings')],[],['OPEC_MEETING'],grp='OIL')
e=lambda *x:[(FF,'EUR',i) for i in x]
t('EZ_ECB','Euro area','ECB decision',e('Main Refinancing Rate','Minimum Bid Rate'),[('EU','ECB Interest Rate Decision'),('EU','Deposit Facility Rate')],['EZ_ECB'],True)
t('EZ_CPI','Euro area','Euro area flash CPI',e('CPI Flash Estimate y/y'),[('EU','Inflation Rate YoY Flash')],['EZ_HICP_FLASH'])
t('DE_CPI','Germany','German flash CPI',e('German Prelim CPI m/m'),[('DE','Inflation Rate YoY Prel'),('DE','Inflation Rate MoM Prel')],grp='Euro area')
t('ES_CPI','Spain','Spanish flash CPI',e('Spanish Flash CPI y/y'),[],grp='Euro area')
t('FR_CPI','France','French flash CPI',e('French Prelim CPI m/m'),[('FR','Inflation Rate YoY Prel')],grp='Euro area')
t('EZ_PMI','Euro area','Euro area flash PMIs',e('German Flash Manufacturing PMI'),[('DE','S&P Global Manufacturing PMI Flash'),('EU','S&P Global Manufacturing PMI Flash')])
t('DE_IFO','Germany','German Ifo',e('German ifo Business Climate'),[('DE','Ifo Business Climate')],grp='Euro area')
t('DE_ZEW','Germany','German ZEW',e('German ZEW Economic Sentiment'),[('DE','ZEW Economic Sentiment Index')],grp='Euro area')
g=lambda *x:[(FF,'GBP',i) for i in x]
t('UK_BOE','United Kingdom','Bank of England decision',g('Official Bank Rate'),[('GB','Interest Rate')],['UK_BOE'],True)
t('UK_CPI','United Kingdom','UK CPI',g('CPI y/y'),[('GB','Inflation Rate YoY')],['UK_CPI'],True)
t('UK_JOBS','United Kingdom','UK jobs and pay',g('Average Earnings Index 3m/y'),[('GB','Average Earnings incl. Bonus (3Mo/Yr)'),('GB','Unemployment Rate')])
t('UK_GDP','United Kingdom','UK monthly GDP',g('GDP m/m'),[('GB','GDP MoM')])
t('UK_RETAIL','United Kingdom','UK retail sales',g('Retail Sales m/m'),[('GB','Retail Sales MoM')])
t('UK_PMI','United Kingdom','UK flash PMIs',g('Flash Services PMI'),[('GB','S&P Global Services PMI Flash')])
j=lambda *x:[(FF,'JPY',i) for i in x]
t('JP_BOJ','Japan','Bank of Japan decision',j('BOJ Policy Rate','Overnight Call Rate','Monetary Policy Statement'),[('JP','Interest Rate')],['JP_BOJ'],True)
t('JP_TOKYO','Japan','Tokyo CPI',j('Tokyo Core CPI y/y'),[('JP','Tokyo Core CPI YoY'),('JP','Tokyo CPI Ex Food and Energy YoY')])
t('JP_CPI','Japan','Japan CPI',j('National Core CPI y/y'),[('JP','Core Inflation Rate YoY'),('JP','Inflation Rate YoY')],['JP_CPI'])
t('JP_WAGES','Japan','Japan wages',j('Average Cash Earnings y/y'),[('JP','Average Cash Earnings YoY')])
t('JP_TANKAN','Japan','Tankan survey',j('Tankan Manufacturing Index'),[('JP','Tankan Large Manufacturers Index')],['JP_TANKAN'])
t('JP_GDP','Japan','Japan GDP, first estimate',j('Prelim GDP q/q'),[('JP','GDP Growth Rate QoQ Prel')],['JP_GDP'])
t('JP_IP','Japan','Japan industrial output and retail sales',j('Prelim Industrial Production m/m'),[('JP','Industrial Production MoM Prel')])
t('JP_UEDA','Japan','BoJ Governor speaks',j('BOJ Gov Ueda Speaks'))
n=lambda *x:[(FF,'CNY',i) for i in x]
t('CN_PMI','China','China official PMI',n('Manufacturing PMI'),[('CN','NBS Manufacturing PMI')],['CN_PMI_NBS'])
t('CN_CAIXIN','China','China private PMI (RatingDog, was Caixin)',n('Caixin Manufacturing PMI','RatingDog Manufacturing PMI'),[('CN','RatingDog Manufacturing PMI')])
t('CN_CPI','China','China CPI and PPI',n('CPI y/y'),[('CN','Inflation Rate YoY')],['CN_CPI'])
t('CN_ACT','China','China monthly activity data',n('Industrial Production y/y'),[('CN','Industrial Production YoY')])
t('CN_TRADE','China','China trade',n('USD-Denominated Trade Balance','Trade Balance'),[('CN','Balance of Trade')],['CN_TRADE'])
t('CN_CREDIT','China','China new loans',n('New Loans'),[('CN','New Yuan Loans')])
t('CN_LPR','China','China loan prime rate',n('1-y Loan Prime Rate'),[('CN','Loan Prime Rate 1Y')],['CN_LPR'])
a=lambda *x:[(FF,'AUD',i) for i in x]
t('AU_RBA','Australia','RBA decision',a('Cash Rate'),[('AU','RBA Interest Rate Decision')],['AU_RBA'],True)
t('AU_CPI','Australia','Australian CPI',a('CPI y/y','Trimmed Mean CPI q/q'),[('AU','Inflation Rate YoY'),('AU','Monthly CPI Indicator')],['AU_CPI'],True)
t('AU_JOBS','Australia','Australian jobs',a('Employment Change'),[('AU','Employment Change'),('AU','Unemployment Rate')],['AU_EMPLOYMENT'])
t('AU_WAGES','Australia','Australian wages',a('Wage Price Index q/q'),[('AU','Wage Price Index QoQ')])
t('AU_GDP','Australia','Australian GDP',a('GDP q/q'),[('AU','GDP Growth Rate QoQ')])
t('AU_MINUTES','Australia','RBA minutes',a('Monetary Policy Meeting Minutes'),[('AU','RBA Meeting Minutes')])
z=lambda *x:[(FF,'NZD',i) for i in x]
t('NZ_RBNZ','New Zealand','RBNZ decision',z('Official Cash Rate')+[(EL,'NZ_RBNZ')],[],['NZ_RBNZ'],True)
t('NZ_CPI','New Zealand','New Zealand CPI',z('CPI q/q'),[],['NZ_CPI'])
t('NZ_JOBS','New Zealand','New Zealand jobs',z('Employment Change q/q'),[],['NZ_LFS','NZ_EMPLOYMENT'])
c=lambda *x:[(FF,'CAD',i) for i in x]
t('CA_BOC','Canada','Bank of Canada decision',c('Overnight Rate'),[('CA','Interest Rate')],['CA_BOC'],True)
t('CA_CPI','Canada','Canadian CPI',c('CPI m/m'),[('CA','Inflation Rate YoY')],['CA_CPI'])
t('CA_JOBS','Canada','Canadian jobs',c('Employment Change'),[('CA','Employment Change')],['CA_LFS'])
t('CA_GDP','Canada','Canadian GDP',c('GDP m/m'),[('CA','Monthly GDP MoM')])
s=lambda *x:[(FF,'CHF',i) for i in x]
t('CH_SNB','Switzerland','SNB decision',s('SNB Policy Rate','Libor Rate')+[(EL,'CH_SNB')],[],['CH_SNB'],True)
t('CH_CPI','Switzerland','Swiss CPI',s('CPI m/m'),[],['CH_CPI'])
for k,co,nm,src,tv,cal,mj in [
 ('SE_RIKS','Sweden','Riksbank decision',[(C3,'SE_RIKS'),(EL,'SE_RIKSBANK')],[],['SE_RIKSBANK'],True),
 ('NO_NORGES','Norway','Norges Bank decision',[(C3,'NO_NORGES'),(EL,'NO_NORGES')],[],['NO_NORGES'],True),
 ('KR_BOK','South Korea','Bank of Korea decision',[(C3,'KR_BOK')],[('KR','Interest Rate Decision')],['KR_BOK'],True),
 ('KR_CPI','South Korea','Korean CPI',[(C3,'KR_CPI')],[('KR','Inflation Rate YoY')],['KR_CPI'],False),
 ('KR_EXPORTS','South Korea','Korean exports',[(C3,'KR_EXPORTS')],[('KR','Exports YoY')],['KR_TRADE'],False),
 ('KR_GDP','South Korea','Korean GDP',[(EL,'KR_GDP')],[('KR','GDP Growth Rate QoQ Adv')],['KR_GDP'],False),
 ('IN_RBI','India','RBI decision',[(C3,'IN_RBI')],[('IN','RBI Interest Rate Decision')],['IN_RBI'],True),
 ('IN_CPI','India','Indian CPI',[(C3,'IN_CPI')],[('IN','Inflation Rate YoY')],['IN_CPI'],False),
 ('ID_BI','Indonesia','Bank Indonesia decision',[(C3,'ID_BI'),(EL,'ID_BI')],[],['ID_BI'],True),
 ('ID_CPI','Indonesia','Indonesian CPI',[(C3,'ID_CPI')],[],['ID_CPI'],False),
 ('PH_BSP','Philippines','BSP decision',[(C3,'PH_BSP'),(EL,'PH_BSP')],[],['PH_BSP'],True),
 ('PH_CPI','Philippines','Philippine CPI',[(C3,'PH_CPI')],[],['PH_CPI'],False),
 ('TH_BOT','Thailand','Bank of Thailand decision',[(C3,'TH_BOT'),(EL,'TH_BOT')],[('TH','Interest Rate Decision')],['TH_BOT'],True),
 ('TH_CPI','Thailand','Thai CPI',[(C3,'TH_CPI')],[('TH','Inflation Rate YoY')],['TH_CPI'],False),
 ('TW_CBC','Taiwan','Taiwan CBC decision',[(EL,'TW_CBC')],[],['TW_CBC'],True),
 ('TW_EXPORTS','Taiwan','Taiwan exports',[(C3,'TW_EXPORTS')],[],['TW_TRADE'],False),
 ('TW_CPI','Taiwan','Taiwan CPI',[(EL,'TW_CPI')],[],['TW_CPI'],False),
 ('MY_BNM','Malaysia','Bank Negara decision',[(EL,'MY_BNM')],[],['MY_BNM'],True),
 ('SG_MAS','Singapore','MAS policy statement',[(EL,'SG_MAS')],[],['SG_MAS'],True)]:
    t(k,co,nm,src,tv,cal,mj)
CAND={'US':'DXY USDJPY EURUSD GBPUSD AUDUSD USDKRW USDCNH USDSGD GOLD US2Y US10Y SPX NDX RTY',
'OIL':'BRENT WTI USDCAD USDNOK','Euro area':'EURUSD EURGBP EURCHF EURJPY EU2Y EU10Y SX5E DAX',
'United Kingdom':'GBPUSD EURGBP GBPJPY GBPAUD UK2Y UK10Y FTSE','Japan':'USDJPY EURJPY AUDJPY CNHJPY JP2Y JP10Y N225',
'China':'USDCNH AUDUSD COPPER HSI HSCEI SSEC USDKRW AUDJPY','Australia':'AUDUSD AUDNZD AUDJPY EURAUD AU2Y AU10Y ASX200',
'New Zealand':'NZDUSD AUDNZD NZDJPY EURNZD NZ50','Canada':'USDCAD AUDCAD CADJPY EURCAD CA2Y CA10Y TSX',
'Switzerland':'EURCHF USDCHF CHFJPY GBPCHF SMI','Sweden':'EURSEK USDSEK NOKSEK SE2Y SE10Y OMX','Norway':'EURNOK USDNOK NOKSEK',
'South Korea':'USDKRW KRWJPY KR3Y KR10Y KOSPI KOSDAQ','India':'USDINR EURINR NIFTY','Indonesia':'USDIDR JKSE','Philippines':'USDPHP PSEI',
'Thailand':'USDTHB SGDTHB SET','Taiwan':'USDTWD TWDJPY TAIEX','Malaysia':'USDMYR SGDMYR KLCI','Singapore':'USDSGD SGDMYR EURSGD SG2Y STI'}
CAND={k:v.split() for k,v in CAND.items()}

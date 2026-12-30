"""Post-cutoff news check on the live case only. No expansion of the decision sample."""
import hashlib
from lxml import html
import pandas as pd
from common import get, ROOT

DOCS=[
 ('Korean flash, cites Financial News and Aju Business Daily',
  'yorongdecaf/stockwhy/c76c795b44c2e6e0f9a8c7bd906d871086bec1e8/alerts/2026-12-27/1200_bok-2027-policy.txt',
  'bok_flash.txt','추가 인하 여부 및 시기','Compares direction-neutral 2027 annual plan to 2026 reference to possible further cuts'),
 ('English account, quotes Edaily and contrasts four communications',
  'hoppe00lg-byte/hoppe00lg-byte.github.io/e74fc18e6b2f7167da64d52ee798dc54e74e60a7/en/a/bok-2027-direction-325-41-24-20261227.html',
  'bok_press0.html','timing of additional hikes','Compares annual plans with the 26 Nov decision, reports 23 Dec vote and 27 Dec release'),
 ('The Daily Spark, secondary report',
  'thedailyspark-news/thedailyspark-news.github.io/76fe4958826671f3d25ba20f64640605cb9bfa87/stories/bank-of-korea-drops-further-hike-signal-in-2027-policy-plan-flags-ai-cyberattack/index.html',
  'bok_press1.html','released on December 27 after approval on December 23','Reports omission relative to the meeting cycle and broader risk language')]
def run():
    table=[]
    for source,path,name,excerpt,claim in DOCS:
        url='https://raw.githubusercontent.com/'+path
        body=get(url,name)
        content=body.decode('utf-8')
        if name.endswith('html'):
            content=' '.join(html.fromstring(content).text_content().split())
        assert excerpt in content
        table.append(dict(publication='2026-12-27',source=source,claim=claim,url=url,
                          sha256=hashlib.sha256(body).hexdigest(),primary=False))
    pd.DataFrame(table).to_csv(ROOT/'tables/10_live_sources.csv',index=False)

if __name__=='__main__':
    run()

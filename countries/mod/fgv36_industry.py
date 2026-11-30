"""FGV IBRE first-published seasonally adjusted Industry Confidence Index (ICI)."""
import calendar
from datetime import date
from html.parser import HTMLParser
import re
from urllib.parse import urljoin
from unicodedata import normalize

MONTHS = 'janeiro fevereiro marco abril maio junho julho agosto setembro outubro novembro dezembro'.split()


def fold(text):
    return ''.join(c for c in normalize('NFD', text.casefold()) if ord(c) < 128)


class ReleaseList(HTMLParser):
    def __init__(self):
        super().__init__()
        self.releases = []
        self.article = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'article':
            self.article = {'url':'', 'text':[]}
        if self.article is not None and tag == 'a' and not self.article['url'] and '/press-releases/' in attrs.get('href',''):
            self.article['url'] = attrs['href']

    def handle_endtag(self, tag):
        if tag == 'article' and self.article is not None:
            if self.article['url']:
                self.releases.append((self.article['url'], ' '.join(' '.join(self.article['text']).split())))
            self.article = None

    def handle_data(self, text):
        if self.article is not None:
            self.article['text'].append(text)


def extract(title, body, index="ICI"):
    label = re.search(r'\b('+'|'.join(MONTHS)+r')\s+(?:de\s+)?(20\d{2})\b', fold(title.replace('-', ' ')))
    if not label:
        return None
    month = MONTHS.index(label.group(1)) + 1
    year = int(label.group(2))
    text = fold(body).replace('\xa0',' ')
    heading = r'indice de confianca empresarial\s*\(ice\)' if index=='ICE' else r'(?:indice de confianca da industria|indice de confianca industrial)\s*\(ici\)'
    s = re.search(heading, text)
    if not s:
        return None
    first_sentence = re.split(r'\.\s+[a-z(]|[!?;]', text[s.end():], maxsplit=1)[0]
    hit = re.search(r'\b(?:para|em|aos|nos|atingindo|alcancado|alcancando|atingiu|atinge|atingiram|alcanca|alcancou|atingir|registrando|registrar|registra|passando a|na marca dos|marcando)\s+(?:os\s+)?(\d{2,3}(?:,\d+)?)\s*(?:pontos?(?:\b|(?=\d))|(?=[.,](?:\s|$)))', first_sentence)
    if hit is None:
        return None
    return date(year, month, calendar.monthrange(year, month)[1]).isoformat(), float(hit.group(1).replace(',','.'))


def page_observations(body, p):
    listing=ReleaseList()
    listing.feed(body.decode('utf-8'))
    if not listing.releases:
        raise ValueError('FGV release archive is empty')
    out={}
    for url, summary in listing.releases:
        if 'previa' in fold(url) or 'quesitos-especiais' in url:
            continue
        label=p.get('undated_titles',{}).get(url,url)
        obs=extract(label,summary,p.get('index','ICI'))
        if obs:
            out[obs[0]]=obs[1]
        elif url not in p.get('known_exceptions',[]):
            raise ValueError('Unrecognized FGV final release: '+url)
    if not out:
        raise ValueError('No final survey observations in FGV archive page')
    return out


def parse(body, row):
    p=row['params']
    values={d:float(v) for d,v in p['archive']}
    cutoff=max(values)
    live=page_observations(body,p)
    if max(live)<cutoff:
        raise ValueError('FGV latest live release precedes the archived last print')
    page=0
    while min(live)>cutoff:
        from pub35_aux import request
        page+=1
        base=row['url'].split('?')[0]
        more=page_observations(request('GET',base+'?page='+str(page)),p)
        if min(more)>=min(live):
            raise ValueError('FGV pagination did not reach earlier survey observations')
        live.update(more)
    values.update(live)
    return sorted(values.items())

"""Read the TK settlement tables preserving archive record numbers."""
import html,re,unicodedata

def tables(c):
    with open('elte'+c+'.html') as file:
        header=[];row=[]
        for s in file:
            if '<tr id="record-' in s:row=[int(s.split('"')[1].split('-')[1])]
            elif '</tr>' in s and row:
                yield row
                row=[]
            elif '</td>' in s and row:
                row.append(html.unescape(re.sub('<[^>]*>','',s)).strip())
            elif '<td>' in s and not row:header.append(re.sub('<[^>]*>','',s).strip())
            elif '</thead>' in s:yield [0]+header
def norm(s):
    return re.sub('[^0-9a-z]','',unicodedata.normalize("NFD",s.lower().replace('đ','dj').replace('ł','l')))

"""Produce the public Atom feed and the in-page release log from a single file."""
import argparse
from zoneinfo import ZoneInfo
from datetime import timedelta
from html import escape
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
SITE = 'https://peoples-of-europe.vercel.app/'
FEED = SITE + 'updates.xml'
TITLE = 'Peoples of Europe'
REPLY_EMAIL = 'eduard.zsurka@gmail.com'
LOG = ROOT/'site/updates.json'
RUNTIME = ROOT/'site/runtime.json'
# Keep the already published items and dates intact for existing subscribers.
LAST_INDIVIDUAL = '2026-12-27T22:01:13Z'
ZONE = ZoneInfo('Europe/Budapest')
STAMP = '%Y-%m-%dT%H:%M:%SZ'


def validate(items):
    if not isinstance(items,list) or not items:
        raise ValueError('The atlas needs a nonempty update log')
    source = (ROOT/'site/atlas.js').read_text()
    previous = None
    for item in items:
        if not isinstance(item,dict) or not {'at','title','note'} <= item.keys() <= {'at','title','note','map'}:
            raise ValueError('Expected at, title, note and an optional map')
        for field in item.values():
            if not isinstance(field,str) or not field.strip() or re.search('[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]',field):
                raise ValueError('Missing or invalid text in update log')
        instant = datetime.strptime(item['at'],STAMP)
        if instant.strftime(STAMP)!=item['at'] or previous and instant>=previous:
            raise ValueError('Use distinct UTC dates in descending order')
        previous=instant
        if 'map' in item:
            key=item['map'].removesuffix('-areas').removesuffix('-historic')
            if not re.fullmatch('[a-z0-9-]+',key) or ("'"+key+"':[") not in source:
                raise ValueError('Unknown featured map '+key)
    return items


def load():
    return validate(json.loads(LOG.read_text(encoding='utf-8')))


def runtime():
    snapshot=json.loads(RUNTIME.read_text(encoding='utf-8'))
    if set(snapshot)!={'through','daily_ms'}:
        raise ValueError('Only aggregate runtime fields may be published')
    datetime.strptime(snapshot['through'],STAMP)
    if not snapshot['daily_ms']:
        raise ValueError('Missing atlas runtime history')
    for day,ms in snapshot['daily_ms'].items():
        datetime.strptime(day,'%Y-%m-%d')
        if type(ms) is not int or ms<=0:
            raise ValueError('Expected positive task durations in milliseconds')
    return snapshot


def url(at):
    instant=datetime.strptime(at,STAMP).replace(tzinfo=timezone.utc)
    return SITE+'?update='+str(int(instant.timestamp())*1000)


def digest_day(stamp):
    return datetime.strptime(stamp,STAMP).replace(tzinfo=timezone.utc).astimezone(ZONE).date()


def entries(items):
    days = {}
    archived = []
    for item in validate(items):
        if item['at'] <= LAST_INDIVIDUAL:
            archived.append((item['at'],url(item['at']),item['title'],item['note'],'text'))
        else:
            days.setdefault(digest_day(item['at']),[]).append(item)
    for day,changes in days.items():
        closed = datetime.combine(day+timedelta(days=1),datetime.min.time(),ZONE)
        stamp = closed.astimezone(timezone.utc).strftime(STAMP)
        link = SITE+'?digest='+day.isoformat()
        title = 'Peoples of Europe · '+day.strftime('%d %B %Y')
        body = ''.join(
            '<h3><a href="'+url(entry['at'])+'">'+escape(entry['title'])+'</a></h3>'
            '<p>'+escape(entry['note'])+'</p>'
            for entry in reversed(changes))
        # Feedrabbit sets the message headers. Keep a direct reply link in the digest.
        body += f'<p>Reply to this digest at <a href="mailto:{REPLY_EMAIL}">{REPLY_EMAIL}</a>.</p>'
        yield stamp,link,title,body,'html'
    yield from archived


def feed_parts(items):
    def tag(parent,name,text=None,**attrs):
        node=ET.SubElement(parent,name,**attrs)
        node.text=text
        return node
    def add_author(parent):
        author=tag(parent,'author')
        tag(author,'name',TITLE)
        tag(author,'email',REPLY_EMAIL)
    root=ET.Element('feed',{'xmlns':'http://www.w3.org/2005/Atom','xml:lang':'en'})
    tag(root,'id',FEED)
    tag(root,'title',TITLE)
    tag(root,'subtitle','New census records, map features and corrections to the historical atlas')
    add_author(root)
    tag(root,'link',rel='self',type='application/atom+xml',href=FEED)
    tag(root,'link',rel='alternate',href=SITE+'#update-log')
    tag(root,'updated','STAMP')
    rows=[]
    for stamp,link,title,content,kind in entries(items):
        entry=ET.Element('entry')
        tag(entry,'id',link)
        tag(entry,'link',rel='alternate',href=link)
        tag(entry,'title',title)
        tag(entry,'published',stamp)
        tag(entry,'updated',stamp)
        if kind=='html':
            add_author(entry)
        tag(entry,'content',content,type=kind)
        ET.indent(entry,space='  ',level=1)
        rows.append((stamp,'  '+ET.tostring(entry,encoding='unicode')+'\n'))
    ET.indent(root,space='  ')
    header=ET.tostring(root,encoding='utf-8',xml_declaration=True).decode().split('</feed>')[0]
    return header,rows


def feed(items,now=None):
    instant=(now or datetime.now(timezone.utc)).astimezone(timezone.utc).strftime(STAMP)
    header,rows=feed_parts(items)
    shown=[(at,xml) for at,xml in rows if at<=instant]
    last=shown[0][0] if shown else '1970-01-01T00:00:00Z'
    return (header.replace('STAMP',last)+''.join(xml for _,xml in shown)+'</feed>\n').encode()


def function(items):
    # Precompute the XML once. The endpoint only checks publication times.
    # This avoids polling jobs, subscriber storage and one send per deploy.
    parts=json.dumps(feed_parts(items),ensure_ascii=False,separators=(',',':'))
    return (ROOT/'digest.mjs.in').read_text().replace('/*FEED_PARTS*/',parts)


def embedded(items):
    return json.dumps(validate(items),ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description='Prepend one new public atlas release. Reuse an existing entry to correct its wording.')
    parser.add_argument('title')
    parser.add_argument('note')
    parser.add_argument('--map',help='Featured atlas view to open from the log')
    args=parser.parse_args()
    item={'at':datetime.now(timezone.utc).strftime(STAMP),'title':args.title,'note':args.note}
    if args.map:
        item['map']=args.map
    items=load()
    if any((row['title'],row['note'])==(args.title,args.note) for row in items):
        parser.error('This entry is already in the log')
    items=validate([item,*items])
    from atlas_runtime import refresh
    if not refresh():
        print('Local atlas history unavailable. Keeping the last verified runtime snapshot.')
    LOG.write_text(json.dumps(items,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    if (ROOT.parent/'api').is_dir():
        (ROOT.parent/'api/digest.mjs').write_text(function(items))
    print(url(item['at']))

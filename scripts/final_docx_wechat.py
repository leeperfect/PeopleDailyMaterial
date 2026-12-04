"""用户提供的 DOCX 终稿：校验、官方查重、仅创建草稿并读回。"""
from __future__ import annotations
import argparse
import hashlib
import json
from datetime import datetime
from pathlib import Path
import subprocess
import sys
import requests
from urllib.parse import urlsplit
from bs4 import BeautifulSoup
from docx import Document
from modules.wechat_api import (get_access_token, response_json, utf8_json_payload,
    public_ip, draft_count, get_draft, upload_content_image, upload_permanent_image,
    add_draft, safe_network_message, WechatApiError)
from modules.writing_workflow import atomic_write_json
from scripts.publish_wechat_draft import validated_title, detect_gzh_theme, draft_article_payload

def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def listing():
    token=get_access_token(); offset=0; result=[]
    while True:
        try:
            response=requests.post('https://api.weixin.qq.com/cgi-bin/draft/batchget',
                params={'access_token':token},data=utf8_json_payload({'offset':offset,'count':20,'no_content':1}),
                headers={'Content-Type':'application/json; charset=utf-8'},timeout=30)
        except requests.RequestException as exc:
            raise WechatApiError(safe_network_message('检查草稿列表失败',exc)) from exc
        data=response_json(response); items=data.get('item') or []; result.extend(items)
        offset+=len(items)
        if offset>=int(data.get('total_count',0)) or not items: break
    if len(result)!=int(data.get('total_count',0)): raise RuntimeError('草稿列表未完整返回')
    return result

def visible(html):
    soup=BeautifulSoup(html,'html.parser')
    paragraphs=soup.find_all('p')
    return ''.join(p.get_text() for p in paragraphs) if paragraphs else soup.get_text()

def image_identity(url):
    parsed=urlsplit(url)
    if parsed.hostname!='mmbiz.qpic.cn': raise RuntimeError('微信返回非预期图片地址')
    return parsed.hostname, parsed.path.rsplit('/',1)[0], parsed.query

def main():
    parser=argparse.ArgumentParser(description='用户提供的 DOCX 终稿存为公众号草稿')
    parser.add_argument('--docx',required=True); parser.add_argument('--html',required=True)
    parser.add_argument('--title',required=True); parser.add_argument('--author',required=True)
    parser.add_argument('--record',required=True)
    args=parser.parse_args(); src=Path(args.docx).resolve(); html=Path(args.html).resolve(); record=Path(args.record).resolve()
    title=validated_title({'wechat_title':args.title},'',src)
    if title!=args.title or not args.author.strip() or len(args.author)>16: raise RuntimeError('标题或作者不合规')
    prior=json.loads(record.read_text(encoding='utf-8')) if record.exists() else None
    if prior and (prior.get('state')!='uploading' or prior.get('payload_sha256')): raise RuntimeError('已有草稿创建记录，请先只读核查，禁止重复创建')
    paras=Document(src).paragraphs; expected=[p.text for p in paras[1:] if p.text]
    fragment=html.read_text(encoding='utf-8'); soup=BeautifulSoup(fragment,'html.parser')
    actual=[p.get_text() for p in soup.find_all('p')]
    if expected!=actual: raise RuntimeError('排版与 DOCX 正文逐段不一致')
    imgs=soup.find_all('img'); paths=[(html.parent / str(i.get('src',''))).resolve() for i in imgs]
    if len(paths)!=3 or any(not p.is_file() or p.stat().st_size>=1000000 for p in paths): raise RuntimeError('配图数量或大小不符合要求')
    detect_gzh_theme(fragment)
    skill=Path.home()/'.codex/skills/gzh-design'
    for cmd in ([sys.executable,str(skill/'scripts/component_lint.py'),str(skill)],
                [sys.executable,str(skill/'scripts/validate_gzh_html.py'),str(html)],
                [sys.executable,str(Path(__file__).parent/'check_public_wording.py'),str(html.parent/'original.txt')]):
        r=subprocess.run(cmd,text=True,capture_output=True)
        if r.returncode or 'WARNING' in r.stdout or '必须改写 0 处，语境复核 0 处' not in r.stdout and 'check_public_wording.py' in cmd[1]:
            raise RuntimeError('离线检查未通过：'+r.stdout[-1200:]+r.stderr[-1200:])
    if (html.parent/'original.txt').read_text(encoding='utf-8').splitlines()!=expected: raise RuntimeError('用语检查文本与原稿不一致')
    public_ip(); draft_count()
    target=''.join(expected); before=listing()
    for item in before:
        mid=item.get('media_id');
        if not mid: raise RuntimeError('草稿列表返回无标识，无法查重')
        detail=get_draft(mid)
        for article in detail.get('news_item',[]):
            if article.get('title')==title or visible(article.get('content',''))==target:
                raise RuntimeError('发现同标题或同正文草稿，已停止创建，请核对')
    if prior and (prior.get('source_sha256')!=digest(src) or prior.get('html_sha256')!=digest(html) or prior.get('title')!=title or prior.get('author')!=args.author): raise RuntimeError('现有上传记录与原稿不一致')
    state=prior or {'state':'uploading','source_sha256':digest(src),'html_sha256':digest(html),
           'title':title,'author':args.author,'started_at':datetime.now().astimezone().isoformat(),
           'before_count':len(before),'images':[]}
    if prior and len(prior['images'])>len(paths): raise RuntimeError('已有图片记录异常')
    atomic_write_json(record,state)
    for n,(path,image) in enumerate(zip(paths,imgs)):
        if n<len(state['images']):
            item=state['images'][n]
            if item['sha256']!=digest(path) or item['path']!=str(path): raise RuntimeError('已有图片与当前文件不一致')
            url=item['url']
        else:
            url=upload_content_image(path)
            state['images'].append({'path':str(path),'sha256':digest(path),'url':url})
            atomic_write_json(record,state)
        image['src']=url
    cover=html.parent/'original-1.png'
    if state.get('cover_media_id'):
        if state.get('cover_sha256')!=digest(cover): raise RuntimeError('已有封面与原图不一致')
    else:
        state['cover_sha256']=digest(cover); state['cover_media_id']=upload_permanent_image(cover); atomic_write_json(record,state)
    content=str(soup)
    if visible(content)!=target or [x.get('src') for x in soup.find_all('img')]!=[x['url'] for x in state['images']]: raise RuntimeError('上传后正文或图片次序不一致')
    payload=draft_article_payload(title=title,author=args.author,digest='',content=content,metadata={},thumb_media_id=state['cover_media_id'])
    state['state']='add_started'; state['payload_sha256']=hashlib.sha256(json.dumps(payload,ensure_ascii=False,sort_keys=True).encode()).hexdigest(); atomic_write_json(record,state)
    mid=add_draft(payload)
    state.update(state='added',media_id=mid); atomic_write_json(record,state)
    detail=get_draft(mid); articles=detail.get('news_item',[])
    if len(articles)!=1: raise RuntimeError('已创建草稿，但读回篇数异常')
    article=articles[0]; back=BeautifulSoup(article.get('content',''),'html.parser')
    checks={'title':article.get('title')==title,'author':article.get('author')==args.author,
            'text':visible(str(back))==target,'image_order':[image_identity(x.get('src') or x.get('data-src') or '') for x in back.find_all('img')]==[image_identity(x['url']) for x in state['images']],
            'cover':article.get('thumb_media_id')==state['cover_media_id'],
            'placeholders':all(x in visible(str(back)) for x in ('【小程序卡片，位置：紧跟本段之后】','【广告组件，位置：本节末尾】'))}
    after=listing(); checks['one_added']=len(after)==len(before)+1 and any(x.get('media_id')==mid for x in after)
    state.update(state='verified' if all(checks.values()) else 'verification_failed',checks=checks,verified_at=datetime.now().astimezone().isoformat()); atomic_write_json(record,state)
    print(json.dumps({'media_id':mid,'checks':checks,'state':state['state']},ensure_ascii=False))
    if not all(checks.values()): raise RuntimeError('草稿已创建，但部分读回检查未通过，请勿重复创建')

if __name__=='__main__':
    try: main()
    except (RuntimeError,WechatApiError) as exc:
        print(str(exc),file=sys.stderr); sys.exit(1)

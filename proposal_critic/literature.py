"""Bounded public scholarly search: OpenAlex metadata/abstracts, arXiv fallback."""
import asyncio
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from urllib.parse import urlsplit

import requests

from .schemas import Paper, SearchRecord


def public_url(url):
    return isinstance(url, str) and urlsplit(url).scheme == 'https' and bool(urlsplit(url).hostname)


def decode_abstract(index):
    if not isinstance(index, dict):
        return ''
    words = [(position, word) for word, positions in index.items() for position in positions
             if isinstance(position, int) and 0 <= position < 1000]
    return ' '.join(w for _, w in sorted(words))[:6000]


def openalex(query):
    r = requests.get('https://api.openalex.org/works', params={'search': query, 'per-page': 4}, timeout=15)
    r.raise_for_status()
    papers = []
    for item in r.json().get('results', []):
        location = item.get('primary_location') or {}
        url = item.get('doi') or location.get('landing_page_url') or item.get('id')
        if not item.get('display_name') or not public_url(url):
            continue
        papers.append(dict(title=item['display_name'],
                           authors=[a['author']['display_name'] for a in item.get('authorships', [])[:4]],
                           year=item.get('publication_year'), url=url,
                           abstract=decode_abstract(item.get('abstract_inverted_index')), provider='OpenAlex'))
    return papers


def arxiv(query):
    terms = re.findall(r'[A-Za-z0-9-]+', query)[:12]
    if not terms:
        return []
    r = requests.get('https://export.arxiv.org/api/query',
                     params={'search_query': ' AND '.join('all:' + term for term in terms),
                             'max_results': 4, 'sortBy': 'relevance'}, timeout=15)
    r.raise_for_status()
    ns = {'a': 'http://www.w3.org/2005/Atom'}
    papers = []
    for entry in ET.fromstring(r.content).findall('a:entry', ns):
        url = entry.findtext('a:id', '', ns).replace('http://', 'https://', 1)
        if not url.startswith('https://arxiv.org/abs/'):
            continue
        date = entry.findtext('a:published', '', ns)
        papers.append(dict(title=' '.join(entry.findtext('a:title', '', ns).split()),
                           authors=[a.findtext('a:name', '', ns) for a in entry.findall('a:author', ns)[:4]],
                           year=int(date[:4]) if date[:4].isdigit() else None,
                           url=url, abstract=' '.join(entry.findtext('a:summary', '', ns).split())[:6000],
                           provider='arXiv'))
    return papers


def fetch(query):
    errors = []
    for provider in (openalex, arxiv):
        try:
            papers = provider(query)
            if papers:
                return papers, 'ok', '; '.join(errors)
        except Exception as exc:
            errors.append(f'{provider.__name__}: {type(exc).__name__}')
    return [], 'failed' if errors else 'empty', '; '.join(errors) or '未找到匹配结果'


async def search_literature(state, queries, emit):
    """Only service-returned source records enter the persistent evidence store."""
    for query in queries[:2]:
        query = query.strip()
        if not query or len(query) > 180 or re.search(r'https?://|[\w.+-]+@[\w.-]+\.|sk-[\w-]+', query):
            state.searches.append(SearchRecord(query='[拒绝不合适的检索词]', paper_ids=[], status='rejected',
                                               detail='仅允许短的公开学术关键词，不允许网址、邮箱或密钥'))
            continue
        cached = next((s for s in reversed(state.searches) if s.query == query and s.status == 'ok'), None)
        if cached:
            emit('status', f'复用已检索文献：{query}')
            continue
        emit('status', f'正在检索论文：{query}')
        records, status, detail = await asyncio.to_thread(fetch, query)
        ids = []
        for record in records:
            known = next((p for p in state.papers if p.url == record['url'] or
                          p.title.casefold() == record['title'].casefold()), None)
            if known:
                if known.id not in ids:
                    ids.append(known.id)
                continue
            if len(state.papers) >= 40:
                break
            paper = Paper(id=f'L{len(state.papers) + 1}', **record,
                          retrieved_at=datetime.now(timezone.utc).isoformat())
            state.papers.append(paper)
            ids.append(paper.id)
        state.searches.append(SearchRecord(query=query, paper_ids=ids, status=status, detail=detail))
        emit('status', f'检索完成：{len(ids)} 篇候选文献；正在判断相关性' if ids else '检索未获得可用论文，将明确说明证据不足')


def validate_citations(output, papers):
    known = {p.id: p for p in papers}
    ids = set(output.cited_paper_ids)
    for direction in output.candidate_directions:
        ids.update(direction.paper_ids)
    ids.update(re.findall(r'\[(L\d+)\]', output.user_message))
    if ids - known.keys():
        raise ValueError('输出引用了未实际检索到的文献，未保存本轮结果')
    # URLs are rendered from retrieved records, not generated from model memory.
    generated_urls = re.findall(r'https?://[^\s)\]>]+', output.user_message)
    if any(url not in {p.url for p in papers} for url in generated_urls):
        raise ValueError('输出包含未核验的文献链接，未保存本轮结果')
    output.cited_paper_ids = sorted(ids, key=lambda x: int(x[1:]))
    if ids:
        output.user_message += '\n\n**本轮参考文献（检索元数据/摘要，未核对全文）**\n' + '\n'.join(
            f'- [{i}] [{known[i].title}]({known[i].url}) · {known[i].year or "年份未提供"} · {known[i].provider}'
            for i in output.cited_paper_ids)

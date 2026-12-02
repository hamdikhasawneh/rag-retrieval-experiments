"""PDF text ingestion with stable provenance; no OCR or inference."""
import collections,hashlib,json,re
from pathlib import Path
import pymupdf as fitz
from environment import ROOT
from legacy_rules import extract_page_blocks
VERSION='five-manual-ingestion-1'
def clean(text):
    text=re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]',' ',text)
    text=re.sub(r'(?<=[A-Za-z])-\s*\n\s*(?=[a-z])','',text)
    return ' '.join(text.split())
def title_clean(text):
    text=clean(text)
    words=text.split()
    if len(words)>4 and sum(len(w)==1 for w in words)/len(words)>.65:
        text=''.join(words)
    return text
def registry():
    rows=json.loads((ROOT/'manuals.json').read_text(encoding='utf-8'))
    for row in rows:
        row['path']=str(ROOT.parent.parent/row['file'])
        p=Path(row['path'])
        if not p.is_file():raise FileNotFoundError(p)
        row['sha256']=hashlib.sha256(p.read_bytes()).hexdigest()
    return rows
def page_lines(page):
    result=[]
    for b in page.get_text('dict',flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES)['blocks']:
        for line in b.get('lines',[]):
            if abs(line.get('dir',(1,0))[1])>.2:continue
            spans=[s for s in line['spans'] if s['text'].strip()]
            if not spans:continue
            result.append(dict(text=clean(''.join(s['text'] for s in spans)),bbox=list(line['bbox']),
                size=max(s['size'] for s in spans),bold=any(re.search('Bold|Medium|Semibold',s['font'],re.I) for s in spans)))
    return result
def is_heading(line,profile):
    t=line['text']
    if not t or len(t)>160:return False
    if profile=='bmw':return line['bold'] and (line['size']>=12 or (len(t)<85 and t.endswith(':')))
    if profile=='porsche':return line['bold'] and line['size']>=9
    return (line['bold'] and line['size']>=8.5) or (len(t)<100 and sum(c.isalpha() for c in t)>5 and t.upper()==t)
def table_units(page,lines):
    """Use detected cell geometry, not find_tables.extract's damaged word spacing."""
    output=[];boxes=[];issues=[]
    try:tables=page.find_tables().tables
    except Exception as exc:return [],[],['table_detection_failed: '+str(exc)]
    for table in tables:
        if table.row_count<2 or table.col_count<2:continue
        cells=table.rows[0].cells
        headers=[(k,c,clean(page.get_text('text',clip=fitz.Rect(c)))) for k,c in enumerate(cells) if c]
        nonempty=[h for h in headers if h[2]]
        if len(nonempty)<2 or not all(re.search('[A-Za-z]',h[2]) for h in nonempty):continue
        nearby=[l for l in lines if 0<=table.bbox[1]-l['bbox'][3]<30]
        title=title_clean(' '.join(l['text'] for l in nearby[-2:]))
        notes=' '.join(l['text'] for l in lines if l['text'].startswith('*') and l['bbox'][1]>table.bbox[3]-2 and l['bbox'][1]<table.bbox[3]+24)
        made=[]
        if re.sub(r'\W','',nonempty[0][2]).upper()=='DRIVEMODES':
            # Headers can span several narrow gear-selection subcolumns.
            modes=nonempty[1:]
            for row in table.rows[1:]:
                labelcell=row.cells[0]
                if not labelcell:continue
                label=clean(page.get_text('text',clip=fitz.Rect(labelcell)))
                if not label:continue
                for j,(_,cell,mode) in enumerate(modes):
                    right=modes[j+1][1][0] if j+1<len(modes) else table.bbox[2]
                    region=fitz.Rect(cell[0],labelcell[1],right,labelcell[3])
                    value=clean(page.get_text('text',clip=region))
                    if not value:continue # Blank cells never mean unavailable.
                    made.append(dict(text=title+'. Drive mode: '+mode+'. '+label+': '+value+(' Footnotes: '+notes if notes else ''),
                                     section='Electronic locking differential',kind='table',bbox=list(region),headers=[title,mode,label]))
        else:
            # Ordinary row records retain each column name and cell association.
            for row in table.rows[1:]:
                values=[]
                for k,c,h in headers:
                    cell=row.cells[k] if k<len(row.cells) else None
                    if cell:
                        value=clean(page.get_text('text',clip=fitz.Rect(cell)))
                        if value:values.append(h+': '+value)
                if len(values)>=2:
                    made.append(dict(text=(title+'. ' if title else '')+'; '.join(values)+(' Footnotes: '+notes if notes else ''),
                                     section=title or 'Table',kind='table',bbox=list(row.bbox),headers=[h for _,_,h in headers]))
        if made:output.extend(made);boxes.append(list(table.bbox))
    return output,boxes,issues
def toyota_units(page,section):
    text=extract_page_blocks(page)['text'];paragraphs=[]
    for raw in re.split(r'\n\s*\n',text):
        t=' '.join(raw.split())
        if paragraphs and t and t[0].islower() and not re.search(r'[.!?:]$',paragraphs[-1]):paragraphs[-1]+=' '+t
        else:paragraphs.append(t)
    units=[]
    for t in paragraphs:
        restriction=re.search(r'\b(?:use|operat\w*)\b.*\bonly\b|\bonly\b.*\b(?:use|operat\w*)\b',t,re.I)
        condition=re.match(r'^if\b',t,re.I) and re.search(r'\b(?:function|system|feature)\b',t,re.I) and re.search(r'\b(?:not|cannot|never)\b',t,re.I)
        if units and len(t)<220 and (restriction or condition) and re.search(r'\b(?:function|system|feature)\b',t,re.I):units[-1]['text']+=' '+t
        elif len(t)>=70:units.append(dict(text=t,section=section,kind='toyota_original'))
    return units
def layout_units(page,profile,lines,table_boxes,previous_section):
    usable=[]
    for l in lines:
        x0,y0,x1,y1=l['bbox'];t=l['text']
        if not t or re.fullmatch(r'[\W\d_]+',t) or y0>page.rect.height*.95:continue
        if any(fitz.Rect(b).contains(fitz.Point((x0+x1)/2,(y0+y1)/2)) for b in table_boxes):continue
        if re.search(r'^(?:20\d\d BRONCO|PAGES|/ )',t):continue
        usable.append(l)
    # Body-line starts identify actual columns; full-width headings are separate.
    anchors=[]
    if profile=='ford':
        counts=collections.Counter(round(l['bbox'][0]/12)*12 for l in usable if len(l['text'])>15 and l['bbox'][2]-l['bbox'][0]<page.rect.width*.47 and not is_heading(l,profile))
        for x,count in counts.most_common():
            if count>=4 and all(abs(x-a)>70 for a in anchors):anchors.append(x)
            if len(anchors)==3:break
    anchors=sorted(anchors) or [0]
    wide=[l for l in usable if len(anchors)>1 and l['bbox'][2]-l['bbox'][0]>page.rect.width*.6 and is_heading(l,profile)]
    global_title=title_clean(wide[0]['text']) if wide else previous_section
    columns=[[] for _ in anchors]
    for l in usable:
        if l in wide:continue
        idx=min(range(len(anchors)),key=lambda k:abs(l['bbox'][0]-anchors[k]))
        columns[idx].append(l)
    out=[];last_section=global_title
    qualifier='If equipped.' if any(re.search(r'\*\s*if equipped',l['text'],re.I) for l in lines) else ''
    for column_index,col in enumerate(columns):
        col.sort(key=lambda l:(l['bbox'][1],l['bbox'][0]))
        section=global_title;parts=[];bbox=None;heading_star=False
        def flush():
            nonlocal parts,bbox
            text=clean(' '.join(parts))
            if text and re.search('[A-Za-z]',text):
                # Preserve short steps; only discard isolated decorative fragments.
                if len(text)>=12:
                    if heading_star and qualifier and 'if equipped' not in text.lower():text+=' '+qualifier
                    out.append(dict(text=text,section=section or 'Unclassified',kind='paragraph',bbox=bbox,column=column_index))
            parts=[];bbox=None
        for l in col:
            t=l['text']
            if is_heading(l,profile):
                # Consecutive heading lines belong together when vertically adjacent.
                if not parts and section and bbox and l['bbox'][1]-bbox[3]<8:
                    section=title_clean(section+' '+t)
                else:flush();section=title_clean(t)
                heading_star='*' in section;bbox=l['bbox'];last_section=section
                continue
            if t.lower() in ('needs update','*if equipped'):continue
            if len(' '.join(parts))>900 and parts[-1].endswith(('.','!','?')) and not re.match(r'^(?:if|when|unless|only|however|note|warning|\*|\d+[.)])\b',t,re.I):flush()
            parts.append(t)
            bbox=list(fitz.Rect(bbox)|fitz.Rect(l['bbox'])) if bbox else l['bbox']
        flush()
    return out,last_section
def ingest():
    manuals=registry();units=[];summary=[]
    for m in manuals:
        doc=fitz.open(m['path']);section='';start=len(units);page_notes=[];original_count=0
        for n,page in enumerate(doc,1):
            lines=page_lines(page)
            tables,boxes,issues=table_units(page,lines)
            if m['profile']=='toyota':
                spans=[s for b in page.get_text('dict',flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES)['blocks'] if 'lines' in b for l in b['lines'] for s in l['spans']]
                title=' '.join(s['text'].strip() for s in spans if 40<=s['bbox'][1]<75 and s['bbox'][0]<page.rect.width/2-10 and 10.4<=s['size']<=11.0).strip()
                if len(title)>5:section=title
                base=toyota_units(page,section);original_count+=len(base)
                # Keep the original Toyota units intact; tables are supplementary.
            else:base,section=layout_units(page,m['profile'],lines,boxes,section)
            for item in base+tables:
                t=item['text'];uid=m['manual_id']+':'+str(n)+':'+hashlib.sha256((item['section']+'|'+t).encode()).hexdigest()[:12]
                if any(u['unit_id']==uid for u in units[start:]):continue
                image_dependent=bool(re.search(r'(?:the\s+)?/\s*button|[\ufffd]',t))
                units.append(dict(item,unit_id=uid,manual_id=m['manual_id'],manual_name=m['name'],vehicle=m['vehicle'],model=m['model'],pdf_page=n,pdf_pages=[n],page=n,image_dependent=image_dependent,source_sha256=m['sha256']))
            page_notes.append(dict(page=n,table_records=len(tables),issues=issues,image_count=len(page.get_image_info()),text_characters=len(clean(page.get_text()))))
        summary.append(dict(manual_id=m['manual_id'],pages=len(doc),units=len(units)-start,toyota_original_units=original_count,page_notes=page_notes))
    fingerprint=hashlib.sha256(json.dumps({'version':VERSION,'manuals':manuals,'units':units},sort_keys=True).encode()).hexdigest()
    return {'version':VERSION,'corpus_sha256':fingerprint,'manuals':manuals,'units':units,'summary':summary}
if __name__=='__main__':
    import datetime
    data=ingest();path=ROOT/'results'/('ingestion-'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'.json')
    with path.open('x',encoding='utf-8') as f:json.dump(data,f,ensure_ascii=False,indent=2)
    print(json.dumps({'record':str(path),'summary':[{k:v for k,v in s.items() if k!='page_notes'} for s in data['summary']]}))

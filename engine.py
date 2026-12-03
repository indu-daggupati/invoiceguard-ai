"""Deterministic underwriting tools. All policies and records are synthetic."""
import csv, json, re, sqlite3, hashlib, math
from pathlib import Path
from datetime import date
from decimal import Decimal
import fitz
ROOT=Path(__file__).parent
ALPHABET='0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ'

def gst_checksum(s):
    total=0
    for i,c in enumerate(reversed(s)):
        n=ALPHABET.index(c)*(2 if i%2==0 else 1)
        total+=n//36+n%36
    return ALPHABET[(-total)%36]

def valid_gst(s):
    return bool(re.fullmatch(r'[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]',s or '')) and s[:2] in {f'{i:02}' for i in range(1,39)}|{'97','99'} and gst_checksum(s[:-1])==s[-1]

def extract(state):
    try:
        raw=state['raw']; name=state['filename']
        if len(raw)>5_000_000: raise ValueError('File exceeds 5 MB')
        if name.lower().endswith('.pdf'):
            with fitz.open(stream=raw,filetype='pdf') as doc:
                if len(doc)>20: raise ValueError('Too many pages')
                text='\n'.join(p.get_text() for p in doc)
        elif name.lower().endswith('.txt'): text=raw.decode('utf-8')
        else: raise ValueError('Unsupported file type')
        def field(label):
            matches=re.findall(r'^'+re.escape(label)+r':\s*([^\n]+)$',text,re.M|re.I)
            if len(matches)!=1: raise ValueError('Missing or ambiguous '+label)
            return matches[0].strip()
        inv={k:field(v) for k,v in {'number':'Invoice Number','seller':'Seller GSTIN','buyer':'Buyer GSTIN','issued':'Invoice Date','due':'Due Date','total':'Total INR'}.items()}
        inv['seller']=inv['seller'].upper(); inv['buyer']=inv['buyer'].upper()
        inv['number']=inv['number'].upper()
        inv['total']=float(Decimal(inv['total'].replace(',','')))
        inv['days']=(date.fromisoformat(inv['due'])-date.fromisoformat(inv['issued'])).days
        items=[]
        for line in text.splitlines():
            if line.startswith('Item:'):
                desc,qty,price=line[5:].split('|'); q=int(qty); p=Decimal(price)
                if q<=0 or not p.is_finite() or p<=0: raise ValueError('Invalid line item')
                items.append({'description':desc.strip(),'quantity':q,'unit_price':float(p),'amount':float(q*p)})
        if not items or not math.isfinite(inv['total']) or inv['total']<=0: raise ValueError('Missing items or invalid total')
        inv['items']=items
        inv['consistent']=abs(sum(i['amount'] for i in items)-inv['total'])<0.01 and 0<inv['days']<=180 and date.fromisoformat(inv['issued'])<=date.fromisoformat(state['as_of'])<date.fromisoformat(inv['due'])
        return {'invoice':inv,'trace':['Invoice parsed'],'flags':[],'points':{},'block':False,'reject':False,'sha256':hashlib.sha256(raw).hexdigest()}
    except Exception as e:
        return {'invoice':{},'trace':['Extraction failed'],'flags':[f'Extraction unavailable: {e}'],'points':{'Extraction':100},'block':True,'reject':False,'sha256':hashlib.sha256(state['raw']).hexdigest()}

def gst(state):
    inv=state['invoice']; flags=[]; points=0; block=False; reject=False
    try:
        records=json.loads((ROOT/'data/gst_records.json').read_text())
        for role in ('seller','buyer'):
            value=inv[role]
            if not valid_gst(value): flags.append(f'{role} GSTIN invalid'); block=True; points+=10
            elif value not in records: flags.append(f'{role} GST record unavailable'); block=True; points+=10
            elif records[value]['status']!='ACTIVE' or not records[value]['filing_current']:
                flags.append(f'{role} mock compliance failed'); block=True; points+=10
        if inv['buyer']!=state['debtor'].strip().upper(): flags.append('Debtor GSTIN mismatch'); block=True; points+=10
    except Exception: flags.append('GST lookup unavailable'); block=True; points=20
    return update(state,'GST compliance',min(points,20),flags,block,reject,'Mock GST checks completed')

def update(s,key,points,flags,block=False,reject=False,trace=''):
    return {'points':{**s['points'],key:points},'flags':s['flags']+flags,'block':s['block'] or block,'reject':s['reject'] or reject,'trace':s['trace']+[trace or key]}

def duplicate(s):
    i=s['invoice']; status='Clear'; flags=[]; points=0; block=False; reject=False
    try:
        with sqlite3.connect(':memory:') as db:
            db.execute('CREATE TABLE funded(seller TEXT, buyer TEXT, number TEXT, amount_paise INTEGER)')
            with (ROOT/'data/funded_invoices.csv').open() as f:
                db.executemany('INSERT INTO funded VALUES(?,?,?,?)',[(r['seller'],r['buyer'],r['number'],int(Decimal(r['amount'])*100)) for r in csv.DictReader(f)])
            if db.execute('SELECT 1 FROM funded WHERE seller=? AND number=?',(i['seller'],i['number'])).fetchone(): status='Confirmed duplicate'; points=30; reject=True
            elif db.execute('SELECT 1 FROM funded WHERE amount_paise=?',(round(i['total']*100),)).fetchone(): status='Suspicious amount match'; points=15; block=True
    except Exception: status='Unavailable'; points=30; block=True
    if status!='Clear': flags.append(status)
    return {**update(s,'Duplicate billing',points,flags,block,reject),'duplicate_status':status}

def finance(s):
    flags=[]; block=False; pd=None; repay=20; cash=20
    try:
        history=s['history']; total=int(history['total']); late=int(history['late']); defaults=int(history['defaults'])
        if total<=0 or min(late,defaults)<0 or late+defaults>total: raise ValueError('Invalid repayment counts')
        repay=round(20*(late*.5+defaults)/total)
        if defaults: flags.append(f'{defaults} past defaults')
    except Exception: flags.append('Repayment history missing or invalid'); block=True
    try:
        ledger=s['ledger']; net=[float(r['inflow'])-float(r['outflow']) for r in ledger]
        if len(net)!=6 or any(not math.isfinite(x) for x in net) or any(float(r[k])<0 for r in ledger for k in ('inflow','outflow')): raise ValueError()
        negative=sum(x<0 for x in net); coverage=sum(net)/6/(s['invoice']['total']*.8/max(1,s['invoice']['days']/30)) if s['invoice']['days']>0 else 0
        pd=round(100/(1+math.exp(-max(-50,min(50,-2+3*negative/6+2*max(0,1-coverage))))),2)
        cash=round(pd/5)
        if negative: flags.append(f'{negative}/6 months negative net cash flow')
    except Exception: flags.append('Six-month ledger missing or invalid'); block=True
    result=update(s,'Repayment',repay,flags,block)
    result['points']['Cash flow']=cash; result['default_probability']=pd
    return result

def consistency(s):
    ok=s['invoice']['consistent']; return update(s,'Invoice consistency',0 if ok else 10,[] if ok else ['Invoice total or dates inconsistent'],not ok)

def decide(s):
    score=min(100,sum(s['points'].values()))
    decision='Reject' if s['reject'] else 'Review' if s['block'] else 'Reject' if score>60 else 'Review' if score>30 else 'Approve'
    rate=round(11+score*.08,2) if decision=='Approve' else None
    return {'score':score,'decision':decision,'rate':rate,'trace':s['trace']+['Decision: '+decision]}

def run_reference(s):
    s={**s,**extract(s)}
    if s['invoice']:
        for fn in (gst,duplicate,finance,consistency): s.update(fn(s))
    return {**s,**decide(s)}

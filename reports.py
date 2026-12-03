from io import BytesIO
from html import escape
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer
from reportlab.lib.styles import getSampleStyleSheet

def pdf_report(s,term=False):
    if term and s['decision']!='Approve': raise ValueError('Term sheet blocked')
    i=s['invoice']; lines=['Synthetic demonstration only - not a binding credit offer',f"Invoice: {i.get('number','Unavailable')}",f"Decision: {s['decision']} | Risk score: {s['score']}/100",f"Annual rate: {s['rate']}%" if s['rate'] is not None else 'Rate: Not offered']
    if term:
        principal=i['total']*.8; interest=principal*s['rate']/100*i['days']/365
        lines += [f"Vendor GSTIN: {i['seller']}",f"Debtor GSTIN: {i['buyer']}",f"Invoice value: INR {i['total']:,.2f}",f"Proposed advance (80%): INR {principal:,.2f}",f"Illustrative simple interest: INR {interest:,.2f}",f"Due date: {i['due']}",'Subject to independent verification, documentation and final underwriter approval.']
    else:
        lines += [f"Duplicate status: {s.get('duplicate_status','Not run')}",f"Simulated default probability: {s.get('default_probability','Unavailable')}",f"SHA256: {s['sha256']}"]+[f'{k}: {v}' for k,v in s['points'].items()]+s['flags']+s['trace']
    buf=BytesIO(); styles=getSampleStyleSheet(); SimpleDocTemplate(buf).build([Paragraph('InvoiceGuard AI | '+('Indicative Term Sheet' if term else 'Underwriting Audit'),styles['Title'])]+[p for line in lines for p in (Paragraph(escape(str(line)),styles['BodyText']),Spacer(1,6))]); return buf.getvalue()

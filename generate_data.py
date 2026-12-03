from engine import ROOT,gst_checksum
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer
from reportlab.lib.styles import getSampleStyleSheet
import json,csv
seller='37ABCDE1234F1Z'; buyer='36PQRSX5678K1Z'; seller+=gst_checksum(seller); buyer+=gst_checksum(buyer)
(ROOT/'data/gst_records.json').write_text(json.dumps({x:{'status':'ACTIVE','filing_current':True} for x in (seller,buyer)},indent=2))
(ROOT/'data/demo.json').write_text(json.dumps({'debtor':buyer,'history':{'total':20,'late':2,'defaults':0},'ledger':[{'month':f'2026-{m:02}','inflow':300000,'outflow':120000} for m in range(6,12)]},indent=2))
with (ROOT/'data/funded_invoices.csv').open('w',newline='') as f:
 w=csv.writer(f);w.writerow(['seller','buyer','number','amount']);w.writerow([seller,buyer,'INV-OLD','400000'])
for name,num,amount,b in [('valid','INV-NEW',500000,buyer),('duplicate','INV-OLD',400000,buyer),('amount_match','INV-OTHER',400000,buyer),('invalid_gst','INV-BAD',500000,'INVALID')]:
 lines=['Invoice Number: '+num,'Seller GSTIN: '+seller,'Buyer GSTIN: '+b,'Invoice Date: 2026-12-01','Due Date: 2027-03-01',f'Item: Industrial supplies | 10 | {amount//10}',f'Total INR: {amount}']
 (ROOT/f'sample_invoices/{name}.txt').write_text('\n'.join(lines))
 styles=getSampleStyleSheet(); SimpleDocTemplate(str(ROOT/f'sample_invoices/{name}.pdf')).build([Paragraph('SYNTHETIC TAX INVOICE',styles['Title'])]+[Paragraph(x,styles['Normal']) for x in lines])
SimpleDocTemplate(str(ROOT/'sample_invoices/incomplete.pdf')).build([Paragraph('Unreadable or incomplete invoice fixture',getSampleStyleSheet()['Normal'])])

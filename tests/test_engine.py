import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pytest
from engine import ROOT,run_reference,valid_gst
from reports import pdf_report

def case(name):
 d=json.loads((ROOT/'data/demo.json').read_text()); return {**d,'raw':(ROOT/f'sample_invoices/{name}.pdf').read_bytes(),'filename':name+'.pdf','as_of':'2026-12-03'}
@pytest.mark.parametrize('name,expected',[('valid','Approve'),('duplicate','Reject'),('amount_match','Review'),('invalid_gst','Review'),('incomplete','Review')])
def test_cases(name,expected):
 s=run_reference(case(name)); assert s['decision']==expected; assert 0<=s['score']<=100; assert pdf_report(s).startswith(b'%PDF'); assert (s['rate'] is not None)==(expected=='Approve')
 if expected!='Approve':
  with pytest.raises(ValueError): pdf_report(s,True)
 else: assert pdf_report(s,True).startswith(b'%PDF')
def test_mismatch():
 d=case('valid'); d['debtor']='WRONG'; assert run_reference(d)['decision']=='Review'
def test_invalid_history():
 d=case('valid'); d['history']['total']=0; assert run_reference(d)['decision']=='Review'
def test_corrupt_pdf():
 d=case('valid'); d['raw']=b'broken'; assert run_reference(d)['decision']=='Review'
def test_gst():
 d=case('valid'); assert valid_gst(d['debtor']); assert not valid_gst(d['debtor'][:-1]+'!')
def test_graph():
 pytest.importorskip('langgraph'); from workflow import agent
 for name in ['valid','duplicate','amount_match','invalid_gst','incomplete']:
  d=case(name); assert agent.invoke(d)['decision']==run_reference(d)['decision']

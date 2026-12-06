import sys,unittest,json,subprocess,urllib.request,urllib.error,time,os
from pathlib import Path
P=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(P));import server
class Tests(unittest.TestCase):
 def test_demos(self):
  for name in server.SCENARIOS:
   d=server.demo(name);self.assertEqual(len(d['steps']),5);self.assertTrue(d['steps'][-1]['is_final']);self.assertEqual(d['result'],d['steps'][-1]['final_deliverable']);self.assertIn('заранее',d['notice'])
 def test_rag(self):
  x=server.retrieve('расписание занятия консультация');self.assertEqual(len(x),5);self.assertEqual(x[0]['file'],'schedule.md');self.assertTrue(all('source_id' in y for y in x))
 def test_invalid(self):
  for b in [{},{'role':'hacker','prompt':'x','mode':'demo','scenario':'debts'},{'role':'student','prompt':'','mode':'demo','scenario':'debts'}]:
   with self.assertRaises(server.Invalid):server.validate_task(b)
 def test_mock_live_retry_review(self):
  calls=0;reviewed=False
  def fake(msgs):
   nonlocal calls,reviewed
   calls+=1;d=json.loads(msgs[1]['content']);s=d['contract'];s['source_ids']=[d['kb'][0]['source_id']];s.update(status_badge='Проверка',speech='Работаю',findings='Результат тестового шага')
   if calls==1:return {'bad':1}
   if s['agent_id']=='reviewer' and d['review_return_option'] and not reviewed:s['next_agent_id']=d['review_return_option'];reviewed=True
   return s
  r=server.live('student','Проверка отчёта','',fake);self.assertEqual(len(r['steps']),7);self.assertEqual(calls,8);self.assertTrue(r['steps'][-1]['is_final']);self.assertEqual(r['steps'][3]['next_agent_id'],'planner')
 def test_limit(self):
  n=0
  def bad(m):
   nonlocal n;n+=1;return {}
  with self.assertRaises(server.LiveError):server.live('student','Проверка','',bad)
  self.assertEqual(n,3)
 def test_http(self):
  p=subprocess.Popen([sys.executable,str(P/'server.py'),'--port','8766'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
  try:
   for _ in range(50):
    try:
     with urllib.request.urlopen('http://127.0.0.1:8766/api/config',timeout=1) as r:config=json.load(r)
     break
    except Exception:time.sleep(.1)
   else:self.fail('HTTP server unavailable')
   self.assertIn('scenarios',config)
   with urllib.request.urlopen('http://127.0.0.1:8766/',timeout=3) as r:self.assertIn('Академический КУБ',r.read().decode())
   req=urllib.request.Request('http://127.0.0.1:8766/api/tasks',data=json.dumps({'role':'student','prompt':'План','mode':'demo','scenario':'debts'}).encode(),headers={'Content-Type':'application/json'})
   with urllib.request.urlopen(req,timeout=3) as r:d=json.load(r)
   self.assertEqual(d['mode'],'demo');self.assertEqual(len(d['steps']),5)
   (P/'history'/(d['task_id']+'.json')).unlink(missing_ok=True)
  finally:p.terminate();p.wait(timeout=5)
if __name__=='__main__':unittest.main(verbosity=2)

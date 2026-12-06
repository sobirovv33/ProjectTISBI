from playwright.sync_api import sync_playwright
from pathlib import Path
import subprocess,sys,time,urllib.request,json
P=Path(__file__).resolve().parent.parent
server=subprocess.Popen([sys.executable,str(P/'server.py'),'--port','8765'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
try:
 for _ in range(50):
  try:urllib.request.urlopen('http://127.0.0.1:8765/api/config',timeout=1);break
  except Exception:time.sleep(.1)
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox','--enable-webgl','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
  page=browser.new_page(viewport={'width':1600,'height':950},device_scale_factor=1)
  errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  page.goto('http://127.0.0.1:8765',wait_until='networkidle',timeout=40000)
  page.wait_for_function("!document.getElementById('start').disabled",timeout=30000)
  page.wait_for_timeout(1200)
  print('engine:',page.locator('#engine').inner_text(),'error:',page.locator('#error').inner_text())
  page.screenshot(path=str(P/'preview_web.png'))
  page.locator('#day').click();page.locator('#facade').click();page.wait_for_timeout(700);page.screenshot(path=str(P/'preview_night.png'))
  page.locator('#day').click();page.locator('#facade').click();page.locator('#ambient').click();page.locator('#speed').select_option('4');page.locator('#start').click()
  page.wait_for_function("document.querySelectorAll('.step').length===5 || document.getElementById('error').textContent.length>0",timeout=120000)
  page.wait_for_function("document.getElementById('progress').textContent==='Задача завершена'",timeout=60000)
  print('steps:',page.locator('.step').count(),'result:',page.locator('#result').inner_text()[:100],'errors:',errors,'fps:',page.locator('#fps').inner_text())
  page.screenshot(path=str(P/'preview_result.png'))
  assert not errors and page.locator('.step').count()==5 and 'План закрытия задолженностей' in page.locator('#result').inner_text()
  page.locator('#fixedDemo').click();page.wait_for_function("document.getElementById('sceneStatus').textContent.includes('Записанная')",timeout=30000);page.wait_for_timeout(800);assert not page.locator('#error').inner_text();print('fixed demo:',page.locator('#progress').inner_text())
  browser.close()
finally:server.terminate();server.wait(timeout=5)

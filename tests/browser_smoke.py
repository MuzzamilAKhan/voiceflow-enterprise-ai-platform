"""Run with installed Playwright and Chromium. Uses an isolated DB and loopback server."""
import os,sys,subprocess,tempfile,time,socket
from pathlib import Path
import httpx
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT))
from voiceflow.store import Store

def main():
    with tempfile.TemporaryDirectory() as temp:
        with socket.socket() as sock: sock.bind(('127.0.0.1',0)); port=sock.getsockname()[1]
        url=f'http://127.0.0.1:{port}'; db=f'sqlite:///{Path(temp)/"smoke.db"}'
        store=Store(db); store.create_user('demo','browser-test-password'); store.engine.dispose()
        env={**os.environ,'DATABASE_URL':db,'APP_ORIGIN':url,'VOICEFLOW_MODE':'demo','SECURE_COOKIE':'false','DAILY_TURNS':'100'}
        server=subprocess.Popen([sys.executable,'-m','uvicorn','app:app','--host','127.0.0.1','--port',str(port)],cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            for _ in range(100):
                try:
                    if httpx.get(url+'/health').status_code==200: break
                except httpx.HTTPError: time.sleep(.1)
            else: raise RuntimeError('server startup failed')
            with sync_playwright() as p:
                opts={'headless':True}
                if os.getenv('CHROMIUM_PATH'): opts['executable_path']=os.environ['CHROMIUM_PATH']; opts['args']=['--no-sandbox','--disable-dev-shm-usage']
                browser=p.chromium.launch(**opts); page=browser.new_page(viewport={'width':1440,'height':950}); errors=[]; page.on('pageerror',lambda err:errors.append(str(err)))
                page.goto(url);page.locator('#username').fill('demo');page.locator('#password').fill('browser-test-password');page.locator('#login-form button').click();page.locator('#workspace').wait_for(state='visible');page.locator('#conversations button').first.wait_for();
                page.get_by_role('button',name='Track an order').click();page.get_by_text('Shipped.',exact=False).wait_for(); print('PASS: sign-in, conversation creation and order lookup')
                page.get_by_role('button',name='Request a refund').click();page.get_by_text('human-review ticket will be created',exact=False).wait_for(); print('PASS: refund escalation')
                if os.getenv('CAPTURE_DIR'):
                    Path(os.environ['CAPTURE_DIR']).mkdir(exist_ok=True,parents=True);page.screenshot(path=str(Path(os.environ['CAPTURE_DIR'])/'voice-console.png'),full_page=True)
                page.get_by_role('button',name='02 · Evaluation & metrics').click();page.locator('#stats .stat').first.wait_for();page.get_by_role('button',name='Calculate WER').click();page.get_by_text('14.3% WER',exact=False).wait_for();print('PASS: metrics and WER calculation')
                if os.getenv('CAPTURE_DIR'): page.screenshot(path=str(Path(os.environ['CAPTURE_DIR'])/'evaluation.png'),full_page=True)
                page.get_by_role('button',name='03 · Human review').click();page.get_by_role('button',name='Close',exact=True).click();page.get_by_text('closed ·',exact=False).wait_for();print('PASS: ticket review and closure')
                page.reload();page.get_by_text('Shipped.',exact=False).wait_for();print('PASS: persisted history after refresh')
                page.get_by_role('button',name='Sign out').click();page.locator('#login').wait_for(state='visible');assert httpx.get(url+'/api/metrics').status_code==401;assert not errors,errors;print('PASS: sign-out and no browser JS errors');browser.close()
        finally: server.terminate();server.wait(timeout=10)
if __name__=='__main__': main()

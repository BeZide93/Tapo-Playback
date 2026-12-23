"""Browser playback smoke test using only generated video and a fake HA client."""
from playwright.sync_api import sync_playwright
from pathlib import Path
import base64
with sync_playwright() as w:
    browser=w.chromium.launch(executable_path=__import__('os').getenv('CHROMIUM','/usr/bin/chromium'), args=['--no-sandbox'])
    p=browser.new_page(viewport={"width":360,"height":780})
    p.on('pageerror',lambda exc:print(exc))
    p.set_content('<meta charset="utf-8"><tapo-playback></tapo-playback>')
    p.add_script_tag(path="custom_components/tapo_playback/frontend/tapo-playback.js")
    p.evaluate("""(video)=>{
      const el=document.querySelector('tapo-playback');
      el.setConfig({entity:'camera.test',name:'Demo'});
      el.hass={config:{time_zone:'Europe/Berlin'},callWS:async()=>({total:1,clips:[{duration:3,start:1798052000,token:'test'}]}),
       fetchWithAuth:async(path,init)=>{window.sig=init.signal;return new Response(Uint8Array.from(atob(video),c=>c.charCodeAt(0)))}};
    }""",base64.b64encode(Path('/tmp/test-fragment.mp4').read_bytes()).decode())
    p.locator('#open').click()
    p.locator('#prev').click()
    p.locator('#rows button').click()
    p.wait_for_timeout(1200)
    print(p.locator('p').text_content(),p.locator('video').evaluate('(v)=>[v.currentTime,v.duration,v.error?.message]'))
    assert p.locator('video').evaluate('(v)=>v.currentTime>0 && v.duration>=2.9')
    assert p.locator('dialog').evaluate('(d)=>d.scrollWidth<=d.clientWidth')
    p.locator('#close').click()
    p.wait_for_function('window.sig.aborted')
    print("Dialog close passed")
    browser.close()

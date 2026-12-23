"""Test thumbnail visibility and video playback with simulated media only."""
import base64
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

with sync_playwright() as w:
    browser = w.chromium.launch(executable_path=os.getenv("CHROMIUM", "/usr/bin/chromium"))
    p = browser.new_page(viewport={"width": int(os.getenv("VIEWPORT_WIDTH", "360")), "height": 780})
    errors = []
    p.on("pageerror", lambda exc: errors.append(str(exc)))
    p.set_content('<meta charset="utf-8"><tapo-playback></tapo-playback>')
    p.add_script_tag(path="custom_components/tapo_playback/frontend/tapo-playback.js")
    p.evaluate("""(video)=>{
      const el=document.querySelector('tapo-playback');
      const canvas=document.createElement('canvas');
      const jpg=canvas.toDataURL('image/jpeg').split(',')[1];
      window.requests=[];
      window.lists=0;
      window.noEvents=false;
      const kinds=[['motion'],['person'],['person','pet'],['vehicle'],[]];
      const bytes=str=>Uint8Array.from(atob(str),c=>c.charCodeAt(0));
      el.setConfig({entity:'camera.test',name:'Demo'});
      el.hass={config:{time_zone:'Europe/Berlin'},
        callWS:async()=>({total:40,load:++window.lists,clips:Array.from({length:40},(_,i)=>({
          duration:3,start:1798052000-i*60,token:String(i),events:noEvents?undefined:kinds[i%5]
        }))}),
        fetchWithAuth:async(path,init)=>{
          if(path.endsWith('/thumbnail')){
            const token=Number(JSON.parse(init.body).token);
            requests.push(token);
            if(token===1)return new Response(null,{status:204});
            return new Response(bytes(jpg),{headers:{'Content-Type':'image/jpeg'}});
          }
          window.sig=init.signal;
          return new Response(bytes(video));
        }};
    }""", base64.b64encode(Path('/tmp/test-fragment.mp4').read_bytes()).decode())
    p.locator('#open').click()
    p.locator('#prev').click()
    rows = p.locator('#rows button')
    p.wait_for_function("requests.includes(2)")
    assert rows.first.locator('img').evaluate('(img)=>img.naturalWidth>0')
    assert not rows.nth(1).locator('img').get_attribute('src')
    assert max(p.evaluate("requests")) < 8
    filters = p.locator('#filters')
    visible = p.locator('#rows button:visible')
    assert filters.is_visible()
    assert filters.evaluate('(d)=>d.scrollWidth<=d.clientWidth')
    loads = p.evaluate('lists')
    p.get_by_role('button', name='Person', exact=True).click()
    assert visible.count() == 16
    p.get_by_role('button', name='Tier', exact=True).click()
    assert visible.count() == 16  # each pet clip also has a person
    p.get_by_role('button', name='Fahrzeug', exact=True).click()
    assert visible.count() == 24
    assert p.evaluate('lists') == loads
    assert filters.locator('[aria-pressed=true]').count() == 3
    assert rows.nth(2).locator('.events ha-icon').count() == 2
    p.get_by_role('button', name='Alle', exact=True).click()
    assert visible.count() == 40
    p.get_by_role('button', name='Bewegung', exact=True).click()
    assert visible.count() == 8
    p.locator('#reload').click()
    p.wait_for_function('document.querySelector("tapo-playback").shadowRoot.querySelectorAll("#rows button:not([hidden])").length===40')
    rows.last.scroll_into_view_if_needed()
    p.wait_for_function("requests.includes(39)")
    assert not rows.first.locator('img').get_attribute('src')
    assert p.locator('#rows').evaluate('(d)=>d.scrollWidth<=d.clientWidth')
    rows.last.click()
    p.wait_for_function("document.querySelector('tapo-playback').shadowRoot.querySelector('video').currentTime>0.1")
    assert p.locator('video').evaluate('(v)=>v.duration>=2.9')
    assert p.locator('img[src]').count()==0
    assert p.locator('dialog').evaluate('(d)=>d.scrollWidth<=d.clientWidth')
    p.locator('#stop').click()
    p.wait_for_function('window.sig.aborted')
    p.locator('img[src]').first.wait_for()
    p.evaluate('window.noEvents=true')
    p.locator('#prev').click()
    filters.wait_for(state='hidden')
    assert visible.count() == 40
    p.locator('#close').click()
    p.locator('#rows button').first.wait_for(state='detached')
    assert not errors, errors
    print("Filters, visible rows, missing previews, scrolling, playback and cleanup passed")
    browser.close()

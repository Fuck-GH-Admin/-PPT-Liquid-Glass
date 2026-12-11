"""Opt-in desktop Chromium smoke test. Requires Playwright and a local browser."""
import base64
import io
import json
from pathlib import Path
import os
import sys
import tempfile

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"src"))
import studio


def background(w=1280,h=720):
    yy,xx=np.mgrid[0:h,0:w]/np.array([h,w]).reshape(2,1,1)
    out=np.stack([25+170*xx,47+155*xx,129+110*xx],axis=2)
    for y in [.17,.48,.65]:
        s=yy-y-.26*np.sin(4.4*xx+y*1.6)
        out+=np.exp(-s**2/.008)[:,:,None]*np.array([25,51,61])
        out-=np.exp(-(s-.093)**2/.016)[:,:,None]*np.array([52,35,5])
        out+=np.exp(-s**2/.000012)[:,:,None]*np.array([98,107,110])
    return Image.fromarray(out.clip(0,255).astype('uint8'))


def preview_pixels(src):
    with Image.open(io.BytesIO(base64.b64decode(src.split(',')[-1]))) as png:
        return np.asarray(png.convert('RGB'))


def run(browser,folder):
    studio.LIBRARY=folder/'styles-v1.json'
    page=browser.new_page(viewport={'width':1350,'height':880},device_scale_factor=1)
    page.set_default_timeout(15000)
    errors=[]
    page.on("pageerror",lambda ex:errors.append(str(ex)))
    page.on("dialog",lambda d:d.accept())
    page.on("console",lambda m: print(m.text[:180]) if m.type=='error' else None)
    bg=background()
    rect=(142,145,996,430)
    e=studio.Editor(bg,rect,"crystal",{})
    page.goto(e.start(launch=False))
    page.wait_for_selector('#apply:enabled')
    assert page.locator('[data-key]').count()==13
    assert page.locator('[data-key]').first.inner_text().strip()=='液态玻璃'
    assert page.get_attribute('[data-key=crystal]','aria-pressed')=='true'
    page.click('#type')
    assert page.is_visible('#sample')
    page.wait_for_function("document.querySelector('#art').naturalWidth>0")
    current=page.get_attribute('#art','src')
    page.click('#before')
    assert not page.is_visible('#sample') and current!=page.get_attribute('#art','src')
    page.click('#before')
    assert current==page.get_attribute('#art','src')
    # The split view must neither apply a preset nor disturb undo history.
    page.click('#compare')
    page.wait_for_selector('#split:visible')
    assert not page.is_visible('#art') and page.is_disabled('#apply') and page.is_disabled('#save')
    if os.environ.get("LG_COMPARE_SCREENSHOT"):
        page.screenshot(path=os.environ["LG_COMPARE_SCREENSHOT"], full_page=True)
    page.keyboard.press('Control+Enter')
    assert not e.done.is_set()
    liquid=e.image(dict(preset='liquid'),True)['asset']
    for position,expected in [('100',current),('0',liquid)]:
        page.locator('#balance').fill(position)
        src=page.locator('#split').evaluate('(canvas)=>canvas.toDataURL()')
        np.testing.assert_allclose(preview_pixels(src),preview_pixels(expected),atol=1)
    page.click('#compare')
    assert page.is_disabled('#undo') and page.is_visible('#art') and page.is_enabled('#save')
    assert current==page.get_attribute('#art','src')
    page.click('#compare')
    page.click('#pickLiquid')
    page.wait_for_selector('#apply:enabled')
    assert page.get_attribute('[data-key=liquid]','aria-pressed')=='true'
    assert page.get_attribute('#art','src').split(',')[1]==liquid
    if os.environ.get("LG_SCREENSHOT"):
        page.screenshot(path=os.environ["LG_SCREENSHOT"], full_page=True)
    page.click('#undo')
    page.wait_for_selector('#apply:enabled')
    assert current==page.get_attribute('#art','src')
    # Force an older request to be in flight when the last choice is made.
    with page.expect_request('**/preview'):
        page.locator('[data-key=amber]').click()
    page.locator('[data-key=jade]').click()
    page.fill('#ior-value','1.7')
    page.locator('#ior-value').blur()
    page.select_option('#readable','2')
    page.wait_for_selector('#apply:enabled')
    style=dict(preset='jade', options={'ior':1.7,'readable':2})
    assert page.get_attribute('#art','src').split(',')[1]==e.image(style,True)['asset']
    page.fill('#styleName','暮色')
    page.click('#save')
    page.wait_for_selector('#load:enabled')
    with page.expect_download() as download:
        page.click('#export')
    filename=folder/'saved.json'
    download.value.save_as(filename)
    data=json.loads(filename.read_text(encoding='utf-8'))
    assert data['styles']==[dict(name='暮色',**style)]
    page.click('#remove')
    page.wait_for_selector('#load:disabled')
    page.set_input_files('#file',filename)
    page.wait_for_selector('#load:enabled')
    page.click('#reset')
    page.click('#load')
    page.wait_for_selector('#apply:enabled')
    page.click('#apply')
    page.wait_for_selector('#finish:not([hidden])')
    assert e.result['options']==style['options'] and e.result['preset']=='jade'
    assert e.result['asset']==studio.encode(e.image(style))
    other=studio.Editor(bg,rect,"crystal",{})
    page.goto(other.start(launch=False))
    page.wait_for_selector('#apply:enabled')
    assert page.locator('#styles option').first.inner_text()=='暮色'
    page.click('#cancel')
    page.wait_for_selector('#finish:not([hidden])')
    assert other.done.is_set() and other.result is None
    anim=studio.Editor(bg,rect,"jade",{},loop=1.5)
    page.goto(anim.start(launch=False))
    page.wait_for_selector('#apply:enabled')
    page.select_option('#mode','fusion')
    page.fill('#gap-value','0.25')
    page.locator('#gap-value').blur()
    page.wait_for_selector('#apply:enabled')
    assert page.is_visible('#transport')
    assert not page.is_visible('#compare')
    assert page.get_attribute('#scrub','max')=='17'
    page.locator('#scrub').fill('0')
    assert page.inner_text('#play')=='播放'
    joined=page.get_attribute('#art','src')
    page.locator('#scrub').fill('9')
    assert joined!=page.get_attribute('#art','src')
    page.click('#play')
    assert page.inner_text('#play')=='暂停'
    page.click('#apply')
    page.wait_for_selector('#finish:not([hidden])')
    assert anim.result==dict(preset='jade',mode='fusion',options={'period':1.5,'gap':.25},status='applied')
    print("Chromium passed: split controls, 18 frames, seek, play and hand off for embedding")
    turn=studio.Editor(bg,(370,200,540,300),"crystal",{},rotation=31)
    page.goto(turn.start(launch=False))
    page.wait_for_selector('#apply:enabled')
    assert page.locator('#mode').is_disabled()
    assert page.locator('#quick button').count()==3
    assert '31°' in page.locator('#rotationNote').inner_text()
    page.locator('#quick button').nth(2).click()
    page.wait_for_selector('#apply:enabled')
    assert page.input_value('#readable')=='2'
    after=page.get_attribute('#art','src')
    page.click('#undo')
    page.wait_for_selector('#apply:enabled')
    assert page.input_value('#readable')=='0'
    page.keyboard.press('Control+Shift+z')
    page.wait_for_selector('#apply:enabled')
    assert after==page.get_attribute('#art','src')
    page.keyboard.press('Control+Enter')
    page.wait_for_selector('#finish:not([hidden])')
    assert turn.result['options']['readable']==2
    more=studio.Editor(bg,(370,200,540,300),"jade",{})
    page.goto(more.start(launch=False))
    page.wait_for_selector('#apply:enabled')
    assert page.locator('#quick button').count()==4
    page.locator('#quick button').last.click()
    page.wait_for_selector('#apply:enabled')
    assert page.is_visible('#transport')
    page.keyboard.press('Escape')
    page.wait_for_selector('#finish:not([hidden])')
    assert more.done.is_set() and more.result is None
    print('Chromium passed: rotated preview, shortcuts, bundled styles, undo and redo')
    assert not errors,errors
    print("Chromium passed: thumbnails, compare, superseded preview, numeric edit, backing, save, JSON round trip, load, exact PNG apply, cancel")


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
        with p.chromium.launch(executable_path=os.environ.get('LG_CHROME'),headless=True) as browser:
            run(browser,Path(tmp))

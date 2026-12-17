"""Exercise real application behavior at a project subpath; no live API required."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
import os
import shutil
import tempfile
import threading
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass

def main():
    screenshots=ROOT/'browser-checks';screenshots.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as temporary:
        shutil.copytree(ROOT/'dist',Path(temporary)/'distropilot')
        server=ThreadingHTTPServer(('127.0.0.1',0),partial(QuietHandler,directory=temporary));threading.Thread(target=server.serve_forever,daemon=True).start()
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH'),args=['--no-sandbox'])
                page=browser.new_page(viewport={'width':1360,'height':1000});errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
                page.route('**/api/distropilot/project?*',lambda route:route.fulfill(json={'fetched_at':'2026-11-25T01:00:00Z','data':[{'repo':'debian_13','version':'3.50','srcname':'extra-live-project <img src=x>'}]}))
                page.goto(f'http://127.0.0.1:{server.server_port}/distropilot/');page.locator('#workspace').wait_for(state='visible')
                page.locator('#canada summary').click()
                page.locator('#canada-project').select_option('nginx')
                assert 'Arch Linux' in page.locator('#canada-versions').inner_text()
                assert 'project=nginx' in page.locator('#canada-compare').get_attribute('href')
                with page.expect_popup() as target:
                    page.locator('#canada-compare').click()
                target.value.locator('#table-head').get_by_text('Arch Linux').wait_for()
                assert 'nginx' in target.value.locator('#table-body tr').first.inner_text()
                target.value.close()
                page.locator('#canada summary').click()
                assert page.locator('#table-body tr').count()==4
                assert page.locator('#software-browser article').count()==12
                page.locator('#software-search').fill('firefox')
                assert page.locator('#software-results').inner_text().startswith('1 match from')
                page.get_by_role('button',name='Add Firefox to wishlist',exact=True).click()
                assert page.get_by_role('button',name='Remove firefox',exact=True).is_visible()
                page.locator('#software-search').fill('');page.locator('#software-category').select_option('Backup & files')
                assert 'restic' in page.locator('#software-browser').inner_text();assert 'Firefox' not in page.locator('#software-browser').inner_text()
                page.locator('#release-search').fill('Arch');page.get_by_label('Arch Linux',exact=True).check()
                assert 'Rolling release' in page.locator('#releases').inner_text();assert 'Arch Linux' in page.locator('#table-head').inner_text()
                page.locator('#release-search').fill('Mint');assert 'No indexed release matches' in page.locator('#releases').inner_text()
                page.locator('.coverage-note summary').click();assert 'does not cover Mint-specific packages' in page.locator('#coverage-notes').inner_text()
                page.locator('#release-search').fill('');page.locator('#software-category').select_option('')
                page.locator('.custom-project summary').click()
                page.locator('#project').fill('extra-live-project');page.locator('#add').click();page.get_by_role('button',name='Remove extra-live-project',exact=True).wait_for()
                assert '3.50' in page.locator('#table-body').inner_text();assert page.locator('img').count()==0
                page.get_by_label('extra-live-project migration notes').fill('Check extensions before migration');page.locator('#save').click();page.get_by_role('button',name='Remove extra-live-project',exact=True).click();page.locator('#restore').click()
                assert page.get_by_label('extra-live-project migration notes').input_value()=='Check extensions before migration'
                with page.expect_download() as download:page.locator('#export').click()
                value=json.loads(Path(download.value.path()).read_text());assert value['wishlist'][-1]=='extra-live-project';assert value['capture']['projects']['extra-live-project']['checked_at']=='2026-11-25T01:00:00Z'
                page.route('**/api/distropilot/project?*',lambda route:route.fulfill(status=429,headers={'Retry-After':'2','Access-Control-Allow-Origin':'*','Access-Control-Expose-Headers':'Retry-After'},json={'error':'busy'}))
                page.locator('#refresh-project').select_option('extra-live-project');page.locator('#refresh').click();page.wait_for_function("!document.getElementById('refresh').disabled");assert 'Retry in 2' in page.locator('#status').inner_text(),page.locator('#status').inner_text()
                assert '3.50' in page.locator('#table-body').inner_text()
                page.screenshot(path=str(screenshots/'desktop.png'),full_page=True)
                page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth');page.screenshot(path=str(screenshots/'mobile.png'),full_page=True)
                page.get_by_role('link',name='Compare AlmaLinux 10 and Rocky Linux 10 RPMs').click()
                page.get_by_label('Find a package').fill('php-fpm')
                assert page.locator('#rpm-rows tr:visible').count()==1
                page.reload()
                assert page.get_by_label('Find a package').input_value()=='php-fpm'
                page.get_by_role('link', name='AlmaLinux 9 vs AlmaLinux 10', exact=True).click()
                page.get_by_role('combobox', name='Show', exact=True).select_option('different')
                assert page.locator('#rpm-rows tr:visible').count()>0
                assert page.locator('#rpm-rows tr:visible:not([data-state="different"])').count()==0
                page.get_by_label('Find a package').fill('q-no-such-rpm')
                assert 'No package names' in page.locator('#rpm-count').inner_text()
                assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
                images=[
                    dict(id='debian:test',kind='Linux',title='debian-13.8.0-amd64-netinst.iso',size_bytes=800000000),
                    dict(id='live',kind='Linux',title='debian-live-13.8.0-amd64-gnome.iso',size_bytes=4000000000),
                    dict(id='unknown',kind='Linux',title='Other image',size_bytes=None)]
                for image in images:
                    image.update(checked_at='2026-12-03',availability='available')
                page.route('**/openseed/data/catalogue.json',lambda route:route.fulfill(json=dict(checked_at='2026-12-03',items=images)))
                path=f'http://127.0.0.1:{server.server_port}/distropilot/records/install-images/'
                page.goto(path+'?a=debian%3Atest&speed=3000')
                page.wait_for_selector('#pair-chart article')
                assert page.locator('#a').input_value()=='debian:test'
                assert page.locator('#speed').input_value()=='3000'
                page.get_by_role('button',name='Debian netinst vs GNOME').click()
                assert '5×' in page.inner_text('#difference')
                page.locator('#speed').select_option('0.056')
                assert 'speed=0.056' in page.locator('#pair-chart a').first.get_attribute('href')
                page.locator('#b').select_option('unknown')
                page.reload()
                page.wait_for_selector('#pair-chart article')
                assert 'No matching' in page.inner_text('#pair-chart')
                assert 'missing' in page.inner_text('#difference')
                page.locator('#compare summary').click()
                page.set_viewport_size({'width':320,'height':800})
                assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
                page.goto(path+'?a=replaced')
                page.wait_for_selector('#pair-chart article')
                assert 'no longer listed' in page.inner_text('#notice')
                page.route('**/openseed/data/catalogue.json',lambda route:route.fulfill(status=503))
                page.reload()
                page.get_by_text('The two catalogues could not be compared.',exact=False).wait_for()
                assert page.locator('#compare').is_hidden()
                assert not errors,errors;browser.close()
            print('Browser checks passed: searchable categories/releases, rolling policy, Mint coverage, extra project, safe source text, saved evidence, export, rate limit and mobile layout')
        finally:server.shutdown()
if __name__=='__main__':main()

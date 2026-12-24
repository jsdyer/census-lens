"""Exercise a complete Census edition including small-screen controls and exports."""
from browser_smoke import QuietHandler, ROOT, ThreadingHTTPServer, partial, threading, sync_playwright


def exercise(page,base):
    errors=[]
    page.on('pageerror',lambda e: errors.append(str(e)))
    page.set_default_timeout(40000)
    page.goto(base+'2026-release-calendar.html#age')
    page.fill('#topic-search','nonexistent')
    page.evaluate("dispatchEvent(new HashChangeEvent('hashchange'))")
    assert 'No matching' in page.inner_text('#match')
    page.goto(base+'growth/#left=5915001&right=1209034')
    page.locator('#app').wait_for()
    assert '132,603' in page.inner_text('#cards')
    page.click('#reset')
    assert '28,963' in page.inner_text('#cards')
    page.fill('#leftFind','Sainte Sophie Halifax')
    assert 'Sainte-Sophie' in page.locator('#left option:checked').inner_text()
    page.click('#coasts')
    page.select_option('#measure','4')
    assert 'Occupied dwellings' in page.inner_text('#cards')
    page.click('#country');page.reload();page.locator('#app').wait_for()
    assert page.input_value('#right')=='11124' and page.input_value('#measure')=='4'
    assert '36,991,981' in page.inner_text('#cards')
    with page.expect_download() as download:page.click('#save')
    assert '5915001' in download.value.path().read_text()
    for w in (1280,840,390,320):
        page.set_viewport_size(dict(width=w,height=910))
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'),w
    page.select_option('#region','59');page.click('#board button:first-child')
    assert page.input_value('#right').startswith('59')
    page.fill('#leftFind','zzznomatch')
    assert page.locator('#save').is_disabled()
    page.click('#coasts')
    assert '1209034' in page.get_attribute('#profile','href')
    assert not errors,errors


if __name__=='__main__':
    server=ThreadingHTTPServer(('127.0.0.1',0),partial(QuietHandler,directory=str(ROOT/'dist')))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    with sync_playwright() as p:
        b=p.chromium.launch();exercise(b.new_page(),f'http://127.0.0.1:{server.server_port}/');b.close()
    server.shutdown()
    print('Growth comparison verified.')

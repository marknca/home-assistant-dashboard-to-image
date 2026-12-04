import asyncio
from dataclasses import replace
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

from aiohttp import web
from aiohttp.test_utils import TestServer

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'dashboard_png'))
from renderer import Config, ConfigError, RenderError, ha_dashboard_url, png_size, render_once, write_png


class HAConfigTests(unittest.TestCase):
    def test_shared_output_can_rotate_between_html_and_ha(self):
        from catalog import Store, validate_settings
        from manager import Manager
        root = Path('/homeassistant')
        rows = [{'id':'html','name':'HTML','config':{}}, {'id':'ha','name':'HA','config':{
            'source_type':'home_assistant','ha_access_token':'private-test-token','filename':'ha.png',
            'ha_dashboard_path':'/dashboard-office/main'
        }}]
        settings = validate_settings({'dashboards':rows,'outputs':[{'id':'shared','name':'Shared',
            'filename':'shared.png','mode':'rotation','anchor':0,'rotation':[
                {'dashboard_id':'html','duration_seconds':10},{'dashboard_id':'ha','duration_seconds':10}]}]},root)
        manager = Manager(Store(root/'private.json',root),settings)
        self.assertEqual(manager.jobs(0)['output:shared'].config.source_type,'html')
        selected = manager.jobs(10)['output:shared'].config
        self.assertEqual(selected.source_type,'home_assistant')
        self.assertEqual(selected.ha_access_token,'private-test-token')
        self.assertEqual(selected.ha_dashboard_path,'/dashboard-office/main')
        self.assertEqual(selected.filename,'shared.png')

    def test_legacy_defaults_remain_html(self):
        config = Config.from_mapping({}, Path('/homeassistant'))
        self.assertEqual(config.source_type, 'html')
        self.assertEqual(config.source, '/homeassistant/dashboard/dashboard.html')

    def test_ha_config_does_not_require_a_local_file(self):
        config = Config.from_mapping({'source_type': 'home_assistant', 'source': '',
                                     'ha_access_token': 'private-test-token'}, Path('/homeassistant'))
        self.assertNotIn('private-test-token', repr(config))
        self.assertEqual(ha_dashboard_url(config.base_url, config.ha_dashboard_path), 'http://homeassistant:8123/lovelace/0')

    def test_paths_same_origin_urls_and_queries(self):
        for path in ['/dashboard-office/main', '/lovelace/0?kiosk', 'http://ha:8123/lovelace/0']:
            self.assertTrue(ha_dashboard_url('http://ha:8123', path).startswith('http://ha:8123/'))
        self.assertEqual(ha_dashboard_url('https://HA:443/', '/lovelace/0'), 'https://ha/lovelace/0')

    def test_invalid_auth_and_navigation_are_rejected(self):
        for extra in [{'source_type':'invalid'}, {'ha_access_token':''}, {'ha_access_token':None},
                      {'ha_access_token':'secret\r\nHeader:value'}, {'ha_access_token':'secret token'},
                      *({'ha_dashboard_path': path} for path in ['', '//other.test/x', 'https://other.test/x',
                        'http://user:secret@ha:8123/x', 'javascript:alert(1)', '/auth/authorize', '/api/states',
                        '/local/page.html', '/lovelace/../auth', '/lovelace/%2e%2e/auth', '/%2fother.test/x', '/\\other.test'])]:
            options = {'source_type':'home_assistant', 'ha_access_token':'secret-test-token', 'base_url':'http://ha:8123', **extra}
            with self.subTest(extra=extra), self.assertRaises(ConfigError) as caught:
                Config.from_mapping(options, Path('/homeassistant'))
            self.assertNotIn('secret', str(caught.exception))


@unittest.skipUnless(os.environ.get('RUN_BROWSER_TESTS') == '1', 'Set RUN_BROWSER_TESTS=1 for Chromium tests')
class HABrowserTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.mode = 'good'
        self.headers = []
        self.ws_authenticated = False
        self.foreign_token = None
        self.executable = os.environ.get('BROWSER_EXECUTABLE')

        async def foreign(request):
            self.headers.append(('foreign', request.headers.get('Authorization')))
            return web.Response(text='''<script>parent.postMessage({foreignToken: localStorage.getItem('hassTokens')}, '*')</script>''', content_type='text/html')
        other = web.Application()
        other.router.add_get('/', foreign)
        other_server = TestServer(other)
        await other_server.start_server()
        self.addAsyncCleanup(other_server.close)
        self.foreign_url = str(other_server.make_url('/'))

        async def api(request):
            self.headers.append(('api', request.headers.get('Authorization')))
            if self.mode == 'redirect-auth':
                raise web.HTTPFound(self.foreign_url)
            return web.json_response({'message':'API running.'}, status=401 if self.mode == 'invalid-token' else 200)

        async def websocket(request):
            ws = web.WebSocketResponse()
            await ws.prepare(request)
            await ws.send_json({'type':'auth_required'})
            auth = await ws.receive_json()
            self.ws_authenticated = auth == {'type':'auth','access_token':'private-test-token'}
            await ws.send_json({'type':'auth_ok' if self.ws_authenticated else 'auth_invalid'})
            async for _ in ws:
                pass
            return ws

        async def report(request):
            self.foreign_token = (await request.json()).get('foreignToken')
            return web.Response()

        async def document(request):
            self.headers.append(('document', request.headers.get('Authorization')))
            if self.mode == 'login':
                return web.Response(text='<body>Log in</body>', content_type='text/html')
            if self.mode == 'redirect-dashboard' and request.path.startswith('/lovelace'):
                raise web.HTTPFound('/other-dashboard/0')
            image = '<img width="20" height="20" src="/broken.png">' if self.mode == 'broken-image' else ''
            html = '''<style>body{margin:0}home-assistant{display:block}</style><home-assistant></home-assistant>
            <script>
            const tokens=JSON.parse(localStorage.getItem('hassTokens'));
            const ws=new WebSocket(location.origin.replace('http','ws')+'/api/websocket');
            ws.onmessage=async ({data})=>{
              const message=JSON.parse(data);
              if(message.type==='auth_required') ws.send(JSON.stringify({type:'auth',access_token:tokens.access_token}));
              if(message.type!=='auth_ok') return;
              await new Promise(resolve=>setTimeout(resolve,150));
              const app=document.querySelector('home-assistant');
              app.hass={connected:true,states:{fixture:{}},config:{}};
              const outer=app.attachShadow({mode:'open'});
              outer.innerHTML='<ha-panel-lovelace style="display:block"></ha-panel-lovelace>';
              const panel=outer.firstElementChild.attachShadow({mode:'open'});
              panel.innerHTML='<hui-root style="display:block"></hui-root>';
              const root=panel.firstElementChild;
              root.lovelace={config:{views:[{path:'main'}]}};
              const content=root.attachShadow({mode:'open'});
              content.innerHTML='<hui-view style="display:block;height:300px;background:#4c9">Live dashboard</hui-view>';
              const view=content.firstElementChild;view.index=0;
              view.attachShadow({mode:'open'}).innerHTML=IMAGE_HTML+'<img loading="lazy" style="position:absolute;top:10000px" src="/never.png">';
              const iframe=document.createElement('iframe');iframe.src=FOREIGN_URL;document.body.append(iframe);
            };
            window.addEventListener('message',event=>{
              if(event.origin!==new URL(FOREIGN_URL).origin)return;
              fetch('/report',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(event.data)});
            });
            </script>'''.replace('IMAGE_HTML', json.dumps(image)).replace('FOREIGN_URL', json.dumps(self.foreign_url))
            return web.Response(text=html, content_type='text/html')

        app = web.Application()
        app.router.add_get('/api/', api)
        app.router.add_get('/api/websocket', websocket)
        app.router.add_post('/report', report)
        app.router.add_get('/broken.png', lambda request: web.Response(status=404))
        app.router.add_get('/never.png', lambda request: web.Response(status=404))
        app.router.add_get('/{path:.*}', document)
        self.server = TestServer(app)
        await self.server.start_server()
        self.addAsyncCleanup(self.server.close)
        self.config = Config.from_mapping({'source_type':'home_assistant', 'ha_access_token':'private-test-token',
            'ha_dashboard_path':'/lovelace/main', 'base_url':str(self.server.make_url('/')).rstrip('/'),
            'width':640,'height':480,'render_delay_ms':300,'timeout_seconds':5}, self.root)

    async def render(self, config=None):
        return await render_once(config or self.config, self.root, self.executable)

    async def test_live_connection_shadow_view_and_origin_scoped_token(self):
        self.foreign_token = 'not-checked'
        result = await self.render()
        self.assertEqual(png_size(result.read_bytes()), (640,480))
        self.assertTrue(self.ws_authenticated)
        self.assertEqual(self.foreign_token, None)
        self.assertIn(('api','Bearer private-test-token'), self.headers)
        self.assertIn(('foreign',None), self.headers)
        self.assertTrue(all(header is None for kind,header in self.headers if kind != 'api'))

    async def test_auth_redirect_login_wrong_view_and_images_keep_previous_png(self):
        output = write_png(self.root,'dashboard.png',b'previous')
        for mode, path, message in [
            ('invalid-token','/lovelace/main','rejected the access token'),
            ('redirect-auth','/lovelace/main','redirected the authentication'),
            ('login','/lovelace/main','Home Assistant connection'),
            ('redirect-dashboard','/lovelace/main','different dashboard'),
            ('good','/lovelace/missing','view did not load'),
            ('broken-image','/lovelace/main','image failed'),
        ]:
            self.mode = mode
            with self.subTest(mode=mode,path=path), self.assertRaisesRegex(RenderError,message) as caught:
                await self.render(replace(self.config,ha_dashboard_path=path))
            self.assertNotIn('private-test-token',str(caught.exception))
            self.assertEqual(output.read_bytes(),b'previous')

    async def test_html_mode_does_not_receive_the_ha_token(self):
        source = self.root / 'dashboard.html'
        source.write_text('''<body><script>
        if(!localStorage.getItem('hassTokens'))document.body.dataset.ready='true';
        </script></body>''')
        output = await self.render(replace(self.config,source_type='html',source=str(source),ready_selector='body[data-ready="true"]'))
        self.assertEqual(png_size(output.read_bytes()), (640,480))


if __name__ == '__main__':
    unittest.main()

import os, sys, io, gzip, asyncio, json, glob, shutil, sqlite3, traceback, contextlib, urllib.parse
import toga
from toga.style import Pack
from toga.style.pack import COLUMN

BRIDGE_JS = '<script>window.__BRIDGE_QUEUE=window.__BRIDGE_QUEUE||[];window.addEventListener("message",function(e){if(e.data)window.__BRIDGE_QUEUE.push(e.data);});</script>'

class StandaloneNodeApp(toga.App):
    def _boot_log(self, msg):
        for p in (os.path.join(str(self.paths.logs), 'boot_trace.txt'), '/sdcard/Download/pocket_chess_boot.txt'):
            try:
                os.makedirs(os.path.dirname(p), exist_ok=True)
                with open(p, 'a', encoding='utf-8') as f:
                    f.write(msg + '\n')
            except Exception:
                pass

    def import_db_from_path(self, src_path):
        try:
            src_path = str(src_path).strip()
            if not os.path.isfile(src_path):
                raise FileNotFoundError(f'Database file not found or inaccessible: {src_path}')
            fname = os.path.basename(src_path)
            dst_path = os.path.join(self.work_dir, fname)
            shutil.copyfile(src_path, dst_path)
            self.execute_and_render()
        except Exception as exc:
            self.render_crash_report(exc, stage='Load External DB')

    async def pick_external_db(self, widget=None, **kwargs):
        try:
            found = []
            search_dirs = [
                '/sdcard/Download',
                '/storage/emulated/0/Download',
                '/sdcard/Documents',
                '/sdcard/Android/data/org.visualide.pocket_chess_ai_nested/files',
            ]
            seen = set()
            for d in search_dirs:
                try:
                    if os.path.isdir(d):
                        for fn in sorted(os.listdir(d)):
                            if fn.endswith(('.db', '.sqlite', '.sqlite3')) and fn not in seen:
                                seen.add(fn)
                                full_p = os.path.join(d, fn)
                                sz_mb = round(os.path.getsize(full_p) / (1024 * 1024), 1)
                                found.append((fn, full_p, sz_mb))
                except Exception:
                    pass
            rows_html = ''.join(
                f'<div style="display:flex;justify-content:space-between;align-items:center;background:#161b22;border:1px solid #30363d;padding:10px;border-radius:8px;margin-bottom:8px;">'
                f'<div><b>{fn}</b><div style="font-size:11px;color:#8b949e;">{sz} MB - {fp}</div></div>'
                f'<button onclick="importPath({json.dumps(fp)})" style="background:#238636;color:#fff;border:none;padding:8px 12px;border-radius:6px;font-weight:bold;">Import</button></div>'
                for fn, fp, sz in found
            ) or '<div style="color:#8b949e;font-size:12px;margin-bottom:10px;">No .db files auto-detected in Downloads yet (Android Scoped Storage may hide non-media files until copied to Android/data/org.visualide.pocket_chess_ai_nested/files/).</div>'
            html = (
                '<body style="background:#0d1117;color:#e6edf3;font-family:sans-serif;padding:16px;">'
                '<h3 style="margin:0 0 8px;">Load External Database (.db)</h3>'
                '<p style="font-size:12px;color:#8b949e;line-height:1.4;">Import a large SQLite database (such as <code>gm_positions.db</code>) into app storage without bundling it in the APK.</p>'
                + rows_html +
                '<div style="background:#161b22;border:1px solid #30363d;padding:12px;border-radius:8px;margin-top:10px;">'
                '<div style="font-size:12px;font-weight:bold;margin-bottom:6px;">Or enter full file path:</div>'
                '<input id="db-path-inp" type="text" value="/sdcard/Android/data/org.visualide.pocket_chess_ai_nested/files/gm_positions.db" style="width:100%;padding:8px;border-radius:6px;border:1px solid #30363d;background:#0d1117;color:#e6edf3;font-size:12px;margin-bottom:8px;"/>'
                '<div style="display:flex;gap:8px;">'
                '<button onclick="importPath(document.getElementById(\'db-path-inp\').value)" style="flex:1;background:#2f81f7;color:#fff;border:none;padding:8px 12px;border-radius:6px;font-weight:bold;">Import Path</button>'
                '<button onclick="window.postMessage({type:\'ide_rerender\'},\'*\')" style="background:#30363d;color:#fff;border:none;padding:8px 12px;border-radius:6px;">Cancel</button>'
                '</div></div>'
                '<div style="background:#161b22;border:1px solid #30363d;padding:12px;border-radius:8px;margin-top:10px;">'
                '<div style="font-size:12px;font-weight:bold;margin-bottom:6px;">Or pick directly from Downloads (Scoped Storage Safe):</div>'
                '<input id="db-file-inp" type="file" style="width:100%;color:#e6edf3;font-size:12px;margin-bottom:8px;" onchange="streamPickedFile(this.files[0])"/>'
                '<div id="stream-prog" style="font-size:11px;color:#7ee787;"></div>'
                '</div>'
                '<script>'
                'function importPath(p){document.body.innerHTML=\'<h3 style="padding:20px;color:#e6edf3;">Copying \'+p+\'...</h3>\';window.postMessage({type:\'ide_import_db_path\',path:p},\'*\');}'
                'async function streamPickedFile(file){'
                'if(!file)return;'
                'const prog=document.getElementById(\'stream-prog\');'
                'const CHUNK=512*1024;'
                'const total=Math.ceil(file.size/CHUNK);'
                'window.postMessage({type:\'ide_stream_db_start\',name:file.name},\'*\');'
                'for(let i=0;i<total;i++){'
                'const slice=file.slice(i*CHUNK,(i+1)*CHUNK);'
                'const buf=await slice.arrayBuffer();'
                'let bin=\'\',bytes=new Uint8Array(buf);'
                'for(let j=0;j<bytes.length;j++)bin+=String.fromCharCode(bytes[j]);'
                'window.postMessage({type:\'ide_stream_db_chunk\',name:file.name,b64:btoa(bin),done:(i===total-1)},\'*\');'
                'prog.textContent=\'Importing \'+file.name+\': \'+Math.round(((i+1)/total)*100)+\'%\';'
                'await new Promise(r=>setTimeout(r,20));'
                '}'
                '}'
                '</script>'
                '</body>' + BRIDGE_JS
            )
            self.webview.set_content('https://local.bridge', html)
        except Exception as exc:
            self.render_crash_report(exc, stage='Load External DB')

    def startup(self):
        self._boot_log('=== STARTUP BEGIN ===')
        self.main_window = toga.MainWindow(title='Pocket Chess AI (Nested)')
        try:
            self.commands.add(toga.Command(self.pick_external_db, text='Load External DB (.db)', group=toga.Group.FILE))
        except Exception as cmd_e:
            self._boot_log(f'Command menu note: {cmd_e}')
        try:
            self.webview = toga.WebView(style=Pack(flex=1))
            try:
                self.webview.on_navigation_starting = self.on_web_nav
            except Exception as nav_e:
                self._boot_log(f'on_navigation_starting note: {nav_e}')
            self.main_window.content = toga.Box(children=[self.webview], style=Pack(direction=COLUMN, flex=1))
            self.main_window.show()
            try:
                self.add_background_task(self._poll_bridge_queue)
            except Exception:
                asyncio.ensure_future(self._poll_bridge_queue(self))
        except Exception:
            self._boot_log('WebView init failed:\n' + traceback.format_exc())
            err_box = toga.MultilineTextInput(value=traceback.format_exc(), readonly=True, style=Pack(flex=1))
            self.main_window.content = toga.Box(children=[err_box], style=Pack(direction=COLUMN, flex=1))
            self.main_window.show()
            return

        self.webview.set_content('https://local.bridge', '<body style="background:#0d1117;color:#e6edf3;font-family:sans-serif;padding:20px;"><h3>Starting app & unpacking assets...</h3></body>')
        self._boot_log('WebView mounted')
        try:
            self.session_overrides = {}
            self.work_dir = str(self.paths.data)
            os.makedirs(self.work_dir, exist_ok=True)
            os.chdir(self.work_dir)
            ext_dir = '/sdcard/Android/data/org.visualide.pocket_chess_ai_nested/files'
            if os.path.isdir(ext_dir):
                for efn in os.listdir(ext_dir):
                    dst = os.path.join(self.work_dir, efn)
                    if not os.path.exists(dst):
                        try:
                            os.symlink(os.path.join(ext_dir, efn), dst)
                        except Exception:
                            shutil.copyfile(os.path.join(ext_dir, efn), dst)
            self._boot_log(f'work_dir={self.work_dir}')
            bundle_dir = os.path.dirname(__file__)
            if bundle_dir not in sys.path:
                sys.path.insert(0, bundle_dir)
            for fn in os.listdir(bundle_dir):
                self._boot_log(f'asset: {fn}')
                if fn.endswith('.db.gz'):
                    dst = os.path.join(self.work_dir, fn[:-3])
                    if not os.path.exists(dst):
                        with gzip.open(os.path.join(bundle_dir, fn), 'rb') as f_in, open(dst, 'wb') as f_out:
                            shutil.copyfileobj(f_in, f_out)
                elif fn.endswith(('.txt', '.csv', '.json', '.db')):
                    dst = os.path.join(self.work_dir, fn)
                    if not os.path.exists(dst):
                        shutil.copyfile(os.path.join(bundle_dir, fn), dst)
            self._boot_log('Assets unpacked; running workflow')
            self.execute_and_render()
        except Exception as exc:
            self._boot_log('STARTUP CRASH:\n' + traceback.format_exc())
            self.render_crash_report(exc, stage='Startup')

    async def _poll_bridge_queue(self, widget=None, **kwargs):
        while True:
            await asyncio.sleep(0.15)
            try:
                raw = await self.webview.evaluate_javascript("JSON.stringify((window.__BRIDGE_QUEUE||[]).splice(0))")
                if not raw:
                    continue
                if isinstance(raw, str):
                    items = json.loads(raw)
                    if isinstance(items, str):
                        items = json.loads(items)
                else:
                    items = raw
                for msg in (items or []):
                    if isinstance(msg, dict):
                        self._handle_bridge_msg(msg)
            except Exception:
                pass

    async def _pick_input_file_for_field(self, field_name):
        try:
            picked = await self.dialog(toga.OpenFileDialog(title=f'Select file for {field_name}'))
            if not picked:
                return
            src_path = str(picked)
            fname = os.path.basename(src_path)
            shutil.copyfile(src_path, os.path.join(self.work_dir, fname))
            self.session_overrides[field_name] = fname
            self.execute_and_render()
        except Exception as e:
            self.render_crash_report(e, stage='File Input Picker')

    def _copy_to_android_clipboard(self, text):
        try:
            from java import jclass
            Context = jclass('android.content.Context')
            ClipData = jclass('android.content.ClipData')
            act = self._impl.native
            cm = act.getSystemService(Context.CLIPBOARD_SERVICE)
            cm.setPrimaryClip(ClipData.newPlainText('VisualIDE', str(text)))
        except Exception:
            pass

    def _handle_bridge_msg(self, msg):
        try:
            mtype = msg.get('type')
            if mtype == 'ide_reset_state':
                with sqlite3.connect('blocks.db') as conn:
                    conn.execute('CREATE TABLE IF NOT EXISTS app_state (key TEXT PRIMARY KEY, value TEXT NOT NULL)')
                    conn.execute('DELETE FROM app_state')
                self.session_overrides.clear()
                self.execute_and_render({'move_uci': ''})
            elif mtype == 'ide_field_update' and msg.get('field'):
                self.session_overrides[msg['field']] = msg.get('value', '')
                self.execute_and_render()
            elif mtype == 'ide_run_inputs' and isinstance(msg.get('inputs'), dict):
                self.session_overrides.update(msg['inputs'])
                self.execute_and_render()
            elif mtype == 'ide_pick_file' and msg.get('field'):
                asyncio.ensure_future(self._pick_input_file_for_field(msg['field']))
            elif mtype == 'ide_copy_text':
                self._copy_to_android_clipboard(msg.get('text', ''))
            elif mtype == 'ide_import_db_path' and msg.get('path'):
                self.import_db_from_path(msg['path'])
            elif mtype == 'ide_rerender':
                self.execute_and_render()
            elif mtype == 'ide_stream_db_start' and msg.get('name'):
                open(os.path.join(self.work_dir, os.path.basename(msg['name']) + '.part'), 'wb').close()
            elif mtype == 'ide_stream_db_chunk' and msg.get('name'):
                import base64 as _b64
                fn = os.path.basename(msg['name'])
                part_p = os.path.join(self.work_dir, fn + '.part')
                with open(part_p, 'ab') as _fout:
                    _fout.write(_b64.b64decode(msg.get('b64', '')))
                if msg.get('done'):
                    os.replace(part_p, os.path.join(self.work_dir, fn))
                    self.execute_and_render()
        except Exception as e:
            self.render_crash_report(e, stage='WebView Bridge')

    def on_web_nav(self, widget, url, **kwargs):
        prefix = 'https://local.bridge'
        if url.startswith(prefix):
            raw = urllib.parse.unquote(url[len(prefix):])
            try:
                msg = json.loads(raw)
                if msg.get('type') == 'ide_reset_state':
                    with sqlite3.connect('blocks.db') as conn:
                        conn.execute('CREATE TABLE IF NOT EXISTS app_state (key TEXT PRIMARY KEY, value TEXT NOT NULL)')
                        conn.execute('DELETE FROM app_state')
                    self.execute_and_render({'move_uci': ''})
                elif msg.get('type') == 'ide_field_update' and msg.get('field'):
                    self.execute_and_render({msg['field']: msg.get('value', '')})
            except Exception as e:
                self.render_crash_report(e, stage='WebView Bridge')
            return False
        return True

    def render_crash_report(self, exc, stage='Runtime', overrides=None, out_buf='', err_buf=''):
        tb = traceback.format_exc()
        node_crash = None
        if '__NODE_CRASH_JSON__' in err_buf:
            clean_err, blob = err_buf.split('__NODE_CRASH_JSON__', 1)
            err_buf = clean_err.strip()
            try:
                node_crash = json.loads(blob.splitlines()[0])
            except Exception:
                pass
        bundle = {
            'app_name': 'Pocket Chess AI (Nested)',
            'stage': stage,
            'python': sys.version,
            'platform': sys.platform,
            'work_dir': getattr(self, 'work_dir', ''),
            'files': os.listdir('.') if os.path.exists('.') else [],
            'overrides': overrides or {},
            'node_crash': node_crash,
            'stdout': out_buf[-4000:],
            'stderr': err_buf[-4000:],
            'traceback': tb,
        }
        try:
            log_dir = str(self.paths.logs)
            os.makedirs(log_dir, exist_ok=True)
            with open(os.path.join(log_dir, 'last_crash.json'), 'w', encoding='utf-8') as f:
                json.dump(bundle, f, indent=2)
        except Exception:
            pass
        summary = f"{node_crash.get('block_id')} ({node_crash.get('node_id')}): {node_crash.get('error')}" if node_crash else f"{type(exc).__name__}: {exc}"
        raw_json = json.dumps(bundle, indent=2).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
        html = f"""<body style="background:#0d1117;color:#f0f6fc;font-family:sans-serif;padding:14px;">
        <h3 style="color:#ff7b72;margin:0 0 6px;">APK Crash ({stage})</h3>
        <div style="background:#161b22;border:1px solid #f85149;padding:10px;border-radius:6px;margin-bottom:10px;font-size:13px;">{summary}</div>
        <div style="display:flex;gap:8px;margin-bottom:10px;flex-wrap:wrap;">
          <button onclick="copyBundle()" style="background:#238636;color:#fff;border:none;padding:8px 12px;border-radius:6px;font-weight:bold;">Copy Debug Bundle</button>
          <button onclick="window.location.href='https://local.bridge'+encodeURIComponent(JSON.stringify({{type:'ide_reset_state'}}))" style="background:#30363d;color:#fff;border:none;padding:8px 12px;border-radius:6px;">Reset State & Retry</button>
        </div>
        <pre id="bundle" style="background:#161b22;color:#ffa657;padding:10px;border-radius:6px;overflow-x:auto;font-size:11px;white-space:pre-wrap;">{raw_json}</pre>
        <script>function copyBundle(){{const t=document.getElementById('bundle').innerText;const ta=document.createElement('textarea');ta.value=t;document.body.appendChild(ta);ta.select();document.execCommand('copy');document.body.removeChild(ta);if(navigator.clipboard)navigator.clipboard.writeText(t).catch(()=>{{}});alert('Debug bundle copied!');}}</script></body>"""
        self.webview.set_content('https://local.bridge', html)

    def execute_and_render(self, overrides=None):
        import time as _time, base64 as _b64
        merged = dict(getattr(self, 'session_overrides', {}))
        if overrides:
            merged.update(overrides)
        t0 = _time.time()
        out_io, err_io = io.StringIO(), io.StringIO()
        try:
            with contextlib.redirect_stdout(out_io), contextlib.redirect_stderr(err_io):
                from pocket_chess_ai_nested import workflow_engine
                workflow_engine.run_workflow(merged)
        except (Exception, SystemExit) as exc:
            self.render_crash_report(exc, stage='Workflow Execution', overrides=merged, out_buf=out_io.getvalue(), err_buf=err_io.getvalue())
            return
        html_files = sorted([f for f in glob.glob('*.html') if os.path.getmtime(f) >= t0 - 1.0], key=os.path.getmtime, reverse=True)
        if not html_files:
            html_files = sorted(glob.glob('*.html'), key=os.path.getmtime, reverse=True)
        if html_files:
            with open(html_files[0], 'r', encoding='utf-8') as f:
                html = f.read()
            self.webview.set_content('https://local.bridge', html + BRIDGE_JS)
            return
        parts = ['<body style="background:#0d1117;color:#e6edf3;font-family:sans-serif;padding:16px;"><h3>Workflow Completed</h3>']
        for img_f in sorted(glob.glob('*.png') + glob.glob('*.jpg'), key=os.path.getmtime, reverse=True)[:4]:
            if os.path.getmtime(img_f) >= t0 - 2.0:
                mime = 'image/png' if img_f.endswith('.png') else 'image/jpeg'
                b64 = _b64.b64encode(open(img_f, 'rb').read()).decode('ascii')
                parts.append(f'<div style="margin:10px 0;"><div style="font-size:12px;color:#8b949e;">{img_f}</div><img src="data:{mime};base64,{b64}" style="max-width:100%;border-radius:8px;border:1px solid #30363d;"/></div>')
        logs = (out_io.getvalue() + '\n' + err_io.getvalue()).strip().replace('&', '&amp;').replace('<', '&lt;')
        if logs:
            parts.append(f'<pre style="background:#161b22;padding:12px;border-radius:8px;color:#7ee787;white-space:pre-wrap;font-size:12px;">{logs}</pre>')
        parts.append('</body>' + BRIDGE_JS)
        self.webview.set_content('https://local.bridge', ''.join(parts))

def main():
    return StandaloneNodeApp('Pocket Chess AI (Nested)', 'org.visualide.pocket_chess_ai_nested')

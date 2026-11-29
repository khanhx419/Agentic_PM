"""Live Preview cho mã Frontend (.tsx) do Frontend Developer Agent sinh ra.

Nguyên tắc: KHÔNG sửa mã gốc của agent trên đĩa. Mọi xử lý chỉ diễn ra trong bộ nhớ:
  1. Lấy mã của story (ưu tiên stories_report.json = đúng mã đang hiển thị trên Hub,
     sau đó mới tới output/stories/<ID>_impl.tsx).
  2. Biên dịch TSX -> CommonJS (esbuild nếu có trên máy, nếu không dùng Babel trên trình duyệt).
     Import được giữ nguyên và được nối vào một hàm require() giả lập:
       react / react-dom      -> React 18 UMD thật
       axios                  -> gọi qua fetch giả lập
       react-router-dom       -> Link/useNavigate giả lập (không rời trang)
       *.css, thư viện khác   -> stub an toàn (icon/component rỗng)
  3. Chọn đúng component chính: export default > export có tên (cuối cùng, bỏ qua
     ErrorBoundary/Provider) > khai báo PascalCase cấp cao nhất.
"""
import html as html_lib
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Optional

# Các khai báo PascalCase ở đầu dòng (cấp cao nhất của file)
_TOP_DECL = re.compile(
    r'^(export\s+)?(default\s+)?(?:async\s+)?(?:function\*?|const|let|var|class)\s+([A-Z][A-Za-z0-9_]*)',
    re.M,
)
_EXPORT_LIST = re.compile(r'^export\s*\{([^}]*)\}', re.M)
_EXPORT_DEFAULT_NAME = re.compile(r'^export\s+default\s+([A-Z][A-Za-z0-9_]*)\s*;?\s*$', re.M)


def load_story_code(root: Path, story_id: str) -> Optional[str]:
    """Mã TSX của story: lấy từ báo cáo lần chạy gần nhất, nếu không có thì đọc tệp."""
    report = root / 'output' / 'stories_report.json'
    if report.is_file():
        try:
            for story in json.loads(report.read_text(encoding='utf-8')):
                if story.get('id') == story_id and story.get('type') == 'FRONTEND' and story.get('code'):
                    return story['code']
        except (ValueError, TypeError, AttributeError):
            pass
    tsx_file = root / 'output' / 'stories' / f'{story_id}_impl.tsx'
    if tsx_file.is_file():
        return tsx_file.read_text(encoding='utf-8', errors='replace')
    return None


def _analyse(code: str):
    """Danh sách tên component khai báo cấp cao nhất và tên được export (theo thứ tự)."""
    declared, exported, default_name = [], [], None
    for m in _TOP_DECL.finditer(code):
        name = m.group(3)
        if name not in declared:
            declared.append(name)
        if m.group(1):
            if m.group(2):
                default_name = name
            elif name not in exported:
                exported.append(name)
    for m in _EXPORT_LIST.finditer(code):
        for part in m.group(1).split(','):
            bits = part.strip().split(' as ')
            local, alias = bits[0].strip(), bits[-1].strip()
            if alias == 'default' and local[:1].isupper():
                default_name = local
            elif local[:1].isupper() and local not in exported:
                exported.append(local)
    m = _EXPORT_DEFAULT_NAME.search(code)
    if m:
        default_name = m.group(1)
    return declared, exported, default_name


def _redirect_navigation(code: str) -> str:
    """window.location.href = ... sẽ làm rời khỏi trang preview -> chuyển vào bộ điều hướng giả."""
    code = re.sub(r'\b(?:window\.)?location\.href\s*=(?!=)', '__previewLocation.href =', code)
    code = re.sub(r'\b(?:window\.)?location\.(assign|replace)\s*\(', r'__previewLocation.\1(', code)
    return code


def _esbuild_compile(code: str) -> Optional[str]:
    esbuild_bin = shutil.which('esbuild')
    if not esbuild_bin:
        return None
    try:
        proc = subprocess.run(
            [esbuild_bin, '--loader=tsx', '--format=cjs', '--jsx=transform',
             '--jsx-factory=React.createElement', '--jsx-fragment=React.Fragment'],
            input=code, capture_output=True, text=True, encoding='utf-8', timeout=10,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout
    except Exception:
        return None
    return None


def _js(value) -> str:
    """JSON an toàn khi nhúng vào <script>."""
    return json.dumps(value, ensure_ascii=False).replace('</', '<\\/').replace('<!--', '<\\!--')


def build_preview_html(story_id: str, raw_code: str) -> str:
    declared, exported, default_name = _analyse(raw_code)
    source = _redirect_navigation(raw_code)
    compiled = _esbuild_compile(source)
    babel_tag = '' if compiled else '<script src="https://unpkg.com/@babel/standalone@7.24.7/babel.min.js"></script>'
    title = html_lib.escape(f'{story_id}_impl.tsx')
    config = {
        'storyId': story_id,
        'filename': f'{story_id}_impl.tsx',
        'source': source,
        'compiled': compiled,
        'declared': declared,
        'exported': exported,
        'defaultName': default_name,
    }
    return _TEMPLATE.replace('__TITLE__', title).replace('__BABEL__', babel_tag).replace('__CONFIG__', _js(config))


_TEMPLATE = r"""<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Live Preview · __TITLE__</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <script src="https://unpkg.com/react@18.3.1/umd/react.development.js" crossorigin></script>
  <script src="https://unpkg.com/react-dom@18.3.1/umd/react-dom.development.js" crossorigin></script>
  __BABEL__
</head>
<body class="min-h-screen bg-slate-950 text-slate-100 p-4">
  <div class="max-w-3xl mx-auto space-y-3">
    <div class="text-center">
      <span class="text-xs font-semibold px-3 py-1 rounded-full bg-blue-950 text-blue-300 border border-blue-800">Live Preview · Mã gốc từ Frontend Developer Agent (không chỉnh sửa)</span>
      <h1 class="text-lg font-bold mt-2">__TITLE__ <span id="comp-name" class="text-slate-400 font-normal text-sm"></span></h1>
    </div>
    <div id="events" class="space-y-1"></div>
    <div id="root"></div>
  </div>
  <script>
  (function () {
    var CFG = __CONFIG__;
    var eventsBox = document.getElementById('events');

    function note(kind, text) {
      var colors = {
        ok: 'bg-emerald-950 border-emerald-800 text-emerald-300',
        nav: 'bg-indigo-950 border-indigo-800 text-indigo-300',
        api: 'bg-slate-900 border-slate-700 text-slate-300',
        err: 'bg-rose-950 border-rose-800 text-rose-200'
      };
      var div = document.createElement('div');
      div.className = 'text-xs px-3 py-1.5 rounded border ' + (colors[kind] || colors.api);
      div.textContent = text;
      eventsBox.appendChild(div);
      while (eventsBox.children.length > 6) eventsBox.removeChild(eventsBox.firstChild);
    }

    function showFatal(title, err) {
      var msg = String((err && (err.message || err)) || 'Lỗi không xác định');
      document.getElementById('root').innerHTML =
        '<div class="p-4 bg-rose-950 border border-rose-800 rounded-xl text-rose-200 text-sm space-y-2">' +
        '<b></b><pre class="whitespace-pre-wrap text-xs"></pre></div>';
      document.querySelector('#root b').textContent = title;
      document.querySelector('#root pre').textContent = msg;
    }

    if (!window.React || !window.ReactDOM) {
      return showFatal('Không tải được React từ CDN (unpkg.com).', 'Kiểm tra kết nối Internet rồi tải lại trang.');
    }
    var R = window.React, RD = window.ReactDOM;
    var h = R.createElement;
    window.process = window.process || { env: { NODE_ENV: 'development' } };

    // ---- Backend giả lập: mọi fetch của component đều trả về JSON thành công ----
    var realFetch = window.fetch ? window.fetch.bind(window) : null;
    var counter = 1000;
    function mockPayload(url, method, body) {
      counter += 1;
      var ref = 'BK-' + counter;
      var data = Object.assign({ id: counter }, body || {});
      return Object.assign({}, body || {}, {
        success: true, ok: true, status: 'success',
        message: 'Thành công (Mock API)',
        id: counter, bookingRef: ref, reference: ref, referenceId: ref, bookingId: ref,
        appointmentId: counter, token: 'jwt_demo_' + Math.random().toString(36).slice(2, 10),
        access_token: 'jwt_demo_' + Math.random().toString(36).slice(2, 10),
        user: { id: 1, email: (body && body.email) || 'user@example.com', name: (body && (body.fullName || body.name)) || 'Demo User' },
        data: method === 'GET' ? [] : data, items: [], results: []
      });
    }
    window.fetch = function (input, options) {
      var url = typeof input === 'string' ? input : (input && input.url) || '';
      if (realFetch && /^https:\/\/(unpkg\.com|cdn\.tailwindcss\.com)/.test(url)) return realFetch(input, options);
      var method = ((options && options.method) || 'GET').toUpperCase();
      var body = {};
      try { body = JSON.parse((options && options.body) || '{}'); } catch (e) {}
      var payload = mockPayload(url, method, body);
      note('api', 'Mock API · ' + method + ' ' + url + ' → 200');
      return new Promise(function (resolve) {
        setTimeout(function () {
          resolve({
            ok: true, status: 200, statusText: 'OK', url: url,
            headers: { get: function (k) { return /content-type/i.test(k) ? 'application/json' : null; } },
            json: function () { return Promise.resolve(payload); },
            text: function () { return Promise.resolve(JSON.stringify(payload)); },
            clone: function () { return this; }
          });
        }, 400);
      });
    };

    var previewLocation = {
      set href(v) { note('nav', 'Điều hướng tới: ' + v + ' (preview giữ nguyên trang)'); },
      get href() { return window.location.href; },
      assign: function (v) { note('nav', 'Điều hướng tới: ' + v + ' (preview giữ nguyên trang)'); },
      replace: function (v) { note('nav', 'Điều hướng tới: ' + v + ' (preview giữ nguyên trang)'); }
    };

    // ---- require() giả lập cho các import trong file ----
    function stubComponent(name) {
      var C = function (props) {
        var p = props || {};
        if (p.children !== undefined && p.children !== null) return h(R.Fragment, null, p.children);
        return h('span', { className: 'inline-block w-4 h-4 align-middle rounded-sm bg-slate-600/60', title: name });
      };
      C.displayName = name;
      return C;
    }
    function stubModule(modName) {
      var cache = {};
      var base = stubComponent(modName);
      return new Proxy({}, {
        get: function (_, key) {
          if (key === '__esModule') return true;
          if (key === 'default') return base;
          if (typeof key !== 'string') return undefined;
          if (!cache[key]) {
            cache[key] = /^use[A-Z]/.test(key) ? function () { return {}; }
              : /^[A-Z]/.test(key) ? stubComponent(key)
              : function (x) { return x; };
          }
          return cache[key];
        }
      });
    }
    function axiosStub() {
      function call(method) {
        return function (url, a, b) {
          var data = method === 'get' || method === 'delete' ? undefined : a;
          return window.fetch(url, { method: method.toUpperCase(), body: data === undefined ? undefined : JSON.stringify(data) })
            .then(function (r) { return r.json().then(function (d) { return { data: d, status: r.status, headers: {} }; }); });
        };
      }
      var ax = { get: call('get'), post: call('post'), put: call('put'), patch: call('patch'), delete: call('delete') };
      ax.create = function () { return ax; };
      ax.interceptors = { request: { use: function () {} }, response: { use: function () {} } };
      ax.default = ax;
      ax.__esModule = true;
      return ax;
    }
    function routerStub() {
      var navigate = function (to) { note('nav', 'navigate(' + JSON.stringify(to) + ')'); };
      var Pass = function (p) { return h(R.Fragment, null, p.children); };
      var Link = function (p) {
        var rest = Object.assign({}, p); delete rest.to; delete rest.replace;
        rest.href = typeof p.to === 'string' ? p.to : '#';
        rest.onClick = function (e) { e.preventDefault(); navigate(p.to); if (p.onClick) p.onClick(e); };
        return h('a', rest, p.children);
      };
      return {
        __esModule: true,
        BrowserRouter: Pass, MemoryRouter: Pass, HashRouter: Pass, Router: Pass, Routes: Pass,
        Route: function (p) { return p.element || null; },
        Link: Link, NavLink: Link,
        Navigate: function (p) { navigate(p.to); return null; },
        Outlet: function () { return null; },
        useNavigate: function () { return navigate; },
        useParams: function () { return {}; },
        useLocation: function () { return { pathname: '/', search: '', hash: '', state: null }; },
        useSearchParams: function () { return [new URLSearchParams(), function () {}]; }
      };
    }
    var moduleCache = {};
    function previewRequire(name) {
      if (moduleCache[name]) return moduleCache[name];
      var mod;
      if (name === 'react') mod = R;
      else if (name === 'react-dom' || name === 'react-dom/client') mod = RD;
      else if (name === 'react/jsx-runtime' || name === 'react/jsx-dev-runtime') {
        var jsx = function (type, props, key) {
          var p = Object.assign({}, props); if (key !== undefined) p.key = key; return h(type, p);
        };
        mod = { jsx: jsx, jsxs: jsx, jsxDEV: jsx, Fragment: R.Fragment };
      }
      else if (name === 'axios') mod = axiosStub();
      else if (name === 'react-router-dom' || name === 'react-router') mod = routerStub();
      else if (/\.(css|scss|sass|less|svg|png|jpe?g|gif|webp)$/i.test(name)) mod = {};
      else { mod = stubModule(name); note('api', 'Thư viện "' + name + '" không có trong preview → dùng stub.'); }
      moduleCache[name] = mod;
      return mod;
    }

    // ---- Biên dịch ----
    var compiled = CFG.compiled;
    if (!compiled) {
      if (!window.Babel) return showFatal('Không tải được Babel từ CDN (unpkg.com).', 'Kiểm tra kết nối Internet rồi tải lại trang.');
      try {
        compiled = Babel.transform(CFG.source, {
          filename: CFG.filename,
          sourceType: 'module',
          presets: [
            ['react', { runtime: 'classic', pragma: 'React.createElement', pragmaFrag: 'React.Fragment' }],
            ['typescript', { isTSX: true, allExtensions: true, onlyRemoveTypeImports: false }]
          ],
          plugins: ['transform-modules-commonjs']
        }).code;
      } catch (err) {
        return showFatal('Mã do agent sinh ra có lỗi cú pháp TSX:', err);
      }
    }

    // ---- Thực thi module ----
    var names = CFG.declared.filter(function (n) { return /^[A-Za-z_$][\w$]*$/.test(n); });
    var collect = '\n;return {' + names.map(function (n) {
      return JSON.stringify(n) + ': (typeof ' + n + ' !== "undefined" ? ' + n + ' : undefined)';
    }).join(',') + '};';
    var mod = { exports: {} };
    var locals;
    try {
      // Hook React được cấp sẵn làm "lưới an toàn" khi agent quên import (ví dụ dùng useEffect mà không import)
      locals = new Function(
        'require', 'module', 'exports', 'React', 'ReactDOM', '__previewLocation',
        'useState', 'useEffect', 'useRef', 'useMemo', 'useCallback', 'useReducer', 'useContext',
        'useLayoutEffect', 'useId', 'createContext', 'Fragment', 'Component', 'PureComponent', 'memo', 'forwardRef',
        // Đặt trong block để `const useState = ...` của agent (nếu có) không trùng tên tham số
        '{\n' + compiled + collect + '\n}'
      )(previewRequire, mod, mod.exports, R, RD, previewLocation,
        R.useState, R.useEffect, R.useRef, R.useMemo, R.useCallback, R.useReducer, R.useContext,
        R.useLayoutEffect, R.useId, R.createContext, R.Fragment, R.Component, R.PureComponent, R.memo, R.forwardRef);
    } catch (err) {
      return showFatal('Lỗi khi nạp module:', err);
    }

    // ---- Chọn component chính ----
    function isComp(v) { return typeof v === 'function' || (v && typeof v === 'object' && v.$$typeof); }
    var helperRe = /(ErrorBoundary|Provider|Context|Wrapper|Icon)$/;
    function pick(list, getter) {
      var found = list.filter(function (n) { return isComp(getter(n)); });
      var main = found.filter(function (n) { return !helperRe.test(n); });
      var arr = main.length ? main : found;
      return arr.length ? arr[arr.length - 1] : null;
    }
    var exp = mod.exports || {};
    var compName = null, Comp = null;
    if (isComp(exp.default)) { Comp = exp.default; compName = CFG.defaultName || (exp.default.name) || 'default'; }
    if (!Comp && isComp(exp)) { Comp = exp; compName = exp.name || 'module.exports'; }
    if (!Comp) {
      var exportedNames = CFG.exported.concat(Object.keys(exp).filter(function (k) { return CFG.exported.indexOf(k) < 0 && /^[A-Z]/.test(k); }));
      compName = pick(exportedNames, function (n) { return exp[n]; });
      if (compName) Comp = exp[compName];
    }
    if (!Comp) {
      compName = pick(names, function (n) { return locals[n]; });
      if (compName) Comp = locals[compName];
    }
    if (!Comp) return showFatal('Không tìm thấy React Component trong tệp.', 'Tệp cần khai báo một function component tên viết hoa (PascalCase).');
    document.getElementById('comp-name').textContent = '· <' + compName + ' />';

    // ---- Hiển thị ----
    class PreviewBoundary extends R.Component {
      constructor(p) { super(p); this.state = { err: null }; }
      static getDerivedStateFromError(err) { return { err: err }; }
      render() {
        if (this.state.err) {
          var self = this;
          return h('div', { className: 'p-4 bg-rose-950 border border-rose-800 rounded-xl text-rose-200 text-sm space-y-2' },
            h('b', null, 'Lỗi khi render component: '),
            h('pre', { className: 'whitespace-pre-wrap text-xs' }, String(this.state.err.message || this.state.err)),
            h('button', { className: 'px-3 py-1 bg-slate-800 rounded text-xs', onClick: function () { self.setState({ err: null }); } }, 'Thử lại'));
        }
        return this.props.children;
      }
    }
    function report(label) {
      return function (v) {
        var text = v === undefined ? '' : (typeof v === 'object' ? JSON.stringify(v) : String(v));
        note(/error/i.test(label) ? 'err' : 'ok', label + (text ? ': ' + text : ''));
      };
    }
    var props = {
      onSuccess: report('onSuccess'), onLoginSuccess: report('onLoginSuccess'), onLoginError: report('onLoginError'),
      onError: report('onError'), onSubmit: report('onSubmit'), onComplete: report('onComplete'),
      onNavigate: report('onNavigate'), onClose: report('onClose'), onChange: report('onChange')
    };
    window.addEventListener('error', function (e) { note('err', 'Lỗi runtime: ' + e.message); });
    window.addEventListener('unhandledrejection', function (e) { note('err', 'Promise lỗi: ' + ((e.reason && e.reason.message) || e.reason)); });

    RD.createRoot(document.getElementById('root')).render(h(PreviewBoundary, null, h(Comp, props)));
  })();
  </script>
</body>
</html>"""

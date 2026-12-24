"""Import the signing cert, upload both CPIs, create three virtual nodes and register them."""
import base64, json, ssl, sys, time, urllib.request, urllib.error, uuid

API = 'https://localhost:8888/api/v5_2'
CTX = ssl._create_unverified_context()
AUTH = 'Basic ' + base64.b64encode(b'admin:admin').decode()
NAMES = {'alice': 'CN=Alice, O=Alice, L=London, C=GB', 'bob': 'CN=Bob, O=Bob, L=London, C=GB', 'notary': 'CN=Notary, O=Notary, L=London, C=GB'}

def req(method, path, body=None, ctype='application/json'):
    data = json.dumps(body).encode() if body is not None and ctype == 'application/json' else body
    r = urllib.request.Request(API + path, data=data, method=method, headers={'Authorization': AUTH, **({'Content-Type': ctype} if data else {})})
    try:
        with urllib.request.urlopen(r, context=CTX, timeout=60) as res:
            t = res.read().decode(); return json.loads(t) if t else {}
    except urllib.error.HTTPError as e:
        raise RuntimeError(f'{method} {path} -> {e.code} {e.read().decode()[:600]}')

def multipart(fields, files):
    b = uuid.uuid4().hex; out = b''
    for k, v in fields.items():
        out += f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    for k, p in files.items():
        out += f'--{b}\r\nContent-Disposition: form-data; name="{k}"; filename="{p.split("/")[-1]}"\r\nContent-Type: application/octet-stream\r\n\r\n'.encode() + open(p, 'rb').read() + b'\r\n'
    return out + f'--{b}--\r\n'.encode(), 'multipart/form-data; boundary=' + b

def wait(fn, what, secs=180):
    end = time.time() + secs
    while time.time() < end:
        r = fn()
        if r: return r
        time.sleep(3)
    raise RuntimeError('timeout: ' + what)

def main(pkg):
    body, ct = multipart({'alias': 'testsigner'}, {'certificate': pkg + '/signer.pem'})
    req('PUT', '/certificate/cluster/code-signer', body, ct)
    sums = {}
    existing = {c['id']['cpiName']: c['cpiFileChecksum'] for c in req('GET', '/cpi')['cpis']}
    for k in ('app', 'notary'):
        if f'loan-{k}-cpi' in existing:
            sums[k] = existing[f'loan-{k}-cpi']; continue
        body, ct = multipart({}, {'upload': f'{pkg}/{k}.cpi'})
        rid = req('POST', '/cpi', body, ct)['id']
        def done():
            try: s = req('GET', f'/cpi/status/{rid}')
            except RuntimeError as e:
                if 'No such requestId' not in str(e): raise
                return None
            return s if s.get('status') == 'OK' else None
        sums[k] = wait(done, 'cpi ' + k)['cpiFileChecksum']
        print('uploaded', k, sums[k], flush=True)
    ids = {}
    for who, name in NAMES.items():
        r = req('POST', '/virtualnode', {'x500Name': name, 'cpiFileChecksum': sums['notary' if who == 'notary' else 'app']})
        rid = r['requestId']
        def done():
            s = req('GET', f'/virtualnode/status/{rid}')
            if s.get('status') in ('FAILED', 'ABORTED'): raise RuntimeError(str(s))
            return s if s.get('status') == 'SUCCEEDED' else None
        ids[who] = wait(done, 'vnode ' + who)['resourceId']
        print('vnode', who, ids[who], flush=True)
    for who, h in ids.items():
        ctx = {'corda.key.scheme': 'CORDA.ECDSA.SECP256R1'}
        if who == 'notary':
            ctx.update({'corda.roles.0': 'notary', 'corda.notary.service.name': 'CN=NotaryService, O=Notary, L=London, C=GB',
                        'corda.notary.service.flow.protocol.name': 'com.r3.corda.notary.plugin.nonvalidating',
                        'corda.notary.service.flow.protocol.version.0': '1', 'corda.notary.service.backchain.required': 'true'})
        r = req('POST', f'/membership/{h}', {'context': ctx})
        def done():
            s = req('GET', f'/membership/{h}/{r["registrationId"]}')
            if s.get('registrationStatus') in ('DECLINED', 'INVALID', 'FAILED'): raise RuntimeError(str(s))
            return s.get('registrationStatus') == 'APPROVED'
        wait(done, 'registration ' + who)
        print('registered', who, flush=True)
    json.dump(ids, open(pkg + '/vnodes.json', 'w'))

if __name__ == '__main__':
    main(sys.argv[1])

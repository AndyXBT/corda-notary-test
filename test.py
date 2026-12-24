"""Run issue, transfer and double-spend; then check what the notary received and what it stored."""
import base64, hashlib, json, os, re, secrets, struct, subprocess, sys, time, uuid
from deploy import req, wait, NAMES
from unpack import layers

pkg, corda_log = sys.argv[1], sys.argv[2]
ids = json.load(open(pkg + '/vnodes.json'))
R = 'results'; os.makedirs(R, exist_ok=True)
summary = []
def show(k, v=''):
    line = f'{k:<66} {v}'.rstrip(); summary.append(line); print(line, flush=True)
    open(f'{R}/summary.txt', 'w').write('\n'.join(summary) + '\n')

flows = []
def flow(who, cls, body):
    cid = str(uuid.uuid4())
    req('POST', f'/flow/{ids[who]}', {'clientRequestId': cid, 'flowClassName': 'notarytest.flows.' + cls, 'requestBody': body})
    def done():
        try: s = req('GET', f'/flow/{ids[who]}/{cid}')
        except RuntimeError as e:
            if '-> 404' in str(e): return None
            raise
        return s if s['flowStatus'] in ('COMPLETED', 'FAILED', 'KILLED') else None
    s = wait(done, cls)
    flows.append({'by': who, 'flow': cls, 'request': body, 'response': s})
    json.dump(flows, open(f'{R}/flows.json', 'w'), indent=2)
    return s

marks = {'borrower': 'MARKBORROWER' + secrets.token_hex(6), 'memo at issue': 'MARKMEMOA' + secrets.token_hex(6),
         'memo at transfer': 'MARKMEMOB' + secrets.token_hex(6)}
amount = 7_000_000_000_000 + secrets.randbelow(10**12)
json.dump({**marks, 'amount': amount}, open(f'{R}/markers.json', 'w'), indent=2)

log_start = os.path.getsize(corda_log)
show('== 1. Transactions')
a = flow('alice', 'IssueFlow', {'peer': NAMES['bob'], 'borrower': marks['borrower'], 'amount': amount, 'memo': marks['memo at issue']})
show('issue', a['flowStatus'] + ('' if a['flowStatus'] == 'COMPLETED' else ' ' + str(a['flowError'])[:400]))
issue = a['flowResult']
move = {'peer': NAMES['bob'], 'txId': issue, 'index': 0, 'memo': marks['memo at transfer']}
b = flow('alice', 'MoveFlow', move)
show('transfer (spends the issued state)', b['flowStatus'] + ('' if b['flowStatus'] == 'COMPLETED' else ' ' + str(b['flowError'])[:400]))
moved = b['flowResult']
c = flow('alice', 'MoveFlow', {**move, 'memo': 'second-spend-attempt'})
show('second spend of the same input', c['flowStatus'])
show('  error returned', str((c.get('flowError') or {}).get('message'))[:400])
insp = json.loads(flow('bob', 'InspectFlow', {'txId': moved})['flowResult'])
show('control: recipient reads borrower / amount / memo',
     str(insp['borrower'] == marks['borrower'] and insp['amount'] == str(amount) and insp['memo'] == marks['memo at transfer']))

time.sleep(5)
log = open(corda_log, 'rb').read()[log_start:].decode(errors='replace')
views = re.findall(r'NOTARYVIEW (id=.*)', log)
payloads = {m[0]: base64.b64decode(m[1]) for m in re.findall(r'NOTARYBYTES (\S+) ([A-Za-z0-9+/=]+)', log)}
open(f'{R}/notary-view.txt', 'w').write('\n'.join(views) + '\n')
for tx, raw in payloads.items():
    open(f'{R}/notary-payload-{tx.split(":")[-1][:12]}.bin', 'wb').write(raw)
less = base64.b64decode(insp['lessFilteredBytes']); open(f'{R}/control-less-filtered.bin', 'wb').write(less)

show('\n== 2. What the notary flow could access (accessor results)')
for v in views:
    for part in v.split(' | '):
        show('  ' + part[:300])
    show('')

def needles():
    n = {k: v.encode() for k, v in marks.items()}
    n['amount (8-byte integer)'] = struct.pack('>q', amount)
    n['command class name'] = b'ZzTransferClaimCommand'
    n['state class name'] = b'notarytest.contracts.LoanClaim'
    n['contract class name'] = b'LoanClaimContract'
    for who in ('alice', 'bob'):
        info = req('GET', f'/members/{ids[who]}?O={who.title()}')['members'][0]['memberContext']
        pem = info['corda.ledger.keys.0.pem']
        n[who + ' ledger public key'] = base64.b64decode(''.join(l for l in pem.splitlines() if 'KEY' not in l))
        n[who + ' ledger key id (SHA-256)'] = hashlib.sha256(n[who + ' ledger public key']).digest()
        n[who + ' member name'] = f'O={who.title()}'.encode()
    n['contract CPK name (loan-contracts)'] = b'loan-contracts'
    n['workflow CPK name (loan-workflows)'] = b'loan-workflows'
    n['spent transaction id (notary control)'] = bytes.fromhex(issue.split(':')[-1])
    return n
N = needles()
def contains(blob, value): return any(value in part for part in layers(blob))

show('== 3. Byte search: payload sent to the notary (transfer) vs control')
sent = payloads[moved]
show(f'  payload size {len(sent)} bytes, control size {len(less)} bytes')
show(f'  unpacked layers: payload {len(layers(sent))}, control {len(layers(less))}')
show(f'  {"value":<40} {"notary payload":<16} control')
for k, v in N.items():
    if k == 'memo at issue': continue
    show(f'  {k:<40} {"FOUND" if contains(sent, v) else "not found":<16} {"FOUND" if contains(less, v) else "not found"}')

show('  values found in ANY of the %d notary payloads (issue, transfer, second spend):' % len(payloads))
show('    ' + ', '.join(k for k, v in N.items() if any(contains(p, v) for p in payloads.values())))

show('\n== 4. Database search, per virtual node schema (text and hex)')
def psql(sql): return subprocess.run(['su', 'postgres', '-c', f'psql -d cordacluster -tAc "{sql}"'], capture_output=True, text=True, check=True).stdout.split()
schemas = psql('select nspname from pg_namespace order by 1')
open(f'{R}/schemas.txt', 'w').write('\n'.join(schemas) + '\n')
for who in ('alice', 'bob', 'notary'):
    for s in [x for x in schemas if x.lower().endswith(ids[who].lower())]:
        dump = subprocess.run(['su', 'postgres', '-c', f'pg_dump -d cordacluster --data-only --inserts -n {s}'], capture_output=True, text=True, check=True).stdout.lower()
        blobs = [bytes.fromhex(h) for h in re.findall(r'\\x([0-9a-f]{2,})', dump) if len(h) % 2 == 0]
        parts = [p for b in blobs for p in layers(b)]
        hit = [k for k, v in N.items() if any(v in p for p in parts) or v.hex() in dump or v.decode('latin1').lower() in dump]
        rows = dump.count('insert into')
        show(f'  {who:<7} {s} ({rows} rows)', ', '.join(hit) or 'no marker found')

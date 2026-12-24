"""Turn a directory of compiled classes into a Corda 5 CPK jar (manifest modelled on the official notary CPKs)."""
import json, os, re, sys, zipfile

def manifest_line(k, v):
    b = f'{k}: {v}'; out = [b[:70]]; b = b[70:]
    while b: out.append(' ' + b[:69]); b = b[69:]
    return '\r\n'.join(out)

def make(classes, jar, name, extra, deps=()):
    own, refs, files = set(), set(), []
    for root, _, fs in os.walk(classes):
        for f in fs:
            p = os.path.join(root, f); rel = os.path.relpath(p, classes); files.append((p, rel))
            if f.endswith('.class'):
                own.add(os.path.dirname(rel).replace('/', '.'))
                for m in re.findall(rb'(?:net/corda|com/r3|java|javax|kotlin|org/slf4j|notarytest)(?:/[a-z0-9]+)*/(?=[A-Z])', open(p, 'rb').read()):
                    refs.add(m.decode().rstrip('/').replace('/', '.'))
    mf = [('Manifest-Version', '1.0'), ('Bundle-ManifestVersion', '2'), ('Bundle-Name', name), ('Bundle-SymbolicName', name),
          ('Bundle-Version', '5.2.2.0'), ('Corda-CPK-Format', '2.0'), ('Corda-CPK-Cordapp-Name', name), ('Corda-CPK-Cordapp-Version', '5.2.2.0'),
          ('Corda-CPK-Cordapp-Vendor', 'test'), ('Corda-CPK-Cordapp-Licence', 'Apache-2.0'), ('Target-Platform-Version', '50201'), ('Min-Platform-Version', '50000'),
          ('Export-Package', ','.join(f'{p};version="5.2.2"' for p in sorted(own))),
          ('Import-Package', ','.join(sorted(r for r in refs - own if not r.startswith('java.lang.invoke')) )),
          ('DynamicImport-Package', 'org.hibernate.annotations,org.hibernate.proxy')] + extra
    with zipfile.ZipFile(jar, 'w') as z:
        z.writestr('META-INF/MANIFEST.MF', '\r\n'.join(manifest_line(k, v) for k, v in mf) + '\r\n\r\n')
        z.writestr('META-INF/CPKDependencies.json', json.dumps({'formatVersion': '2.0', 'dependencies': [
            {'name': d, 'version': '5.2.2.0', 'verifySameSignerAsMe': True} for d in deps]}))
        for p, rel in files:
            if not rel.startswith('META-INF'): z.write(p, rel)

def workflow(n): return [('Cordapp-Workflow-Name', n), ('Cordapp-Workflow-Version', '1'), ('Cordapp-Workflow-Vendor', 'test'), ('Cordapp-Workflow-Licence', 'Apache-2.0')]
def flows(*cls, **more): 
    return [('Corda-Flow-Classes', ','.join(cls))] + [(f'Corda-{k}-Classes', ','.join(v)) for k, v in more.items()]

B, O = sys.argv[1], sys.argv[2]
F = 'notarytest.flows.'; N = 'com.r3.corda.notary.plugin.'
client = N + 'nonvalidating.client.NonValidatingNotaryClientFlowImpl'
server = N + 'nonvalidating.server.NonValidatingNotaryServerFlowImpl'
repair = N + 'common.repair.NotarizedTransactionRepairFlow'
make(B + '/common', O + '/common.jar', 'notary-plugin-common', workflow('notary-common') + flows(repair, ClientStartableFlow=[repair]))
make(B + '/api', O + '/api.jar', 'notary-plugin-non-validating-api', workflow('notary-api'), ['notary-plugin-common'])
make(B + '/client', O + '/client.jar', 'notary-plugin-non-validating-client', workflow('notary-client') + flows(client, NotaryPluginFlow=[client]), ['notary-plugin-non-validating-api', 'notary-plugin-common'])
make(B + '/server', O + '/server.jar', 'notary-plugin-non-validating-server', workflow('notary-server') + flows(server, InitiatedFlow=[server]), ['notary-plugin-non-validating-api', 'notary-plugin-common'])
make(B + '/contracts', O + '/contracts.jar', 'loan-contracts', [('Cordapp-Contract-Name', 'loan'), ('Cordapp-Contract-Version', '1'), ('Cordapp-Contract-Vendor', 'test'),
     ('Cordapp-Contract-Licence', 'Apache-2.0'), ('Corda-Contract-Classes', 'notarytest.contracts.LoanClaimContract')])
app = [F + x for x in ('IssueFlow', 'IssueResponder', 'MoveFlow', 'MoveResponder', 'InspectFlow')]
make(B + '/flows', O + '/flows.jar', 'loan-workflows', workflow('loan') + flows(*app, ClientStartableFlow=[app[0], app[2], app[4]], InitiatedFlow=[app[1], app[3]]), ['loan-contracts', 'notary-plugin-non-validating-client', 'notary-plugin-non-validating-api', 'notary-plugin-common'])

"""Pull the Corda API jars (and the slf4j API) out of the combined worker, to compile against without Maven."""
import os, re, sys, zipfile
w, out = zipfile.ZipFile(sys.argv[1]), sys.argv[2]
for n in w.namelist():
    if n.startswith('bundles/') and re.search(r'bundles/(corda-[a-z-]+-5\.2\.2\.54|kotlin-stdlib|quasar)[^/]*\.jar$', n):
        open(os.path.join(out, os.path.basename(n)), 'wb').write(w.read(n))
with zipfile.ZipFile(os.path.join(out, 'zz-slf4j-api.jar'), 'w') as o:
    for n in w.namelist():
        if n.startswith('org/slf4j/'): o.writestr(n, w.read(n))

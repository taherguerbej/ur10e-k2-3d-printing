# fetch the public URSim image from Docker Hub without docker: manifest, then layers, each checked against its sha256
import json, hashlib, urllib.request as U, sys
from pathlib import Path
R='universalrobots/ursim_e-series'; T=sys.argv[1]; O=Path(sys.argv[2])
tok=json.load(U.urlopen(f'https://auth.docker.io/token?service=registry.docker.io&scope=repository:{R}:pull'))['token']
def get(p,acc=None):
    h={'Authorization':'Bearer '+tok}
    if acc: h['Accept']=acc
    return U.urlopen(U.Request(f'https://registry-1.docker.io/v2/{R}/{p}',headers=h))
A='application/vnd.docker.distribution.manifest.v2+json, application/vnd.oci.image.manifest.v1+json, application/vnd.docker.distribution.manifest.list.v2+json, application/vnd.oci.image.index.v1+json'
m=json.load(get('manifests/'+T,A))
if 'manifests' in m: m=json.load(get('manifests/'+[x for x in m['manifests'] if x['platform']['architecture']=='amd64'][0]['digest'],A))
(O/'manifest.json').write_text(json.dumps(m,indent=1)); (O/'config.json').write_bytes(get('blobs/'+m['config']['digest']).read())
for i,l in enumerate(m['layers']):
    f=O/'layers'/f"{i:02d}.tgz"; h=hashlib.sha256()
    with get('blobs/'+l['digest']) as r, open(f,'wb') as w:
        while b:=r.read(1<<20): h.update(b); w.write(b)
    assert 'sha256:'+h.hexdigest()==l['digest'],i; print(i,l['size'],'ok',flush=True)
print('done')

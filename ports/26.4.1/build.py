#!/usr/bin/env python3
"""Build the immutable compatibility snapshot and optional isolated experiments."""
from pathlib import Path, PurePosixPath
from zipfile import ZipFile, ZIP_DEFLATED, ZipInfo
import argparse, hashlib, json

ROOT=Path(__file__).resolve().parent

def files_from(directory):
    return {p.relative_to(directory).as_posix():p.read_bytes() for p in directory.rglob('*') if p.is_file()}

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--feature', action='append', default=[], help='Opt-in experimental feature; repeat to combine')
    ap.add_argument('--output', type=Path)
    args=ap.parse_args()
    baseline=json.loads((ROOT/'baseline-files.json').read_text(encoding='utf-8'))['files']
    files=files_from(ROOT/'assets/items')
    # Protect the baseline: deliberate changes should be a new snapshot or an explicit overlay.
    actual={n:hashlib.sha256(b).hexdigest() for n,b in files.items()}
    if actual!=baseline: raise SystemExit('Baseline contents differ from baseline-files.json; refusing to silently change the compatibility snapshot.')
    claimed=set(); new_overlays=[]
    for feature in dict.fromkeys(args.feature):
        if not feature or any(c not in 'abcdefghijklmnopqrstuvwxyz0123456789-' for c in feature): raise SystemExit('Invalid feature name')
        directory=ROOT/'experiments'/feature
        if not (directory/'manifest.json').is_file(): raise SystemExit(f'Feature not present on this branch: {feature}')
        manifest=json.loads((directory/'manifest.json').read_text(encoding='utf-8'))
        writes=files_from(directory/'delta')
        if set(writes)!=set(manifest['write']): raise SystemExit(f'Feature file list mismatch: {feature}')
        changed=set(writes)|set(manifest['delete'])
        if changed&claimed: raise SystemExit(f'Conflicting feature files: {changed&claimed}')
        if any(PurePosixPath(n).is_absolute() or '..' in PurePosixPath(n).parts or n=='pack.mcmeta' for n in changed): raise SystemExit('Unsafe feature path')
        claimed|=changed
        for n in manifest['delete']:
            if n not in files: raise SystemExit(f'Missing delete target: {n}')
            del files[n]
        files.update(writes)
        new_overlays+=manifest.get('add_overlays',[])
    if new_overlays:
        meta=json.loads(files['pack.mcmeta']); entries=meta['overlays']['entries']; seen={e['directory'] for e in entries}
        for name in new_overlays:
            if name not in seen:
                entries.append({'directory':name,'min_format':[104,0],'max_format':[104,0]});seen.add(name)
        # Keep the atlas resolver last, as in the baseline.
        entries.sort(key=lambda e:e['directory']=='zz_atlases_resolvers')
        files['pack.mcmeta']=(json.dumps(meta,ensure_ascii=False,indent=2)+'\n').encode()
    for n,b in files.items():
        if n.endswith(('.json','.mcmeta')):json.loads(b)
    suffix='-'+'-'.join(dict.fromkeys(args.feature)) if args.feature else ''
    output=args.output or ROOT/'build'/f'visuals-2.0.2-MC26.4.1{suffix}.zip'
    output=output.resolve()
    if ROOT/'assets/items' in output.parents: raise SystemExit('Output must not be inside the baseline directory')
    output.parent.mkdir(parents=True,exist_ok=True)
    with ZipFile(output,'w',compression=ZIP_DEFLATED,compresslevel=6) as z:
        for n,b in sorted(files.items()):
            zi=ZipInfo(n,(2027,1,1,0,0,0));zi.compress_type=ZIP_DEFLATED;zi.external_attr=0o100644<<16
            z.writestr(zi,b)
    with ZipFile(output) as z:
        if z.testzip() is not None or set(z.namelist())!=set(files):raise SystemExit('ZIP verification failed')
    print(f'{output} ({len(files)} files)')
if __name__=='__main__':main()

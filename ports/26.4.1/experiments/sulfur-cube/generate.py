#!/usr/bin/env python3
"""Generate opt-in sulfur cube models from an unmodified Minecraft 26.4.1 client JAR.
MIT (code); sprite inputs are Mojang assets. No third-party art or behavior colors.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import shutil
import tempfile
import urllib.request
from collections import defaultdict
from pathlib import Path
from zipfile import ZipFile
from PIL import Image, ImageDraw, ImageFont
import shape

ROOT = Path(__file__).resolve().parent
VERSION = '26.4.1'
MODULE = 'sulfur_cube_items'
FORMS = {'egg': 'sulfur_cube_spawn_egg', 'bucket': 'sulfur_cube_bucket'}
STENCILS = {
    'egg': ((5, 5, 7, 7), ('0322300','3211120','2111123','2111123','2111123','3211120','0322300'), {'1': .50, '2': .57, '3': .82}),
    'bucket': ((5, 2, 6, 4), ('032230','211112','001100','002200'), {'1': .50, '2': .65, '3': .85}),
}
EYES = {(x, y) for x in (5, 6, 9, 10) for y in (4, 5)}
SAMPLES = ('oak_planks','diamond_block','tnt','blue_ice','stone')
AIR = {'air','cave_air','void_air'}
# Prefer an identifiable face over a generic top, bottom or particle texture.
FACE_SCORE = {'front': 120, 'side': 100, 'all': 90, 'texture': 86, 'end': 65, 'top': 60,
              'layer0': 85, 'north': 95, 'east': 90, 'south': 95, 'west': 90,
              'up': 60, 'down': 30, 'bottom': 25, 'particle': 5}
# A few special item models are rendered with entities, not generated block PNGs.
# Values are real vanilla texture IDs and, for UV sheets, the source region of the face.
SPECIAL = {
    'chest': ('entity/chest/normal', (14, 14, 28, 28)),
    'trapped_chest': ('entity/chest/trapped', (14, 14, 28, 28)),
    'ender_chest': ('entity/chest/ender', (14, 14, 28, 28)),
    'decorated_pot': ('entity/decorated_pot/decorated_pot_side', None),
    'player_head': ('entity/player/wide/steve', (8, 8, 16, 16)),
    'zombie_head': ('entity/zombie/zombie', (8, 8, 16, 16)),
    'skeleton_skull': ('entity/skeleton/skeleton', (8, 8, 16, 16)),
    'wither_skeleton_skull': ('entity/skeleton/wither_skeleton', (8, 8, 16, 16)),
    'creeper_head': ('entity/creeper/creeper', (8, 8, 16, 16)),
    'piglin_head': ('entity/piglin/piglin', (8, 8, 16, 16)),
    'dragon_head': ('entity/enderdragon/dragon', (128, 32, 144, 48)),
}
OVERRIDES = {'tnt': 'block/tnt_side', 'powder_snow_bucket': 'block/powder_snow'}
# Additional BlockItem registrations with a different item/block ID, confirmed
# in 26.4.1 Items.class (including SolidBucketItem, a BlockItem subclass).
BLOCK_ITEM_ALIASES = frozenset("beetroot_seeds carrot cocoa_beans glow_berries melon_seeds pitcher_pod potato powder_snow_bucket pumpkin_seeds redstone string sweet_berries torchflower_seeds wheat_seeds".split())
ID_RE = re.compile(r'^[a-z0-9_./-]+$')


def rid(value):
    if not isinstance(value, str) or value.startswith('#'):
        return None
    ns, _, path = value.partition(':') if ':' in value else ('minecraft', ':', value)
    if ns != 'minecraft' or not ID_RE.fullmatch(path) or '..' in path.split('/'):
        return None
    return path


def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


class Assets:
    def __init__(self, jar):
        self.jar = ZipFile(jar)
        self.names = set(self.jar.namelist())
        self.cache = {}
        self.models = {}
        self.images = {}
        if 'version.json' not in self.names:
            raise ValueError('Client JAR is missing version.json; use the vanilla client JAR, not a mod/server JAR.')
        version = json.loads(self.jar.read('version.json'))
        if VERSION not in {version.get('id'), version.get('name')}:
            raise ValueError(f'Expected {VERSION}; found {version.get("id")!r}, {version.get("name")!r}.')

    def read_json(self, path):
        if path not in self.cache:
            self.cache[path] = json.loads(self.jar.read(path)) if path in self.names else None
        return self.cache[path]

    def image(self, tex):
        tex = rid(tex)
        if tex is None:
            return None
        if tex not in self.images:
            path = f'assets/minecraft/textures/{tex}.png'
            if path not in self.names:
                self.images[tex] = None
            else:
                im = Image.open(io.BytesIO(self.jar.read(path))).convert('RGBA')
                self.images[tex] = im
        return self.images[tex]

    def model(self, ref, seen=()):
        ref = rid(ref)
        if not ref or ref in seen:
            return {}
        if ref in self.models:
            return self.models[ref]
        own = self.read_json(f'assets/minecraft/models/{ref}.json') or {}
        parent = self.model(own.get('parent'), (*seen, ref))
        merged = dict(parent)
        merged.update(own)
        merged['textures'] = {**parent.get('textures', {}), **own.get('textures', {})}
        self.models[ref] = merged
        return merged

    @staticmethod
    def resolve_texture(value, textures):
        seen = set()
        if isinstance(value,str) and value in textures and not value.startswith('#'):
            value='#'+value
        while isinstance(value, str) and value.startswith('#'):
            key = value[1:]
            if key in seen:
                return None
            seen.add(key)
            value = textures.get(key)
        if isinstance(value, dict): value=value.get('sprite')
        return rid(value)

    def item_model_refs(self, node):
        # Take default/fallback models before conditional variants (e.g. Christmas chest).
        if not isinstance(node, dict):
            return
        kind = rid(node.get('type'))
        if kind == 'model':
            yield node.get('model')
        elif kind == 'special':
            yield node.get('base')
        else:
            for key in ('fallback','on_false','on_true'):
                yield from self.item_model_refs(node.get(key))
            for key in ('models','cases','entries'):
                for item in node.get(key, []):
                    if isinstance(item, dict):
                        yield from self.item_model_refs(item.get('model') if key != 'models' else item)
            yield from self.item_model_refs(node.get('model'))

    def block_model_refs(self, item):
        state = self.read_json(f'assets/minecraft/blockstates/{item}.json') or {}
        def flatten(value):
            for v in value if isinstance(value, list) else [value]:
                if isinstance(v, dict) and v.get('model'):
                    yield v['model']
        def priority(key):
            return (sum(x in key for x in ('lit=true','open=true','powered=true','waterlogged=true','half=top','type=top')), key)
        variants = state.get('variants', {})
        for key in sorted(variants, key=priority):
            yield from flatten(variants[key])
        for part in state.get('multipart', []):
            yield from flatten(part.get('apply'))

    def candidates(self, item):
        if item in OVERRIDES:
            yield (2000, OVERRIDES[item], 'explicit face', None, False)
        if item in SPECIAL:
            tex, crop = SPECIAL[item]
            yield (1950, tex, 'special vanilla UV', crop, False)
        if item.endswith('copper_chest'):
            state=item.removeprefix('waxed_').removesuffix('copper_chest').rstrip('_')
            suffix='_'+state if state else ''
            yield (1950, 'entity/chest/copper'+suffix, 'copper chest vanilla UV', (14,14,28,28), False)
        if item.endswith('shulker_box'):
            color=item.removesuffix('shulker_box').rstrip('_')
            yield (1950, 'entity/shulker/shulker'+('_'+color if color else ''), 'shulker shell vanilla UV', (16,0,32,16), False)
        if item.endswith('copper_golem_statue'):
            state=item.removeprefix('waxed_').removesuffix('copper_golem_statue').rstrip('_')
            yield (1950, 'entity/copper_golem/copper_golem'+('_'+state if state else ''), 'copper golem vanilla UV (representative)', (8,8,16,16), False)
        if item.endswith('_banner'):
            color = item.removesuffix('_banner')
            yield (1900, f'block/{color}_wool', 'banner cloth material', None, False)
        # Use the actual inventory model first, then the placed-block model.
        definition = self.read_json(f'assets/minecraft/items/{item}.json') or {}
        refs = list(self.item_model_refs(definition.get('model'))) + [f'item/{item}', f'block/{item}']
        refs += list(self.block_model_refs(item))
        for i, ref in enumerate(dict.fromkeys(refs)):
            model = self.model(ref)
            textures = model.get('textures', {})
            # Preserve tinted faces (grass/foliage) if explicitly specified by the model.
            for element in model.get('elements', []):
                for face, data in element.get('faces', {}).items():
                    tex = self.resolve_texture(data.get('texture'), textures)
                    if tex:
                        score = 850 + FACE_SCORE.get(face, 70) - min(i*20, 160)
                        # Front textures are usually the best identifiers.
                        if 'front' in tex: score += 80
                        if 'bottom' in tex or 'particle' in tex: score -= 50
                        yield (score, tex, f'model:{ref}/{face}', None, data.get('tintindex', -1) >= 0)
            for key, value in textures.items():
                tex = self.resolve_texture(value, textures)
                if tex:
                    yield (750 + FACE_SCORE.get(key, 45) - min(i*20, 160) + (240 if i==0 and key=='layer0' else 0), tex, f'model:{ref}/#{key}', None, False)
        # Exact vanilla PNG names only; never fabricate a substitute from behavior colors.
        for i, tex in enumerate((f'block/{item}', f'item/{item}', f'block/{item}_front', f'block/{item}_side', f'block/{item}_top')):
            yield (300-i, tex, 'exact texture path', None, False)

    def material(self, item):
        choices = sorted(self.candidates(item), key=lambda x: -x[0])
        for _, tex, reason, crop, tint in choices:
            im = self.image(tex)
            if im is None:
                continue
            im = im.copy()
            if crop:
                if crop[2] > im.width or crop[3] > im.height:
                    continue
                im = im.crop(crop)
            else:
                meta = self.read_json(f'assets/minecraft/textures/{tex}.png.mcmeta') or {}
                if 'animation' in meta:
                    anim = meta['animation']
                    w = anim.get('width', min(im.size)); h = anim.get('height', min(im.size))
                    if w <= 0 or h <= 0 or w > im.width or h > im.height:
                        continue
                    frames = anim.get('frames') or [0]
                    idx = frames[0].get('index', 0) if isinstance(frames[0], dict) else frames[0]
                    cols = im.width // w
                    x, y = idx % cols * w, idx // cols * h
                    if y+h > im.height: continue
                    im = im.crop((x,y,x+w,y+h))
            if im.getchannel('A').getbbox() is None:
                continue
            # Match the approved samples; resample larger source textures without averaging.
            im = im.resize((16,16), Image.Resampling.NEAREST)
            if tint:
                # Actual vanilla colormap sampled at representative temperate climate.
                # Other tint sources (redstone, water etc.) are not guessed.
                kind = 'foliage' if 'leaves' in tex or 'vine' in tex else 'grass' if any(k in tex for k in ('grass','fern')) else None
                cm = self.image('colormap/'+kind) if kind else None
                if cm:
                    color = cm.getpixel((min(cm.width-1,127),min(cm.height-1,191)))[:3]
                    im.putdata([tuple(round(a*b/255) for a,b in zip(p[:3],color))+(p[3],) for p in im.getdata()])
                    reason += f'; vanilla {kind} colormap'
            return im, tex, reason
        return None, None, 'no usable vanilla texture resolved'


def sample(item, mat, w, h):
    if item.endswith('_planks'):
        # Approved oak sample: preserve the actual one-pixel plank seams.
        ys = {7: [0,2,3,4,6,7,8], 4: [1,3,5,7]}[h]
        out = Image.new('RGBA',(w,h))
        for y, sy in enumerate(ys):
            for x in range(w):
                out.putpixel((x,y),mat.getpixel((int((x+.5)*16/w),sy)))
        return out
    return mat.resize((w,h), Image.Resampling.NEAREST)


def compose(form, item, base, mat, projected=False):
    (x0,y0,w,h), mask, levels = STENCILS[form]
    body = shape.downsample(mat,w,h) if projected else sample(item,mat,w,h)
    out = base.copy()
    allowed = set()
    for yy,row in enumerate(mask):
        for xx,level in enumerate(row):
            if level == '0': continue
            x,y=x0+xx,y0+yy
            allowed.add((x,y))
            p,q = base.getpixel((x,y)),body.getpixel((xx,yy))
            a = levels[level]
            if min(p[:3])>=230: a=max(a,.88)
            # Respect transparent material pixels; the shell stays opaque in the GUI.
            weight=(1-a)*q[3]/255
            out.putpixel((x,y),tuple(round(a*u+(1-a)*v) if q[3]==255 else round((1-weight)*u+weight*v) for u,v in zip(p[:3],q[:3]))+(p[3],))
    assert out.getchannel('A').tobytes()==base.getchannel('A').tobytes()
    assert all(out.getpixel((x,y))==base.getpixel((x,y)) for y in range(16) for x in range(16) if (x,y) not in allowed)
    if form=='bucket': assert all(out.getpixel(p)==base.getpixel(p) for p in EYES)
    return out


def compose_material(item, bases, mat, projected=False):
    """Never enlarge a sparse texture to a square. Preserve its empty pixels."""
    return mat, {f:compose(f,item,b,mat,projected) for f,b in bases.items()}, False


def registry_list(value):
    if isinstance(value, dict): value = value.get('values', value.get('entries', list(value)))
    return {p for v in value if (p:=rid(v)) and p not in AIR}


def registry(assets, name, directory, from_assets=False):
    if directory:
        p = directory / f'{name}.json'
        if not p.exists(): p = directory/name/'data.json'
        return registry_list(json.loads(p.read_text(encoding='utf-8-sig')))
    if from_assets:
        prefix='assets/minecraft/'+('items/' if name=='item' else 'blockstates/')
        return {n[len(prefix):-5] for n in assets.names if n.startswith(prefix) and n.endswith('.json')} - AIR
    url=f'https://raw.githubusercontent.com/misode/mcmeta/{VERSION}-registries/{name}/data.json'
    with urllib.request.urlopen(url, timeout=60) as resp:
        return registry_list(json.load(resp))


def survival_items(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return {p for row in csv.DictReader(f) if (p:=rid(row['item_id']))}


def pinned_list(filename, expected_count, expected_hash):
    values=[]
    for line in (ROOT/filename).read_text(encoding='utf-8').splitlines():
        if not line.strip() or line.startswith('#'): continue
        if '|' in line:
            a,b=line.split('|');values.extend(x+'_'+y for x in a.split() for y in b.split())
        else: values.extend(line.split())
    hash32=2166136261
    for c in '\n'.join(sorted(set(values))):hash32=((hash32^ord(c))*16777619)&0xffffffff
    if len(values)!=expected_count or len(set(values))!=expected_count or hash32!=expected_hash:
        raise ValueError(f'Pinned 26.4.1 registry list failed integrity check: {filename}')
    return set(values)


def pinned_candidates():
    return pinned_list('block-item-candidates.txt',1153,0x537bb9db)


def pinned_items():
    blocks=pinned_candidates()
    other=pinned_list('other-item-candidates.txt',532,0x3623b1c3)
    if blocks & other: raise ValueError('Pinned registry lists overlap')
    return blocks | other


def read_extras(path):
    if not path: return set()
    if path.suffix=='.json': return registry_list(json.loads(path.read_text(encoding='utf-8-sig')))
    return {p for line in path.read_text(encoding='utf-8-sig').splitlines() if (p:=rid(line.strip()))}


def write_delta(output, records, sprites, forms=FORMS):
    delta = output/'delta'
    module = delta/MODULE
    a = module/'assets/minecraft'
    dump(module/'pack.mcmeta', {'pack':{'description':'Sulfur cube 50% glaze (experimental)','min_format':[104,0],'max_format':[104,0]}})
    counts={}
    for form, itemid in forms.items():
        # Deduplicate identical RGBA sprites, but retain every content case.
        groups=defaultdict(list)
        images={}
        for name,im in sprites[form].items():
            key=hashlib.sha256(im.tobytes()).hexdigest()
            groups[key].append(name); images[key]=im
        cases=[]
        modeldir=f'item/visuals_port/{itemid}'
        for key,names in sorted(groups.items(),key=lambda x: sorted(x[1])[0]):
            # Sample names retain their earlier paths. All aliases use the same model.
            names=sorted(names)
            stem=next((n for n in SAMPLES if n in names),names[0]); ref=f'{modeldir}/{stem}'
            png=a/'textures'/f'{ref}.png';png.parent.mkdir(parents=True,exist_ok=True);images[key].save(png)
            dump(a/'models'/f'{ref}.json',{'parent':'minecraft:item/generated','textures':{'layer0':f'minecraft:{ref}'}})
            values=[{'id':f'minecraft:{n}'} for n in names]
            cases.append({'when': values[0] if len(values)==1 else values,'model':{'type':'minecraft:model','model':f'minecraft:{ref}'}})
            for n in names: records[n][form+'_model']=ref
        dump(a/'items'/f'{itemid}.json',{'model':{'type':'minecraft:select','property':'minecraft:component','component':'minecraft:sulfur_cube_content','cases':cases,'fallback':{'type':'minecraft:model','model':f'minecraft:item/{itemid}'}}})
        counts[form]={'content_cases':len(sprites[form]),'unique_sprites':len(groups),'model_groups':len(cases)}
        # Validate every case, model and texture; the vanilla fallback is intentionally external.
        parsed=json.loads((a/'items'/f'{itemid}.json').read_text())['model']
        found=set()
        for case in parsed['cases']:
            vals=case['when'] if isinstance(case['when'],list) else [case['when']]
            for v in vals:
                assert v['id'] not in found;found.add(v['id'])
            model=json.loads((a/'models'/f'{rid(case["model"]["model"])}.json').read_text())
            with Image.open(a/'textures'/f'{rid(model["textures"]["layer0"])}.png') as im:
                assert im.size==(16,16) and im.mode=='RGBA';im.load()
        assert found=={'minecraft:'+n for n in sprites[form]}
    manifest={'write':sorted(p.relative_to(delta).as_posix() for p in delta.rglob('*') if p.is_file()),'delete':[],'add_overlays':[MODULE]}
    dump(output/'manifest.json',manifest)
    return counts


def preview(path, names, mats, bases, sprites):
    names=['empty']+names
    tile=80; left=112; cell=112
    columns=8; rows=(len(names)+columns-1)//columns
    im=Image.new('RGB',(left+columns*cell,rows*310+35),'#20252d'); d=ImageDraw.Draw(im)
    font=ImageFont.load_default()
    d.text((10,10),'Sulfur cube | 50% glaze | actual generated sprites',fill='white',font=font)
    for i,name in enumerate(names):
        x=left+(i%columns)*cell; y=32+(i//columns)*310
        for j,(label,spr) in enumerate((('Material',mats.get(name)),('Egg',sprites['egg'].get(name,bases['egg'])),('Bucket',sprites['bucket'].get(name,bases['bucket'])))):
            y0=y+25+j*89;d.rectangle((x,y0,x+tile-1,y0+tile-1),fill='#606873')
            if i%columns==0:d.text((5,y0+34),label,fill='white',font=font)
            if spr:
                up=spr.resize((tile,tile),Image.Resampling.NEAREST);im.paste(up,(x,y0),up)
        for j,word in enumerate([name[:17],name[17:34]]):d.text((x,y+j*11),word,fill='white',font=font)
    im.save(path)


def generate(args):
    assets=Assets(args.client_jar)
    survival=survival_items(ROOT/'swallowable-archetypes.csv')
    if args.scope=='samples': selected=set(SAMPLES); registry_source='five approved samples'
    elif not args.registries and not args.registry_from_assets:
        candidates=pinned_candidates()
        if not survival<=candidates:
            raise ValueError('Unexpected survival IDs outside pinned block candidates: '+str(sorted(survival-candidates)))
        selected=candidates | BLOCK_ITEM_ALIASES if args.scope=='all' else survival if args.scope=='survival' else pinned_items()
        extras=read_extras(args.extra_items)
        if extras-pinned_items():
            raise ValueError('Extra IDs must be registered 26.4.1 items: '+str(sorted(extras-pinned_items())))
        selected=selected|extras
        registry_source='pinned 26.4.1 block/item registries and survival CSV (offline)'
    else:
        items=registry(assets,'item',args.registries,args.registry_from_assets)
        blocks=registry(assets,'block',args.registries,args.registry_from_assets)
        registry_source='asset names (approximation)' if args.registry_from_assets else 'local registry files' if args.registries else 'mcmeta pinned registries'
        if not args.registry_from_assets and (len(items)!=1685 or len(blocks)!=1308):
            raise ValueError(f'Unexpected 26.4.1 registry counts: items={len(items)}, blocks={len(blocks)}')
        if args.scope=='survival': selected=survival
        elif args.scope=='all': selected=(items & blocks) | (BLOCK_ITEM_ALIASES & items)
        else: selected=items
        extras=read_extras(args.extra_items)
        if extras-items: raise ValueError(f'Unknown extra item IDs: {sorted(extras-items)}')
        selected=(selected|extras|survival) & items if args.scope!='survival' else selected|extras
    bases={form:assets.image(f'item/{name}').copy() for form,name in FORMS.items()}
    if any(im.size!=(16,16) for im in bases.values()):raise ValueError('Unexpected vanilla base sprite size')
    records={};mats={};sprites={k:{} for k in FORMS};unresolved=[];invisible=[];sparse_fitted=[]
    modes=defaultdict(list); nonblocks=[]; block_candidates=pinned_candidates()
    for name in sorted(selected):
        block=shape.ALIASES.get(name,name)
        # Wheat grain is an Item (not a BlockItem) despite sharing the crop's ID.
        if name=='wheat' or (name not in block_candidates and name not in BLOCK_ITEM_ALIASES):
            nonblocks.append(name);continue
        mat,tex,why=assets.material(name)
        records[name]={'id':f'minecraft:{name}','survival':name in survival,'texture':tex,'source':why}
        refs=shape.state_models(assets,block)
        # Mock assets and unusual blockstates can supply geometry in the inventory model.
        if not refs:
            definition=assets.read_json(f'assets/minecraft/items/{name}.json') or {}
            refs=[{'model':r} for r in assets.item_model_refs(definition.get('model'))][:1]
        projected=False
        if name in shape.INVISIBLE:
            mat=Image.new('RGBA',(16,16));mode='invisible_block';why='no baked visible block geometry (runtime check pending)'
        elif name in SAMPLES or shape.full_cube(assets,refs) or name.endswith('shulker_box'):
            mode='full_cube_material'
        else:
            geom=shape.render(assets,refs,block)
            if geom.getbbox():
                mat=geom;projected=True;mode='block_projection';why='placed model projection: '+block+'; '+', '.join(str(r.get('model')) for r in refs)
            elif mat is not None and (special:=shape.special_projection(name,mat)) is not None:
                mat=special;projected=True;mode='special_approximation';why+='; approximate special-model silhouette'
            elif mat is not None:
                # A real vanilla item texture is a fallback, not a fabricated square.
                icon=assets.image('item/'+name)
                if icon is not None and icon.getbbox():
                    mat=icon;projected=True;mode='item_icon_fallback';why='vanilla inventory icon fallback; inspect in game'
                else:
                    mat=None;mode='unresolved';why='no visible geometry or documented special silhouette'
            else:mode='unresolved'
        records[name]['source']=why; modes[mode].append(name)
        if mat is None:
            unresolved.append(name);continue
        mat, composed, fitted=compose_material(name,bases,mat,projected)
        mats[name]=mat
        for form in FORMS:sprites[form][name]=composed[form]
        if any(sprites[f][name].tobytes()==bases[f].tobytes() for f in FORMS):invisible.append(name)
    approved=json.loads((ROOT/'approved-pixels.json').read_text(encoding='utf-8'))
    reference_check={}
    for form in FORMS:
        for name in SAMPLES:
            if name in sprites[form]:
                key=f'{form}/{name}.png'
                reference_check[key]=hashlib.sha256(sprites[form][name].tobytes()).hexdigest()==approved[key]
    # Always write staging output; refuse to silently replace a previous generated set.
    output=args.output.resolve()
    if output.exists():raise FileExistsError(f'Output already exists: {output}; choose a new --output path')
    if output==ROOT or ROOT in output.parents and output.parts[len(ROOT.parts)] in ('delta','design-samples'):
        raise ValueError('Use a staging directory, not the active experiment delta.')
    output.mkdir(parents=True)
    counts=write_delta(output,records,sprites)
    report={'minecraft':VERSION,'scope':args.scope,'registry_source':registry_source,'candidate_count':len(selected),'generated_count':len(mats),'nonblock_empty_fallback':nonblocks,'render_modes':{k:len(v) for k,v in modes.items()},'mode_ids':dict(modes),'survival_count':len(selected&survival),'unresolved':unresolved,'sparse_material_fitted':sparse_fitted,'matches_empty_in_one_or_both_forms':invisible,'forms':counts,'approved_reference_pixel_match':reference_check,'notes':['Full cube material preserved; other baked geometry projected orthographically. Special models and state selection are approximations.','Identical visuals share one PNG/model; different block IDs still have distinct cases.','Unresolved content falls back to vanilla; no fabricated art.','Model select matches the default count-one ItemStack; custom components/counts and client codec require in-game tests.']}
    dump(output/'report.json',report)
    with (output/'materials.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=['id','survival','texture','source','egg_model','bucket_model'],lineterminator='\n');w.writeheader();w.writerows(records.values())
    commands=[f'/give @s minecraft:{id}' for id in FORMS.values()]
    commands += [f'/give @s minecraft:{id}[minecraft:sulfur_cube_content={{id:"minecraft:{n}"}}]' for n in sorted(mats) for id in FORMS.values()]
    (output/'test-commands.txt').write_text('\n'.join(commands)+'\n',encoding='utf-8')
    preview(output/'preview.png',[n for n in SAMPLES if n in mats]+[n for n in sorted(mats) if n not in SAMPLES][:18],mats,bases,sprites)
    if getattr(args,'catalog',False):
        gallery=output/'catalog';gallery.mkdir()
        names=sorted(mats)
        for i in range(0,len(names),32):
            preview(gallery/f'page-{i//32+1:03d}.png',names[i:i+32],mats,bases,sprites)
    print(json.dumps(report,ensure_ascii=False,indent=2))
    if args.apply:
        if unresolved and not args.allow_unresolved:
            raise SystemExit('Staged report written; active delta unchanged because unresolved textures remain. Review materials.csv or pass --allow-unresolved.')
        # Replace only this experiment; the compatibility baseline and other branches are untouched.
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            staged=Path(tmp)/'delta';shutil.copytree(output/'delta',staged)
            backup=Path(tmp)/'old-delta';active=ROOT/'delta';old_manifest=(ROOT/'manifest.json').read_bytes()
            active.rename(backup)
            try:
                staged.rename(active)
                shutil.copyfile(output/'manifest.json',ROOT/'manifest.json')
            except Exception:
                if active.exists():shutil.rmtree(active)
                backup.rename(active);(ROOT/'manifest.json').write_bytes(old_manifest);raise
        print('Applied to sulfur-cube experiment only. Build with ports/26.4.1/build.py --feature sulfur-cube.')
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--client-jar',type=Path,required=True,help='Unmodified 26.4.1 client JAR')
    p.add_argument('--scope',choices=['all','survival','items','samples'],default='all')
    p.add_argument('--registries',type=Path,help='Offline directory with block.json and item.json (mcmeta lists)')
    p.add_argument('--registry-from-assets',action='store_true',help='Offline approximate registry from JAR asset names')
    p.add_argument('--extra-items',type=Path,help='Optional list of additional registered item IDs')
    p.add_argument('--output',type=Path,default=ROOT/'generated',help='New staging directory')
    p.add_argument('--catalog',action='store_true',help='Write paginated previews of every generated material')
    p.add_argument('--apply',action='store_true',help='After generation, replace the experiment delta and manifest')
    p.add_argument('--allow-unresolved',action='store_true',help='With --apply, permit unresolved IDs to use vanilla fallback')
    generate(p.parse_args())

if __name__=='__main__': main()

#!/usr/bin/env python3
"""Build experimental Visuals variants from the 26.4.1 port ZIP. Requires Pillow.
Derived artwork: Thanos / Visuals (CC BY-SA 4.0), https://github.com/Thanos1716/visuals.
Generator code: MIT. No upstream repository writes. Usage: python script.py input.zip output.zip
"""
import io, json, sys, zipfile, pathlib, hashlib
from PIL import Image, ImageDraw, ImageFont, ImageChops
from copy import deepcopy
src=pathlib.Path(sys.argv[1] if len(sys.argv)>1 else '/mnt/data/visuals-2.0.2-MC26.4.1.zip')
out=pathlib.Path(sys.argv[2] if len(sys.argv)>2 else '/mnt/data/visuals-2.0.2-MC26.4.1-variants-preview.zip')
with zipfile.ZipFile(src) as z: files={n:z.read(n) for n in z.namelist() if not n.endswith('/')}
orig=set(files); new_images={}; new_models=set(); changed=[]
def png(path): return Image.open(io.BytesIO(files[path])).convert('RGBA')
def putpng(path, im):
    assert path not in files and im.size==(16,16)
    b=io.BytesIO(); im.save(b,format='PNG'); files[path]=b.getvalue(); new_images[path]=im.copy()
def putjson(path,obj):
    files[path]=(json.dumps(obj,indent=2,ensure_ascii=False)+'\n').encode()
def model_ref(item,variant): return {'type':'minecraft:model','model':f'minecraft:item/{item}/{variant}'}
def path_for(module,kind,item,variant=None):
    return f'{module}/assets/minecraft/{kind}/item/{item}/{variant}' if variant else f'{module}/assets/minecraft/{kind}/{item}.json'
def itempath(module,item): return f'{module}/assets/minecraft/items/{item}.json'
def texture_variant(module,item,variant,im):
    t=f'{item}/{variant}'; putpng(f'{module}/assets/minecraft/textures/item/{t}.png',im)
    p=f'{module}/assets/minecraft/models/item/{t}.json'; putjson(p,{'parent':f'minecraft:item/{item}','textures':{'layer0':f'minecraft:item/{t}'}});new_models.add(p)
def original_sprite(module,item,name):return png(f'{module}/assets/minecraft/textures/item/{item}/{name}.png')
# Panda: phenotype from actual dominant/recessive behavior. A pair of tiny gene badges encodes ordered genotype.
pg=['normal','aggressive','weak','lazy','worried','playful','brown']
colors=['#b6bec9','#e06e65','#8fc98c','#a3a3cf','#6bb9d7','#f0a0c2','#b58a5e']
glyphs=[['010','010','010'],['101','111','101'],['010','101','010'],['100','100','111'],['111','001','010'],['110','111','100'],['110','111','110']]
def gene_badge(im,g,x,y):
    d=ImageDraw.Draw(im); idx=pg.index(g); d.rectangle((x,y,x+4,y+4),fill='#1d2027'); d.rectangle((x+1,y+1,x+3,y+3),fill=colors[idx]);
    for yy,row in enumerate(glyphs[idx]):
        for xx,v in enumerate(row):
            if v=='1': d.point((x+1+xx,y+1+yy),fill='#30313a')
module='panda_spawn_eggs';item='panda_spawn_egg';p=itempath(module,item); pdata=json.loads(files[p]); panda_grid={}
for a in pg:
    for b in pg:
        if a==b: panda_grid[a,b]=original_sprite(module,item,a);continue
        phenotype='normal' if a in ['weak','brown'] else a
        im=original_sprite(module,item,phenotype)
        gene_badge(im,a,0,11);gene_badge(im,b,11,11)
        name=f'generated/{a}__{b}'; texture_variant(module,item,name,im);panda_grid[a,b]=im
        pdata['model']['cases'].append({'when':f"{{id:'minecraft:panda',MainGene:'{a}',HiddenGene:'{b}'}}",'model':model_ref(item,name)})
putjson(p,pdata);changed.append(p)
# Horse: mark variants, following entity-data numeric Variant mapping. Keep existing component selector as fallback.
hc=['white','creamy','chestnut','brown','black','gray','dark_brown']; hm=['none','blaze','white_field','white_spots','black_dots']; horse_grid={}
module='horse_spawn_eggs';item='horse_spawn_egg';p=itempath(module,item);old=json.loads(files[p]);cases=[]
patterns={
'blaze':[(7,3),(8,3),(7,4),(8,4),(7,5),(8,5),(8,6),(7,7),(8,7)],
'white_field':[(4,3),(5,3),(6,3),(4,4),(5,4),(6,4),(7,4),(4,5),(5,5),(6,5),(7,5),(3,6),(4,6),(5,6),(4,7),(5,7),(3,8),(4,8),(4,9),(5,9),(10,5),(11,5),(11,6),(12,6),(10,7),(11,7),(12,7)],
'white_spots':[(5,3),(6,3),(5,4),(10,4),(11,4),(11,5),(4,6),(4,7),(5,7),(9,8),(10,8),(9,9),(12,10),(11,11),(5,10),(4,11)],
'black_dots':[(5,3),(9,4),(5,5),(11,6),(4,8),(10,8),(12,10),(5,11),(7,6)]}
for ci,c in enumerate(hc):
    for mi,m in enumerate(hm):
        im=original_sprite(module,item,c)
        name=c
        if mi:
            # Keep alpha/silhouette and original facial details; paint only chosen coat pixels.
            for x,y in patterns[m]:
                r,g,b,a=im.getpixel((x,y))
                if not a:continue
                l=(r+g+b)/3
                if m=='black_dots': shade=max(15,min(69,int(l*.40))); col=(shade,shade-2,shade-3,a)
                else:
                    shade=max(158,min(248,int(190+l*.24)))
                    if c=='white': shade=225 if (x+y)%3 else 170
                    col=(shade,min(255,shade+1),max(0,shade-5),a)
                im.putpixel((x,y),col)
            # One contrasting marking symbol on lower right distinguishes similar white/black base coats.
            d=ImageDraw.Draw(im);d.rectangle((11,11,15,15),fill='#242126');
            mask={1:['010','010','010'],2:['110','111','011'],3:['101','010','101'],4:['010','101','010']}[mi]
            d.rectangle((12,12,14,14),fill='#e6dfcc' if mi!=4 else '#a6a2a0')
            for yy,row in enumerate(mask):
                for xx,v in enumerate(row):
                    if v=='1':d.point((12+xx,12+yy),fill='#514a44' if mi!=4 else '#19171b')
            name=f'generated/{c}__{m}';texture_variant(module,item,name,im)
        horse_grid[c,m]=im
        cases.append({'when':f"{{id:'minecraft:horse',Variant:{mi*256+ci}}}",'model':model_ref(item,name)})
old['model']={'type':'minecraft:select','property':'minecraft:component','component':'minecraft:entity_data','cases':cases,'fallback':old['model']};putjson(p,old);changed.append(p)
# Potion WIP assets already include three drinking bottle shapes. New splash & lingering neck sprites, preserving body & tint layer.
module='potions'; states=['effect','long_effect','strong_effect']; kinds=['potion','splash_potion','lingering_potion']; potion_grid={}
arrow=json.loads(files['tipped_arrows/assets/minecraft/items/tipped_arrow.json'])['model']
longs=arrow['value']['potions'];strongs=arrow['on_false']['value']['potions']
for k in kinds:
    for state in states:
        base=png(f'potions/assets/minecraft/textures/item/potion/{state}/base.png'); overlay=png(f'potions/assets/minecraft/textures/item/potion/{state}/overlay.png')
        if k!='potion':
            # Use original body's glass palette; distinguish the two throwables at the neck/cap.
            capend=6 if state!='long_effect' else 5
            for yy in range(capend+1):
                for xx in range(16):base.putpixel((xx,yy),(0,0,0,0))
            d=ImageDraw.Draw(base); hi='#d4e5f7';mid='#b3cfec';dark='#5d8fc2'; cork='#d46d49';shade='#973716';band='#ccafa5'
            if k=='splash_potion':
                # crooked spout, cork offset to the upper right
                for x,y,col in [(9,1,cork),(10,1,cork),(11,1,shade),(8,2,hi),(9,2,band),(10,2,band),(11,2,shade),(12,2,mid),(8,3,mid),(9,3,cork),(10,3,shade),(11,3,dark),(7,4,hi),(8,4,mid),(10,4,dark),(7,5,mid),(9,5,dark)]:d.point((x,y),fill=col)
                if capend==6:d.point((7,6),fill=mid);d.point((9,6),fill=dark)
            else:
                # broad silver rim + short neck, small vapour glints
                for x,y,col in [(5,1,mid),(6,1,hi),(7,1,hi),(8,1,mid),(9,1,mid),(10,1,mid),(11,1,dark),(5,2,hi),(6,2,band),(7,2,cork),(8,2,cork),(9,2,shade),(10,2,band),(11,2,dark),(6,3,mid),(7,3,mid),(8,3,mid),(9,3,mid),(10,3,dark),(7,4,hi),(9,4,dark),(7,5,mid),(9,5,dark),(3,4,hi),(12,5,mid)]:d.point((x,y),fill=col)
                if capend==6:d.point((7,6),fill=mid);d.point((9,6),fill=dark)
            for name,img in [('base',base),('overlay',overlay)]:putpng(f'potions/assets/minecraft/textures/item/{k}/{state}/{name}.png',img)
        p=f'potions/assets/minecraft/models/item/{k}/{state}.json';putjson(p,{'parent':'minecraft:item/generated','textures':{'layer0':f'minecraft:item/{k}/{state}/overlay','layer1':f'minecraft:item/{k}/{state}/base'}});new_models.add(p)
        # preview potion effect colored teal, tint RGB multiplication
        rgb=ImageChops.multiply(overlay.convert('RGB'),Image.new('RGB',(16,16),(64,197,183)));rgb.putalpha(overlay.getchannel('A'));rgb.alpha_composite(base);potion_grid[k,state]=rgb
    def leaf(s):return {'type':'minecraft:model','model':f'minecraft:item/{k}/{s}','tints':[{'type':'minecraft:potion','default':-13083194}]}
    def cond(lst,yes,no):return {'type':'minecraft:condition','property':'minecraft:component','predicate':'minecraft:potion_contents','value':{'potions':lst},'on_true':yes,'on_false':no}
    p=itempath(module,k);putjson(p,{'model':cond(longs,leaf('long_effect'),cond(strongs,leaf('strong_effect'),leaf('effect')))});changed.append(p)
# Pack attribution, experimental state, and test commands.
meta=json.loads(files['pack.mcmeta']); meta['pack']['description'].append({'text':' | experimental variants','color':'gray'});putjson('pack.mcmeta',meta)
notes='''Visuals experimental variants for Minecraft 26.4.1\nUpstream: Thanos / https://github.com/Thanos1716/visuals\nDerived artwork: CC BY-SA 4.0; existing license included.\nChanges: 42 mixed panda gene sprites; 28 horse coat-marking sprites; 12 splash/lingering potion layers; 9 potion models; item selectors. Existing same-gene panda sprites, horse base sprites, and 26.4.1 port retained.\nPanda badges: left main gene; right hidden gene. Horse marking badges indicate pattern; white field and spots are stylized.\nCaveat: selectors for entity_data are exact SNBT matches, following upstream panda method; extra tags or altered serialization may fall back. Horse no-mark and original horse/variant selection retained. Potion long/strong lists reuse port's tipped-arrow predicates; not a complete registry audit.\nNo Minecraft runtime test has been performed. Experimental addon artwork, not an official release.\n'''
files['VARIANT-NOTES.txt']=notes.encode()
commands=[]
for a in pg:
    for b in pg:commands.append(f'/give @s minecraft:panda_spawn_egg[minecraft:entity_data={{id:"minecraft:panda",MainGene:"{a}",HiddenGene:"{b}"}}]')
for ci,c in enumerate(hc):
    for mi,m in enumerate(hm):commands.append(f'/give @s minecraft:horse_spawn_egg[minecraft:entity_data={{id:"minecraft:horse",Variant:{mi*256+ci}}}]')
for k in kinds:
    for p in ['swiftness','long_swiftness','strong_swiftness']:commands.append(f'/give @s minecraft:{k}[minecraft:potion_contents={{potion:"minecraft:{p}"}}]')
# validate all generated images and models / selector refs
for p,im in new_images.items():
    assert im.size==(16,16) and im.getbbox();Image.open(io.BytesIO(files[p])).verify()
for p in changed+list(new_models):json.loads(files[p])
assert len(pdata['model']['cases'])==49 and len(cases)==35
assert len({im.tobytes() for im in panda_grid.values()})==49
assert len({im.tobytes() for im in horse_grid.values()})==35
with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
    for n,b in files.items():z.writestr(n,b)
with zipfile.ZipFile(out) as z:assert z.testzip() is None
# Contact sheet with real 16x16 sprites enlarged nearest-neighbour.
W=900;H=1250;sheet=Image.new('RGB',(W,H),'#202329');d=ImageDraw.Draw(sheet)
font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'; bold='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
def f(s,b=False):return ImageFont.truetype(bold if b else font,s)
def label(x,y,t,size=16,anchor=None,fill='#e7e8ec',b=False):d.text((x,y),t,font=f(size,b),fill=fill,anchor=anchor)
def cell(im,x,y,sz=64,original=False):
    d.rounded_rectangle((x,y,x+sz+12,y+sz+12),radius=4,fill='#8f959e',outline='#d2d5da' if original else '#4c5868',width=2)
    im=im.resize((sz,sz),Image.Resampling.NEAREST);sheet.paste(im,(x+6,y+6),im)
label(30,22,'VISUALS / VARIANT STUDY',29,b=True);label(30,64,'16×16 source-derived pixel art • Minecraft 26.4.1 • experimental',16,fill='#afb9c6')
label(30,104,'01   Panda genetics — 49 combinations',22,b=True)
label(30,137,'Rows: main gene   /   columns: hidden gene   /   light outline: original',15,fill='#afb9c6')
for j,b in enumerate(pg):label(155+j*100,170,b.capitalize(),14,anchor='mt')
for i,a in enumerate(pg):
    label(30,210+i*76,a.capitalize(),15,anchor='lm')
    for j,b in enumerate(pg):cell(panda_grid[a,b],123+j*100,185+i*76,52,a==b)
label(30,735,'02   Horse coat markings — 35 combinations',22,b=True)
for j,c in enumerate(hc):label(155+j*100,773,c.replace('_',' ').title(),13,anchor='mt')
for i,m in enumerate(hm):
    label(30,811+i*67,m.replace('_',' ').title(),13,anchor='lm')
    for j,c in enumerate(hc):cell(horse_grid[c,m],123+j*100,788+i*67,48,i==0)
label(30,1135,'03   Potion bottle variants',20,b=True)
for i,k in enumerate(kinds):
    x=30+i*290;label(x,1165,k.replace('_',' ').title(),13)
    for j,s in enumerate(states):cell(potion_grid[k,s],x+95+j*48,1184,32,False)
sheet.save(out.parent/'visuals-variants-preview.png')
(out.parent/'visuals-variants-test-commands.txt').write_text('\n'.join(commands)+'\n',encoding='utf8')
print('new PNG:',len(new_images),'new models:',len(new_models),'item defs:',len(changed),'output files:',len(files),'bytes:',out.stat().st_size)

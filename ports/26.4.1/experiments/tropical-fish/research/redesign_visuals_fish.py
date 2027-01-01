from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from PIL import Image, ImageDraw, ImageFont
import io,json,itertools,sys
root=Path(__file__).parent
src=Path(sys.argv[1]) if len(sys.argv)>1 else root/'visuals-2.0.2-MC26.4.1-completion-preview.zip'
out=root/'visuals-2.0.2-MC26.4.1-fish-redesign.zip'
with ZipFile(src) as z: files={n:z.read(n) for n in z.namelist() if not n.endswith('/')}
M='tropical_fish_items/assets/minecraft/'
F='item/visuals_extended/fish/'
P='palettes/paletted_permutations/color_palettes/tropical_fish_bucket/'
patterns='kob sunstreak snooper dasher brinely spotty flopper stripey glitter blockfish betty clayfish'.split()
colors='white orange magenta light_blue yellow lime pink gray light_gray cyan purple blue brown green red black'.split()
def read(n):return Image.open(io.BytesIO(files[M+'textures/'+n+'.png'])).convert('RGBA')
def save(n,obj):files[M+n]=json.dumps(obj,ensure_ascii=False,separators=(',',':')).encode()
def model(n):return {'type':'minecraft:model','model':'minecraft:'+n}
def write_sprite(n,im):
 b=io.BytesIO();im.save(b,format='PNG');files[M+'textures/'+n+'.png']=b.getvalue();save('models/'+n+'.json',{'parent':'minecraft:item/generated','textures':{'layer0':'minecraft:'+n}});return model(n)
# Reference ramps are the original artist's 9-step ramps, not arbitrary HSV colors.
pals={(k,c):list(read(P+k+'/'+c).getdata()) for k in ('base','pattern') for c in colors}
# Full egg: hand-authored silhouette and curved shading, matching the salmon egg's
# compact cone, grey collar and water-blue pedestal. Fin pixels are part of silhouette.
# 0 = highlight, 6/7 = dark edge; . = transparent; W = neutral collar, w = collar shade.
small=[
'................',
'................',
'......667.......',
'.....60167......',
'....6012237.....',
'....6122347.....',
'...612233447....',
'..65022334457...',
'..65123344557...',
'.6512334455567..',
'.6552WWWWw5567..',
'.667WWwwwww677..',
]
large=[
'................',
'................',
'......6667......',
'.....601237.....',
'....60122347....',
'....61223347....',
'...6122334457...',
'..650223344557..',
'..651233445557..',
'.6512334455567..',
'.6552WWWWw5567..',
'.667WWwwwww677..',
]
# Hand-drawn motif vocabulary, adapted to the egg's front rather than scaled fish art.
# Each set lists 16x16 shell coordinates; highlights/shadows follow the underlying surface.
# The small egg cap in the bucket uses independently authored patterns below.
full_motifs={
 'kob':[(6,3),(6,4),(6,5),(5,6),(5,7),(5,8),(4,9),(9,5),(9,6),(9,7),(10,8),(10,9)],
 'sunstreak':[(5,5),(6,5),(7,5),(8,5),(9,5),(5,7),(6,7),(7,7),(8,7),(9,7),(10,7),(4,9),(5,9),(6,9),(7,9),(8,9),(9,9),(10,9)],
 'snooper':[(7,3),(7,4),(8,4),(8,5),(9,5),(9,6),(10,6),(10,7),(11,7),(11,8),(12,8)],
 'dasher':[(5,5),(6,5),(7,5),(8,5),(8,6),(9,6),(10,6),(11,6),(5,8),(6,8),(7,8),(8,8),(8,9),(9,9),(10,9)],
 'brinely':[(6,4),(7,4),(5,5),(6,5),(9,6),(10,6),(4,7),(5,7),(7,8),(8,8),(10,9),(11,9)],
 'spotty':[(7,4),(5,6),(9,6),(7,8),(11,8),(4,9),(10,9)],
 'flopper':[(6,4),(7,4),(8,4),(5,5),(6,5),(7,5),(5,6),(6,6),(4,7),(5,7),(4,8),(5,8),(4,9),(5,9)],
 'stripey':[(7,3),(7,4),(6,5),(6,6),(5,7),(5,8),(4,9),(9,4),(9,5),(8,6),(8,7),(7,8),(7,9),(11,6),(11,7),(10,8),(10,9)],
 'glitter':[(6,4),(8,4),(5,6),(7,6),(9,6),(6,8),(8,8),(10,8),(4,9),(12,9)],
 'blockfish':[(6,4),(7,4),(8,4),(6,5),(7,5),(8,5),(9,6),(10,6),(11,6),(9,7),(10,7),(11,7),(5,8),(6,8),(7,8),(5,9),(6,9),(7,9)],
 'betty':[(7,3),(6,4),(7,4),(8,4),(5,5),(9,5),(5,6),(10,6),(6,7),(9,7),(7,8),(8,8),(7,9),(8,9)],
 'clayfish':[(6,4),(7,4),(5,5),(7,5),(8,5),(5,6),(6,6),(9,6),(6,7),(7,7),(8,7),(10,7),(8,8),(9,8),(10,8),(10,9)]}
# Original clean WIP bucket, with its egg cap redrawn independently. Body is unchanged.
wip=read('item/tropical_fish_bucket/spawn_egg/spawn_egg_wip')
orig=read('item/tropical_fish_spawn_egg')
# The cap has 5 rows: keep the rim at y=6 and the metal bucket below unchanged.
cap_small=[
'................',
'......6667......',
'.....601237.....',
'..mm60122347mm..',
'..ms61223347sm..',
'..sWwwwwwwwwWs..',
]
cap_large=[
'................',
'......6667......',
'.....601237.....',
'..mm60122347mm..',
'..m6122334457m..',
'..sWwwwwwwwwWs..',
]
cap_motifs={
'kob':[(6,2),(6,3),(5,4),(9,3),(9,4)],
'sunstreak':[(6,2),(7,2),(8,2),(5,4),(6,4),(7,4),(8,4),(9,4),(10,4)],
'snooper':[(7,2),(8,3),(9,3),(10,4)],
'dasher':[(5,3),(6,3),(8,4),(9,4),(10,4)],
'brinely':[(6,2),(5,3),(9,3),(7,4),(10,4)],
'spotty':[(7,2),(5,4),(8,4),(10,4)],
'flopper':[(6,2),(7,2),(5,3),(6,3),(5,4),(6,4)],
'stripey':[(7,2),(6,3),(5,4),(9,3),(8,4),(11,4)],
'glitter':[(6,2),(8,2),(5,3),(7,3),(9,3),(6,4),(8,4),(10,4)],
'blockfish':[(6,2),(7,2),(6,3),(7,3),(9,3),(10,3),(9,4),(10,4)],
'betty':[(7,2),(6,3),(8,3),(7,4),(9,4)],
'clayfish':[(6,2),(7,2),(5,3),(8,3),(6,4),(9,4),(10,4)]}
neutral={'W':(240,228,228,255),'w':(194,184,184,255),'m':(107,100,101,255),'s':(79,74,74,255)}
# Enforce exact template dimensions. Coordinates not in the colored surface are clipped.
assert all(len(r)==16 for rows in (small,large,cap_small,cap_large) for r in rows)
art={}; refs={}; masks={}
for form,p in itertools.product(('egg','spawn_bucket'),patterns):
 is_large=patterns.index(p)>=6
 rows=(large if is_large else small) if form=='egg' else (cap_large if is_large else cap_small)
 motif=set((full_motifs if form=='egg' else cap_motifs)[p]); motif={(x,y) for x,y in motif if rows[y][x].isdigit() and int(rows[y][x])<6};masks[form,p]=motif
 for c in colors:
  a=Image.new('RGBA',(16,16));
  if form=='egg':a.paste(orig.crop((0,12,16,16)),(0,12))
  else:a.paste(wip.crop((0,6,16,16)),(0,6))
  for y,r in enumerate(rows):
   for x,s in enumerate(r):
    if s.isdigit():a.putpixel((x,y),pals['base',c][int(s)])
    elif s in neutral:a.putpixel((x,y),neutral[s])
  ref=F+f'redesign/{form}/body/{p}/{c}';art[form,p,'body',c]=a;refs[form,p,'body',c]=write_sprite(ref,a)
  a=Image.new('RGBA',(16,16))
  for x,y in motif:
   shade=int(rows[y][x]); # choose lighter ramp for the pattern, shaded across shell
   # Ramp differs from body even for equal base/pattern color; use opaque dots.
   idx=max(0,shade-2)
   a.putpixel((x,y),pals['pattern',c][idx])
  ref=F+f'redesign/{form}/motif/{p}/{c}';art[form,p,'motif',c]=a;refs[form,p,'motif',c]=write_sprite(ref,a)

def select(k,cases,fallback):return {'type':'minecraft:select','property':'minecraft:component','component':'minecraft:'+k,'cases':[{'when':v,'model':m} for v,m in cases],'fallback':fallback}
def new_tree(form,tree):
 # Preserve original has-component guards/fallbacks. Replace only explicit pattern branches.
 while tree['type']=='minecraft:condition':tree=tree['on_true']
 assert tree['component']=='minecraft:tropical_fish/pattern'
 for case in tree['cases']:
  p=case['when'];case['model']={'type':'minecraft:composite','models':[select('tropical_fish/base_color',[(c,refs[form,p,'body',c]) for c in colors],refs[form,p,'body','white']),select('tropical_fish/pattern_color',[(c,refs[form,p,'motif',c]) for c in colors],{'type':'minecraft:empty'})]}
eggpath='items/tropical_fish_spawn_egg.json';bucketpath='items/tropical_fish_bucket.json'
egg=json.loads(files[M+eggpath]);bucket=json.loads(files[M+bucketpath]);new_tree('egg',egg['model']);new_tree('spawn_bucket',bucket['model']['on_false']);save(eggpath,egg);save(bucketpath,bucket)
# Remove superseded sprites/models (not the original captured bucket layers).
for n in list(files):
 if n.startswith(M) and any('/'+F+s in n for s in ('egg_shell.','spawn_bucket/')):del files[n]
def render(form,p,b,c):
 a=art[form,p,'body',b].copy();a.alpha_composite(art[form,p,'motif',c]);return a
# Compare all valid combinations; ignore invisible RGB on transparent pixels.
def key(a):return tuple((r,g,b,alpha) if alpha else (0,0,0,0) for r,g,b,alpha in a.getdata())
counts={}
for form in ('egg','spawn_bucket'):
 u={key(render(form,p,b,c)) for p,b,c in itertools.product(patterns,colors,colors)};counts[form]=len(u)
# Visual comparison: all 12 patterns in same palette, then representative color pairs.
font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf';f=ImageFont.truetype(font,19);s=ImageFont.truetype(font,13)
cell=112; W=cell*12+24;H=760
sheet=Image.new('RGB',(W,H),'#242a30');d=ImageDraw.Draw(sheet)
d.text((12,10),'Visuals | tropical fish - hand-authored shell geometry and motifs',font=f,fill='white')
for i,p in enumerate(patterns):d.text((12+i*cell,49),p,font=s,fill='#e7e7e7')
for j,(form,b,c) in enumerate([('egg','orange','white'),('egg','cyan','yellow'),('spawn_bucket','orange','white'),('spawn_bucket','cyan','yellow'),('egg','black','purple')]):
 y=80+j*130;d.text((12,y-17),form+' / '+b+' + '+c,font=s,fill='#e7e7e7')
 for i,p in enumerate(patterns):
  x=12+i*cell;a=render(form,p,b,c).resize((96,96),Image.Resampling.NEAREST);d.rectangle((x,y,x+95,y+95),fill='#777e85');sheet.paste(a,(x,y),a)
sheet.save(root/'visuals-fish-redesign-preview.png')
files['FISH-REDESIGN-NOTES.txt']=('Unofficial derivative of Thanos1716 Visuals (CC BY-SA 4.0). Hand-authored egg/cap shade templates and 12 independently drawn pattern masks per form; palette ramps from the original pack. Captured bucket art unchanged. 26.4.1 runtime not tested. Distinct RGBA images: '+str(counts)+'\n').encode()
for n,b in files.items():
 if n.endswith(('.json','.mcmeta')):json.loads(b)
 if '/fish/redesign/' in n and n.endswith('.png'):Image.open(io.BytesIO(b)).verify()
# check reference paths for changed trees
for obj in (egg,bucket):
 def walk(o):
  if isinstance(o,dict):
   if o.get('type')=='minecraft:model' and '/fish/redesign/' in o['model']:
    r=o['model'].split(':')[1];assert M+'models/'+r+'.json' in files and M+'textures/'+r+'.png' in files
   for v in o.values():walk(v)
  elif isinstance(o,list):
   for v in o:walk(v)
 walk(obj)
with ZipFile(out,'w',ZIP_DEFLATED,compresslevel=6) as z:
 for n,b in sorted(files.items()):z.writestr(n,b)
with ZipFile(out) as z:assert z.testzip() is None
print(counts, 'files:',len(files),'bytes:',out.stat().st_size)

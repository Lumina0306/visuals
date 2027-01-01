"""Small orthographic block-model projection for sulfur cube sprite contents.
MIT. Uses vanilla block geometry/UVs, not game rendering or a full block-state engine.
"""
import math
from collections import Counter
from PIL import Image

ALIASES = dict(zip(
    'beetroot_seeds carrot cocoa_beans glow_berries melon_seeds pitcher_pod potato powder_snow_bucket pumpkin_seeds redstone string sweet_berries torchflower_seeds wheat_seeds'.split(),
    'beetroots carrots cocoa cave_vines melon_stem pitcher_crop potatoes powder_snow pumpkin_stem redstone_wire tripwire sweet_berry_bush torchflower_crop wheat'.split()))
INVISIBLE = {'barrier','light','structure_void'}
# Representative initial-state choices; not a registry bootstrap or full state simulation.
PREFERRED = {'age':'0','half':'bottom','type':'bottom','shape':'straight','face':'floor','facing':'north','axis':'y','rotation':'0','part':'foot','waterlogged':'false','powered':'false','open':'false','lit':'false','snowy':'false','hanging':'false','extended':'false','attached':'false','occupied':'false','inverted':'false','persistent':'false','stage':'0','layers':'1','candles':'1','eggs':'1','pickles':'1','bites':'0','level':'0','distance':'7','moisture':'0','power':'0','north':'none','south':'none','east':'none','west':'none','up':'true','down':'false','bottom':'true','berries':'false','bloom':'false','hinge':'left','vertical_direction':'up','thickness':'tip','orientation':'north_up','segment_amount':'1'}

def state_models(assets, block):
    state=assets.read_json(f'assets/minecraft/blockstates/{block}.json') or {}
    def first(v): return v[0] if isinstance(v,list) and v else v
    def score(key):
        props=dict(s.split('=',1) for s in key.split(',') if '=' in s)
        def want(k):
            if k=='half' and block=='small_dripleaf':return 'lower'
            if k=='half' and props[k] in ('lower','upper'):return 'lower'
            if k=='lit' and block.endswith('torch'):return 'true'
            if k=='shape' and (block=='rail' or block.endswith('_rail')):return 'north_south'
            return PREFERRED.get(k)
        return sum(0 if want(k)==v else 1 if want(k) is None else 4 for k,v in props.items()),key
    variants=state.get('variants',{})
    if variants:return [first(variants[min(variants,key=score)])]
    def match(cond):
        if not cond:return True
        if 'OR' in cond:return any(match(x) for x in cond['OR'])
        if 'AND' in cond:return all(match(x) for x in cond['AND'])
        for k,v in cond.items():
            vals=str(v).split('|'); pref=PREFERRED.get(k,'false')
            if pref=='none' and 'false' in vals:pref='false'
            if pref not in vals:return False
        return True
    return [first(p['apply']) for p in state.get('multipart',[]) if match(p.get('when'))]

def full_cube(assets, refs):
    for ref in refs:
        for e in assets.model(ref.get('model')).get('elements',[]):
            if e.get('from')==[0,0,0] and e.get('to')==[16,16,16] and not e.get('rotation') and len(e.get('faces',{}))==6:return True
    return False

def rotate(p, axis, angle, origin=(8,8,8), rescale=False):
    if not angle:return p
    q=[p[i]-origin[i] for i in range(3)];a=math.radians(angle);c,s=math.cos(a),math.sin(a)
    i,j={'x':(1,2),'y':(2,0),'z':(0,1)}[axis]
    q[i],q[j]=c*q[i]-s*q[j],s*q[i]+c*q[j]
    if rescale and abs(c)>.01:q[i]/=abs(c);q[j]/=abs(c)
    return tuple(q[i]+origin[i] for i in range(3))

def vertices(lo,hi,face):
    x,y,z=lo;X,Y,Z=hi
    # UV order: upper left, upper right, lower right, lower left as seen from outside.
    return {'north':[(X,Y,z),(x,Y,z),(x,y,z),(X,y,z)],'south':[(x,Y,Z),(X,Y,Z),(X,y,Z),(x,y,Z)],'west':[(x,Y,z),(x,Y,Z),(x,y,Z),(x,y,z)],'east':[(X,Y,Z),(X,Y,z),(X,y,z),(X,y,Z)],'up':[(x,Y,z),(X,Y,z),(X,Y,Z),(x,Y,Z)],'down':[(x,y,Z),(X,y,Z),(X,y,z),(x,y,z)]}[face]

def default_uv(lo,hi,face):
    x,y,z=lo;X,Y,Z=hi
    return {'north':[16-X,16-Y,16-x,16-y],'south':[x,16-Y,X,16-y],'west':[z,16-Y,Z,16-y],'east':[16-Z,16-Y,16-z,16-y],'up':[x,z,X,Z],'down':[x,16-Z,X,16-z]}[face]

def texture(assets, ref, tint, block):
    im=assets.image(ref)
    if im is None:return None
    meta=assets.read_json(f'assets/minecraft/textures/{ref}.png.mcmeta') or {}
    if 'animation' in meta:
        a=meta['animation'];w=a.get('width',min(im.size));h=a.get('height',min(im.size));frames=a.get('frames') or [0];n=frames[0];n=n.get('index',0) if isinstance(n,dict) else n
        if w<=0 or h<=0 or w>im.width or h>im.height:return None
        x=n%(im.width//w)*w;y=n//(im.width//w)*h;im=im.crop((x,y,x+w,y+h))
    if tint:
        color=None
        if block=='redstone_wire':color=(76,0,0)
        elif block in ('melon_stem','pumpkin_stem'):color=(0,255,0)
        else:
            kind='foliage' if any(x in ref for x in ('leaves','vine')) else 'grass' if any(x in ref for x in ('grass','fern')) else None
            cm=assets.image('colormap/'+kind) if kind else None
            if cm:color=cm.getpixel((127,191))[:3]
        if color:
            im=im.copy();im.putdata([tuple(round(a*b/255) for a,b in zip(p[:3],color))+(p[3],) for p in im.getdata()])
    return im

def render(assets, refs, block, size=64):
    """Fixed viewport: no crop or stretch to opaque bounds. Z-buffer textured quads."""
    pixels=[(0,0,0,0)]*(size*size);depth=[-1e9]*(size*size)
    # View from the south-east and slightly above. A fixed block-sized viewport.
    yaw=math.radians(20);pitch=math.radians(20);c,s=math.cos(yaw),math.sin(yaw);C,S=math.cos(pitch),math.sin(pitch);scale=size/22
    def project(p):
        x,y,z=(v-8 for v in p);u=c*x-s*z;d=s*x+c*z
        return (size/2+scale*u,size/2-scale*(C*y-S*d),S*y+C*d)
    for ref in refs:
        m=assets.model(ref.get('model'));ts=m.get('textures',{})
        for e in m.get('elements',[]):
            lo,hi=e.get('from'),e.get('to')
            if lo is None or hi is None:continue
            r=e.get('rotation',{})
            for face,f in e.get('faces',{}).items():
                if face not in ('north','south','west','east','up','down'):continue
                tex=assets.resolve_texture(f.get('texture'),ts)
                im=texture(assets,tex,f.get('tintindex',-1)>=0,block) if tex else None
                if im is None:continue
                pts=vertices(lo,hi,face);pp=[]
                for p in pts:
                    if 'axis' in r:p=rotate(p,r['axis'],r.get('angle',0),r.get('origin',(8,8,8)),r.get('rescale',False))
                    else:
                        for axis in 'xyz':p=rotate(p,axis,r.get(axis,0),r.get('origin',(8,8,8)))
                    p=rotate(p,'x',-ref.get('x',0));p=rotate(p,'y',-ref.get('y',0));pp.append(project(p))
                a,b,_,d=pp;bx,by,bz=(b[i]-a[i] for i in range(3));dx,dy,dz=(d[i]-a[i] for i in range(3));det=bx*dy-by*dx
                # Cull back faces; zero-thickness cross models have explicit faces on both sides.
                if det<=1e-8:continue
                uv=f.get('uv',default_uv(lo,hi,face));turn=f.get('rotation',0)//90%4
                # Simple directional face shading; retain original texture palette as much as possible.
                shade={'up':1.,'south':.96,'east':.86,'north':.91,'west':.86,'down':.72}[face] if e.get('shade',True) else 1.
                for y in range(max(0,math.floor(min(p[1] for p in pp))),min(size,math.ceil(max(p[1] for p in pp)))):
                    for x in range(max(0,math.floor(min(p[0] for p in pp))),min(size,math.ceil(max(p[0] for p in pp)))):
                        xx,yy=x+.5-a[0],y+.5-a[1];u=(xx*dy-yy*dx)/det;v=(bx*yy-by*xx)/det
                        if not (0<=u<1 and 0<=v<1):continue
                        z=a[2]+u*bz+v*dz;idx=y*size+x
                        if z<depth[idx]-1e-5:continue
                        for _ in range(turn):u,v=v,1-u
                        tx=int((uv[0]+u*(uv[2]-uv[0]))*im.width/16);ty=int((uv[1]+v*(uv[3]-uv[1]))*im.height/16)
                        p=im.getpixel((max(0,min(im.width-1,tx)),max(0,min(im.height-1,ty))))
                        if p[3]<16:continue
                        pixels[idx]=tuple(round(k*shade) for k in p[:3])+(p[3],);depth[idx]=z
    out=Image.new('RGBA',(size,size));out.putdata(pixels)
    # Center the projection without changing its scale or proportions.
    bbox=out.getbbox()
    if bbox:
        shift=(round(size/2-(bbox[0]+bbox[2])/2),round(size/2-(bbox[1]+bbox[3])/2))
        centered=Image.new('RGBA',out.size);centered.paste(out,shift);out=centered
    return out

def downsample(im,w,h):
    """Preserve proportions and empty space. Pick actual texel color, not a blurred RGB mix."""
    bbox=im.getbbox();out=Image.new('RGBA',(w,h))
    if not bbox:return out
    # Use the full available width for flat geometry, but always one isotropic scale.
    n=min(w,max(min(w,h),int(h*im.height/max(1,bbox[3]-bbox[1]))))
    x0=(w-n)//2;y0=(h-n)//2
    for y in range(n):
        for x in range(n):
            if not (0<=x0+x<w and 0<=y0+y<h):continue
            x1,x2=x*im.width//n,(x+1)*im.width//n;y1,y2=y*im.height//n,(y+1)*im.height//n
            region=list(im.crop((x1,y1,x2,y2)).getdata());visible=[p for p in region if p[3]>15]
            if not visible:continue
            coverage=sum(p[3] for p in visible)/(255*len(region))
            if coverage<.035:continue
            center=im.getpixel(((x1+x2)//2,(y1+y2)//2))
            p=center if center[3]>15 else Counter(visible).most_common(1)[0][0]
            # Binary pixel-art coverage; retain the selected texel's intrinsic alpha.
            # Shell blending (50% in its center) is applied exactly once by compose().
            out.putpixel((x0+x,y0+y),p)

    return out

def special_projection(item, mat):
    # Block entity models cannot be loaded from block JSON. Conservative 2D silhouette approximations.
    if item.endswith('shulker_box'):return None
    if item.endswith('chest'):w,h=14,13
    elif item.endswith('_banner'):w,h=10,14
    elif item.endswith('copper_golem_statue'):w,h=10,13
    elif item.endswith('_head') or item.endswith('_skull'):w,h=8,8
    elif item=='decorated_pot':w,h=12,15
    elif item=='conduit':w,h=6,6
    else:return None
    canvas=Image.new('RGBA',(16,16));patch=mat.resize((w,h),Image.Resampling.NEAREST)
    canvas.paste(patch,((16-w)//2,(16-h)//2));return canvas

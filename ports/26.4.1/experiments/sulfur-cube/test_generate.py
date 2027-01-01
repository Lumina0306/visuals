"""Offline structural tests; mocked materials are never written into the active experiment."""
import argparse
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile
from PIL import Image
import generate as g
import shape


def png(im):
    data=io.BytesIO();im.save(data,format='PNG');return data.getvalue()


def fixture(path, ids):
    """Fake JAR for exercising registry coverage, not a vanilla asset source."""
    with ZipFile(path,'w') as z:
        z.writestr('version.json',json.dumps({'id':g.VERSION}))
        for form,id in g.FORMS.items():
            # Preserve the shape and eye locations of a synthetic test sprite.
            base=Image.new('RGBA',(16,16),(0,0,0,0))
            for y in range(1,15):
                for x in range(2,14):base.putpixel((x,y),(190,180,90,255))
            if form=='bucket':
                for x,y in g.EYES:base.putpixel((x,y),(50,30,20,255))
            z.writestr(f'assets/minecraft/textures/item/{id}.png',png(base))
        # Realistic parent/texture indirection and model entries, but artificial material.
        material=Image.new('RGBA',(16,16),(20,50,180,255))
        for y in (3,7,11,15):
            for x in range(16):material.putpixel((x,y),(50,10,10,255))
        z.writestr('assets/minecraft/textures/block/test_material.png',png(material))
        z.writestr('assets/minecraft/models/block/test_parent.json',json.dumps({'textures':{'particle':'#all'},'elements':[{'from':[0,0,0],'to':[16,16,16],'faces':{f:{'texture':'#all'} for f in ('north','south','west','east','up','down')}}]}))
        for name in ids:
            z.writestr(f'assets/minecraft/items/{name}.json',json.dumps({'model':{'type':'minecraft:model','model':'minecraft:block/'+name}}))
            z.writestr(f'assets/minecraft/models/block/{name}.json',json.dumps({'parent':'minecraft:block/test_parent','textures':{'all':'minecraft:block/test_material'}}))


class GeneratorTests(unittest.TestCase):
    def test_pinned_registry(self):
        blocks=g.pinned_candidates();items=g.pinned_items();survival=g.survival_items(g.ROOT/'swallowable-archetypes.csv')
        self.assertEqual((len(blocks),len(items),len(survival)),(1153,1685,346))
        self.assertTrue(survival<=blocks<=items)
        self.assertTrue({'oak_planks','barrier','bedrock','command_block'}<=blocks)
        self.assertNotIn('air',items)

    def test_masks_and_transparent_pixels(self):
        b=Image.new('RGBA',(16,16),(160,180,80,255));m=Image.new('RGBA',(16,16),(200,20,200,255))
        for form in g.FORMS:
            out=g.compose(form,'stone',b,m)
            self.assertEqual(out.getchannel('A').tobytes(),b.getchannel('A').tobytes())
            self.assertNotEqual(out.tobytes(),b.tobytes())
            if form=='bucket':self.assertTrue(all(out.getpixel(p)==b.getpixel(p) for p in g.EYES))
            transparent=Image.new('RGBA',(16,16),(200,20,200,0))
            self.assertEqual(g.compose(form,'stone',b,transparent).tobytes(),b.tobytes())

    def test_sparse_material_keeps_shape(self):
        bases={f:Image.new('RGBA',(16,16),(160,180,80,255)) for f in g.FORMS}
        mat=Image.new('RGBA',(64,64))
        for y in range(15,49):
            for x in range(29,35):mat.putpixel((x,y),(190,40,40,255))
        _,forms,fitted=g.compose_material('torch',bases,mat,projected=True)
        self.assertFalse(fitted)
        for f in g.FORMS:
            self.assertNotEqual(forms[f].tobytes(),bases[f].tobytes())
            w,h=g.STENCILS[f][0][2:]
            bbox=shape.downsample(mat,w,h).getbbox()
            self.assertLessEqual(bbox[2]-bbox[0],2)
            self.assertGreater(bbox[3]-bbox[1],bbox[2]-bbox[0])

    def test_all_scopes_and_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);jar=root/'fixture.jar';fixture(jar,g.pinned_items())
            for scope,count in [('samples',5),('survival',346),('all',1167),('items',1685)]:
                with self.subTest(scope=scope):
                    out=root/scope
                    args=argparse.Namespace(client_jar=jar,scope=scope,registries=None,registry_from_assets=False,extra_items=None,output=out,apply=False,allow_unresolved=False)
                    with contextlib.redirect_stdout(io.StringIO()):report=g.generate(args)
                    self.assertEqual(report['candidate_count'],count)
                    self.assertEqual(report['generated_count'],count if scope in ('samples','survival') else 1166)
                    self.assertEqual(report['unresolved'],[])
                    for form in g.FORMS:self.assertEqual(report['forms'][form]['content_cases'],report['generated_count'])
                    self.assertLess(report['forms']['egg']['unique_sprites'],count)
                    manifest=json.loads((out/'manifest.json').read_text())
                    self.assertEqual(set(manifest['write']),{p.relative_to(out/'delta').as_posix() for p in (out/'delta').rglob('*') if p.is_file()})


if __name__=='__main__':unittest.main()

import os, glob
src = open('/home/user/blrig/blrig.py').read().split("if __name__ == '__main__':")[0].replace('PADL, PADT, PADR, PADB = 70, 60, 70, 10', 'PADL, PADT, PADR, PADB = 130, 60, 130, 10')
os.environ['OUT'] = '/home/user/e001/hr'; exec(src)
setp(); tex = next(nd for nd in bpy.data.materials['body'].node_tree.nodes if nd.type == 'TEX_IMAGE')
for p in sorted(glob.glob(f"/home/user/kit/combo/{N}_{os.environ['EYE']}_*.png")):
    tex.image = bpy.data.images.load(p); sc.render.filepath = f'{OUT}/face/{os.path.basename(p)}'; bpy.ops.render.render(write_still=True)
print('DONE')

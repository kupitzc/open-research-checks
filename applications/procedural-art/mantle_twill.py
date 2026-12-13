"""Author Slingers' woven expedition insignia and stitched hems at print UV scale."""
import argparse
from pathlib import Path
from PIL import Image, ImageDraw
import math, random
size=512
rng=random.Random(191126)
coarse=Image.new('L',(16,16));coarse.putdata([rng.randrange(40,220) for _ in range(256)])
broad=coarse.resize((size,size),Image.Resampling.BICUBIC).load()
paint=Image.new('RGB',(size,size),(138,99,53));d=ImageDraw.Draw(paint)
d.polygon([(0,0),(165,0),(106,512),(0,512)],fill=(64,66,61));d.polygon([(136,0),(147,0),(89,512),(78,512)],fill=(190,161,100))
d.polygon([(350,0),(512,0),(512,242),(459,203)],fill=(98,80,59))
# A broken eclipse crossed by three ascending rays, printed between the yoke and pack flap.
d.arc((174,91,338,236),start=14,end=318,fill=(209,196,153),width=11)
for k in range(3):
 x0=186+36*k;d.polygon([(x0,215),(x0+26,137-k*11),(x0+45,124-k*11),(x0+15,211)],fill=(220,205,155))
for edge in [11,495]:
 d.line((edge,0,edge,512),fill=(76,64,48),width=4)
 for j in range(0,512,9):d.line((edge,j,edge,j+4),fill=(182,150,96),width=2)
for k in [480,488]:d.line((0,k,512,k),fill=(71,66,53),width=3)
pixels=paint.load()
for y in range(size):
 for x in range(size):
  grain=broad[x,y]/255*17-30*(y/size)**2+rng.gauss(0,4)+4*math.sin(.5*math.pi*(x+y))+2*math.sin(math.pi*y/3)
  pixels[x,y]=tuple(min(255,max(0,round(c+grain))) for c in pixels[x,y])
parser = argparse.ArgumentParser(description="Generate a seeded woven game texture.")
parser.add_argument("output", type=Path)
paint.save(parser.parse_args().output)

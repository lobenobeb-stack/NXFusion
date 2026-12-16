"""Original landscape backgrounds for empty libraries and games without local art."""
from functools import lru_cache
import hashlib
import random
import math

from PIL import Image, ImageDraw, ImageOps, ImageFilter, ImageColor


# Sky, horizon, sun, distant peaks, foothills, foreground.
PALETTES = (
    ('#181845','#985cf0','#ffdcab','#864bd5','#422d90','#101333'),
    ('#071940','#167eac','#a1fff4','#20698b','#133862','#071833'),
    ('#391d50','#ed7863','#ffeb9a','#bd4c68','#792e58','#2a163e'),
    ('#092542','#04a598','#e4ffc5','#127989','#184969','#0b2141'),
    ('#182350','#4779ef','#fdace5','#5d51bf','#3c347f','#0d193f'),
    ('#261143','#cd569a','#ffe391','#892f76','#522769','#1a143d'),
)


def mix(a,b,t):
    return tuple(round(x+(y-x)*t) for x,y in zip(a,b))


@lru_cache(maxsize=6)
def landscape(seed):
    """Draw a panorama once per variation, independently of the window size."""
    rng = random.Random(seed)
    w,h = 1600,640
    sky,edge,sun,ridge,hill,ink = [ImageColor.getrgb(c) for c in PALETTES[seed%len(PALETTES)]]
    image = Image.new('RGB',(w,h))
    pen = ImageDraw.Draw(image)
    for y in range(h):
        t=min(1,y/410)
        pen.line((0,y,w,y),fill=mix(sky,edge,t**1.55))
    cx,cy = (1110,292) if seed==0 else (rng.randint(790,1150),rng.randint(245,349))
    radius = 124 if seed==0 else rng.randrange(63,144)
    glow=Image.new('L',(w//8,h//8))
    ImageDraw.Draw(glow).ellipse(((cx-radius*2)//8,(cy-radius*2)//8,
                                 (cx+radius*2)//8,(cy+radius*2)//8),fill=110)
    image.paste(sun,(0,0,w,h),glow.filter(ImageFilter.GaussianBlur(18)).resize((w,h)))
    pen=ImageDraw.Draw(image,'RGBA')
    for _ in range(245):
        x,y=rng.randrange(w),rng.randrange(383)
        a=rng.randrange(55,215)
        pen.ellipse((x,y,x+2,y+2),fill=(255,255,255,a))
        if a>207:
            pen.line((x-4,y+1,x+6,y+1),fill=(255,255,255,135))
            pen.line((x+1,y-4,x+1,y+6),fill=(255,255,255,135))
    for x,y,length in [(884,210,205),(660,270,90),(1360,200,135)]:
        for i in range(length):
            pen.line((x+i,y-i*.49,x+i+1,y-(i+1)*.49),fill=(250,246,255,int(210*(1-i/length)**2)),width=2)
    for r in (radius+18,radius+75,radius+165):
        pen.ellipse((cx-r,cy-r,cx+r,cy+r),outline=(*sun,64),width=1)
    pen.ellipse((cx-radius,cy-radius,cx+radius,cy+radius),fill=sun)
    for i in range(7):
        y=cy+6+i*17
        pen.line((cx-radius-2,y,cx+radius+2,y),fill=(*edge,120),width=2+i)
    if seed%3==1:
        # A harbor with two layers of towers. Reflect the same lights in the water.
        for layer,color in enumerate((ridge,ink)):
            x=-15
            while x<w:
                width=rng.randint(20,82)
                y=min(398,420-rng.randint(26,200)+layer*50+max(0,80-abs(x-cx)//2))
                pen.rectangle((x,y,x+width,420),fill=color)
                pen.rectangle((x,y,x+width//4,420),fill=mix(color,edge,.20))
                if width>46:
                    pen.rectangle((x+10,y-14,x+width-10,y),fill=color)
                    pen.line((x+20,y,x+20,y-34),fill=color,width=4)
                    pen.ellipse((x+17,y-37,x+23,y-31),fill=sun)
                for u in range(x+8,x+width-5,13):
                    for v in range(y+9,415,17):
                        if rng.random()<.32:
                            pen.rectangle((u,v,u+5,v+6),fill=(*sun,rng.randint(70,230)))
                x+=width+rng.randint(0,9)
        water=image.crop((0,200,w,420)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        image.paste(water.filter(ImageFilter.GaussianBlur(4)),(0,420))
        pen.rectangle((0,420,w,h),fill=(*ink,100))
        for _ in range(330):
            x=rng.randrange(w)
            y=rng.randrange(420,h)
            pen.line((x,y,x+rng.randrange(8,92),y),fill=(*sun,rng.randint(10,100)),width=2)
        return image
    # A broken skyline with shaded faces, snow caps and layers of haze.
    for layer,base,color in [(0,388,ridge),(1,448,hill),(2,532,ink)]:
        left=-120
        while left<w:
            width=rng.randrange(170,440)
            x=left+rng.randrange(58,width-54)
            peak=base-rng.randint(40,149)+int(85*max(0,1-abs(x-cx)/370))
            if layer==1 and abs(x-cx)>315:
                peak-=90
            bottom=base+58
            crag=[(left,bottom)]
            for i in range(1,8):
                crag.append((left+(x-left)*i//8,bottom+(peak-bottom)*i//8+rng.randint(-10,12)))
            crag.extend([(x,peak),(left+width,bottom)])
            pen.polygon(crag,fill=color)
            bright=mix(color,edge,.22)
            pen.polygon([(x,peak),(left+width,bottom),(x+width*.25,bottom-10),
                         (x+width*.09,peak+(bottom-peak)*.65),(x+width*.14,peak+(bottom-peak)*.56)],
                        fill=bright)
            if layer<2 and bottom-peak>146:
                pen.polygon([(x,peak),(x+(left+width-x)*.43,peak+(bottom-peak)*.43),
                             (x+14,peak+31),(x+14,peak+47),(x-4,peak+20),
                             (x-31,peak+42)],fill=(*sun,125))
            left+=width//2
        pen.rectangle((0,base+56,w,h),fill=color)
    if seed%3==2:
        # Layered hills and a winding trail leading up to the skyline.
        for i in range(3):
            edge_y=397+i*66
            contour=[(x,edge_y+42*math.sin(x/202+i*2)) for x in range(0,w+1,8)]
            pen.polygon([(0,h),*contour,(w,h)],fill=mix(ink,hill,1-i/2))
        for y in range(424,h):
            t=(y-424)/(h-424)
            x=cx+int(185*t*math.sin(t*8))
            width=int(1+68*t*t)
            pen.line((x-width,y,x+width,y),fill=mix(edge,sun,.6-t*.45))
        return image
    for _ in range(58):
        x=rng.randint(0,w)
        y=rng.randint(482,564)-int(abs(x-cx)*.07)
        height=rng.randint(30,145)
        for i in range(4):
            half=height*(.065+.025*i)
            top=y-height+height*i*.17
            pen.polygon([(x,top),(x-half,top+height*.49),(x+half,top+height*.49)],fill=ink)
        pen.line((x,y-height,x,y+100),fill=ink,width=4)
    return image


def scene(game, size, data, hero=False):
    paths=[game.get(k) for k in (('backdrop','cover','icon') if hero else ('cover','icon','backdrop'))]
    if hero:
        paths.append(data.get('wallpaper'))
    image=None
    for path in paths:
        if not isinstance(path,str) or not path:
            continue
        try:
            with Image.open(path) as im:
                if im.width*im.height>32_000_000:
                    continue
                im.draft('RGB',size)
                image=ImageOps.fit(ImageOps.exif_transpose(im).convert('RGB'),size,
                                   method=Image.Resampling.LANCZOS)
            if path==data.get('wallpaper') and data.get('blur'):
                image=image.filter(ImageFilter.GaussianBlur(data['blur']))
            break
        except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
            continue
    if image is None:
        seed=int(hashlib.sha256(game['id'].encode()).hexdigest()[:6],16)%47+1 if game else 0
        image=ImageOps.fit(landscape(seed),size,method=Image.Resampling.LANCZOS,centering=(.68,.5))
    if hero:
        # Protect text contrast over bright custom backdrops.
        mask=Image.new('L',(100,50))
        dim=data.get('dim',45)/500
        mask.putdata([round(255*min(1,max(.91-1.26*x/99,0)**1.25+dim+.75*(y/49)**5))
                      for y in range(50) for x in range(100)])
        image.paste((7,10,24),(0,0,*size),mask.resize(size,Image.Resampling.BILINEAR))
    return image

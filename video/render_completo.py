"""Render local del manual v2. Ejecutar con python3 -B render_completo.py."""
import argparse
import html
import io
import math
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
os.environ['OPENBLAS_NUM_THREADS'] = '1'
sys.path.insert(0, str(ROOT.parent / 'manual'))
import build as manual
import iso3d as iso
import render_muestra as sample
import cairosvg
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from render_muestra import BG, STAGE, PAPER, BACK, RULE, GREEN, MUTE, INK, ORANGE, BLUE
from render_muestra import font, txt, pill, disc, ease

W, H = 1920, 1080
STEP_SECONDS, REVIEW_START = 32, 22
CACHE = ROOT / 'cache'
SALIDA = ROOT / 'salida'
VIDEO = SALIDA / '01-liqui-liqui.mp4'
KEY = 'liquiliqui'
MODEL = manual.carga.model(KEY)
FIG = manual.FIG[KEY]
INFO = manual.V1.INFO[KEY]
SYMBOL = str(sample.DEJAVU / 'DejaVuSans.ttf')
assert len(MODEL.steps) == len(FIG['steps']) == 13
# Inicio de cada acción, conforme al movimiento que describe su verbo.
CUES = {1:[0,5,14], 2:[0,6,15], 3:[0,5,16], 4:[0,12,15],
        5:[0,15], 6:[0,5,16], 7:[0,6,14], 8:[0,4,15],
        9:[0,14], 10:[0,5,16], 11:[0,15], 12:[0,14,17], 13:[0,8,16]}
PHASE_CUT = ['Une las dos marcas con la regla','Corta por la marca','Así queda']


def plain(s):
    return html.unescape(re.sub('<[^>]+>', '', s))


def wrap(s, size, width, weight='Regular'):
    lines = []
    for word in s.split():
        if lines and font(size, weight).getlength(lines[-1]+' '+word) <= width:
            lines[-1] += ' '+word
        else:
            lines.append(word)
    return lines


def lines(d, x, y, s, size, width, weight='Regular', color=INK):
    for line in wrap(s, size, width, weight):
        # Barlow no incluye los símbolos geométricos del manual.
        at = x
        for token in re.split('([●○])', line):
            f = ImageFont.truetype(SYMBOL,size-3) if token in ('●','○') else font(size,weight)
            d.text((at,y+size),token,font=f,fill=color,anchor='ls')
            at += f.getlength(token)
        y += round(size*1.23)
    return y


def stage(i):
    im = Image.new('RGB',(W,H),BG)
    d = ImageDraw.Draw(im)
    d.rectangle((0,0,W,114),fill=INK)
    txt(d,(80,40),f'{INFO["name"]} · paso {i} de {len(MODEL.steps)}',37,'white','SemiBold')
    letter,part,_ = manual.part_of(FIG,i)
    txt(d,(1440,57),f'Parte {letter} · {part}',32,'#e3f0eb','Medium','rm')
    for n in range(1,len(MODEL.steps)+1):
        x = 1488+(n-1)*28
        if n<=i:
            disc(d,x,57,10 if n==i else 7,'#ff9863' if n==i else '#99c8b9')
        else:
            d.ellipse((x-7,50,x+7,64),outline='#91a89d',width=2)
    txt(d,(80,150),MODEL.steps[i-1]['title'],71,INK,'Bold')
    return im


def raster(svg, size):
    # Respeta la proporción del viewBox; Cairo no implementa paint-order para texto.
    v = [float(x) for x in re.search(r'viewBox="([^"]+)',svg)[1].split()]
    scale = min(size[0]/v[2], size[1]/v[3])
    svg = re.sub(r'(<text\b[^>]*?)stroke="white"',r'\1stroke="none"',svg)
    data = cairosvg.svg2png(bytestring=svg.encode(),output_width=max(1,round(v[2]*scale)),
                            output_height=max(1,round(v[3]*scale)))
    return Image.open(io.BytesIO(data)).convert('RGBA')


def place(im, img, box):
    x,y,w,h = box
    if img.width>w or img.height>h:
        img = img.copy()
        img.thumbnail((w,h),Image.Resampling.LANCZOS)
    im.paste(img,(int(x+(w-img.width)/2),int(y+(h-img.height)/2)),img if img.mode=='RGBA' else None)


def paper_image(paper, size):
    lo,hi = paper.bounds()
    return raster(manual.svg_state(paper,22,lo,hi,pad=.09),size)


def cover():
    im = Image.new('RGB',(W,H),BG)
    d = ImageDraw.Draw(im)
    d.rectangle((0,0,W,114),fill=INK)
    txt(d,(80,40),'5 origamis con billetes',37,'white','SemiBold')
    txt(d,(1840,57),'Venezuela en billetes',32,'#e3f0eb','Medium','rm')
    txt(d,(105,302),INFO['name'],110,INK,'Bold')
    txt(d,(110,456),INFO['kicker'],44,GREEN,'Medium')
    d.line((110,560,850,560),fill=RULE,width=3)
    txt(d,(110,626), ' · '.join([f'{len(MODEL.steps)} pasos',INFO['tiempo'],'Nivel']),48,INK,'SemiBold')
    d.text((110+font(48,'SemiBold').getlength('13 pasos · 25 min · Nivel '),618),'★'*INFO['nivel'],
           font=ImageFont.truetype(SYMBOL,46),fill=ORANGE)
    txt(d,(110,723),' + '.join(f'{n} × {bill}' for bill,n in INFO['billetes']),41,MUTE)
    pill(d,(965,216,1840,918),STAGE,25)
    place(im,paper_image(MODEL.steps[-1]['after'],(680,495)),(1000,252,805,585))
    txt(d,(1402,844),'Así quedará',34,GREEN,'SemiBold','mm')
    return im


def dimension(d,a,b,label,vertical=False):
    x,y=a
    xx,yy=b
    d.line((a,b),fill=BLUE,width=2)
    for (px,py),sg in [(a,1),(b,-1)]:
        if vertical:
            d.line((px-7,py,px+7,py),fill=BLUE,width=2)
            d.polygon([(px,py),(px-4,py+sg*11),(px+4,py+sg*11)],fill=BLUE)
        else:
            d.line((px,py-7,px,py+7),fill=BLUE,width=2)
            d.polygon([(px,py),(px+sg*11,py-4),(px+sg*11,py+4)],fill=BLUE)
    cx,cy=(x+xx)/2,(y+yy)/2
    f=font(27,'SemiBold')
    box=d.textbbox((cx,cy),label,font=f,anchor='mm')
    pill(d,(box[0]-4,box[1]-3,box[2]+4,box[3]+3),STAGE,4)
    txt(d,(cx,cy),label,27,BLUE,'SemiBold','mm')


def review(i):
    st = MODEL.steps[i-1]
    rv = FIG['revisa'].get(i,{})
    entries = rv.get('checks',[FIG['steps'][i]['donde']])
    im = stage(i)
    d = ImageDraw.Draw(im)
    pill(d,(80,263,1840,916),STAGE,24,RULE)
    txt(d,(132,309),'Revisa antes de seguir',61,GREEN,'Bold')
    y = 406
    for entry in entries:
        pill(d,(136,y+8,170,y+42),'white',6,GREEN)
        y = lines(d,193,y,plain(entry),39,1035)+21
    if 'fix' in rv:
        y += 8
        d.line((136,y,1228,y),fill=RULE,width=2)
        y = lines(d,136,y+20,'¿No te quedó así? '+plain(rv['fix'])+
                  (f' Luego sigue con el paso {i+1}.' if i<len(MODEL.steps) else ''),34,1095,'Medium')
    assert y<902,(i,y)
    if i==1:
        place(im,tools_diagram(i,1),(1260,350,530,472))
    else:
        p = st['after']
        if rv.get('real')=='cuerpo':
            p=p.copy()
            p.facets=[f for f in p.facets if manual.Polygon(f.cur()).centroid.x<8.8]
        pic=paper_image(p,(495,433))
        if i==12:
            place(im,pic,(1260,445,530,148))
            place(im,pic,(1260,640,530,148))
        elif i in (2,7,13):
            # Medidas literales de la casilla del manual. Descontar el margen del SVG.
            sizes={2:('8,8 cm','6,9 cm'),7:('4,4 cm','5,9 cm'),13:('8,9 cm','5,9 cm')}
            lo,hi=p.bounds()
            pic=paper_image(p,(415,375))
            cx,cy=1515,584
            place(im,pic,(cx-210,cy-190,420,380))
            half=(np.array(pic.size)/2)*(hi-lo)/(hi-lo+.18)
            hx,hy=half
            dimension(d,(cx-hx,cy+hy+26),(cx+hx,cy+hy+26),sizes[i][0])
            dimension(d,(cx+hx+38,cy-hy),(cx+hx+38,cy+hy),sizes[i][1],True)
        else:
            place(im,pic,(1260,355,530,465))
    return im


def footer(d,labels,phase):
    for j,label in enumerate(labels):
        x=[80,625,1238][j]
        end=[613,1228,1830][j]
        col=ORANGE if j==phase else MUTE
        d.line((x,940,end,940),fill=ORANGE if j==phase else RULE,width=5 if j==phase else 2)
        disc(d,x+22,993,22,ORANGE if j==phase else STAGE)
        txt(d,(x+22,991),'abc'[j],32,'white' if j==phase else col,'Bold','mm')
        sz=35
        while font(sz,'SemiBold').getlength(label)>end-x-65: sz-=1
        txt(d,(x+60,991),label,sz,col,'SemiBold' if phase==j else 'Regular','lm')


def tools_diagram(i,p,align=False):
    """Vista frontal. Las coordenadas de papel, puntos y cortes vienen de steps."""
    st=MODEL.steps[i-1]
    lo,hi=st['before'].bounds()
    scale=min(835/(hi[0]-lo[0]),438/(hi[1]-lo[1]))
    w,h=np.array(hi-lo)*scale
    x,y=(1050-w)/2,(600-h)/2
    im=Image.new('RGB',(1050,600),STAGE)
    d=ImageDraw.Draw(im)
    def xy(a):
        return (x+(a[0]-lo[0])*scale,y+(hi[1]-a[1])*scale)
    for f in sorted(st['before'].facets,key=lambda f:f.z):
        pts=[xy(a) for a in f.cur()]
        d.polygon(pts,fill=PAPER if f.front() else BACK)
        d.line(pts+[pts[0]],fill=INK,width=3)
    if i==1:
        length=st['dims'][0][1][0]
        right=x+scale*length*ease(p,.03,.58)
        yy=int(y+15)
        if right>x+2:
            d.rectangle((x,yy,right,yy+52),fill='#f4e9cc',outline=INK,width=2)
            for tick in range(int((right-x)/scale*10)+1):
                xx=x+scale*tick/10
                d.line((xx,yy,xx,yy+(19 if tick%10==0 else 11 if tick%5==0 else 6)),fill=INK,width=2)
                if tick%10==0:
                    txt(d,(xx+4,yy+22),str(tick//10),20,INK,'Medium')
        if p>.38:
            a,b,dim,_=st['dims'][0]
            x2=xy(b)[0]
            d.line((x,y-20,x2,y-20),fill=BLUE,width=3)
            for xx,sg in [(x,1),(x2,-1)]:
                d.line((xx,y-30,xx,y-5),fill=BLUE,width=2)
                d.polygon([(xx,y-20),(xx+sg*12,y-25),(xx+sg*12,y-15)],fill=BLUE)
            txt(d,((x+x2)/2,y-31),dim,32,BLUE,'Bold','mb')
        for j,(a,) in enumerate(st['marks']):
            r=9*ease(p,.63+j*.18,.71+j*.18)
            if r: disc(d,*xy(a),r,BLUE)
    elif i==7:
        # La capa izquierda o derecha se alza, aparece el punto y se aplana.
        for j,(a,) in enumerate(st['marks']):
            q=min(1,max(0,p*2-j))
            if q<=0: continue
            left=x+j*w/2
            hinge=left if j==0 else left+w/2
            sg=1 if j==0 else -1
            lift=ease(q,0,.3)*(1-ease(q,.68,1))
            if lift>0:
                d.rectangle((left,y,left+w/2,y+h),fill=PAPER,outline=INK,width=3)
                if q>.35: disc(d,*xy(a),10,BLUE)
                edge=hinge+sg*w/2*(1-.88*lift)
                pts=[(hinge,y),(edge,y-18*lift),(edge,y+h-18*lift),(hinge,y+h)]
                d.polygon(pts,fill=BACK)
                d.line(pts+[pts[0]],fill=ORANGE,width=4)
    else:
        cut=next(a for a in st['ann'] if a[0]=='cut')
        a,b=[np.array(xy(np.clip(q,lo,hi))) for q in cut[1:3]]
        pt=a+(b-a)*p
        if align:
            # La regla une las marcas; se retira antes de entrar la tijera.
            off=np.array([46,0])
            d.polygon([tuple(a),tuple(b),tuple(b+off),tuple(a+off)],fill='#f4e9cc',outline=INK)
            for j in range(1,int(np.linalg.norm(b-a)/scale*10)+1):
                ptick=a+(b-a)/np.linalg.norm(b-a)*j*scale/10
                d.line((tuple(ptick),tuple(ptick+off*(.4 if j%10==0 else .16))),fill=INK,width=2)
            for mark in (a,b): disc(d,*mark,7,BLUE)
            return im
        d.line((tuple(a),tuple(b)),fill='#acaaa5',width=2)
        d.line((tuple(a),tuple(pt)),fill='#b91c1c',width=5)
        direction=(b-a)/np.linalg.norm(b-a)
        side=np.array([-direction[1],direction[0]])
        for sign in [-1,1]:
            handle=pt-32*direction+sign*13*side
            blade=pt+23*direction-sign*9*side
            d.line((tuple(handle),tuple(blade)),fill=INK,width=5)
            hx,hy=handle
            d.ellipse((hx-9,hy-9,hx+9,hy+9),fill=STAGE,outline=ORANGE,width=5)
        disc(d,*pt,4,ORANGE)
    return im


def scene_image(sc,view,size=(1040,588)):
    svg=iso.render_scene(sc,view,max_w=120,max_h=75,S_max=10,label_size=3.35,pad=4)
    return raster(svg,size)


def mini_fold(st,angle):
    """Proyección frontal de la solapa sobre el plano de la mesa."""
    op,p1,p2,mover,sel,_=iso.sub_ops(st)[0]
    stay,move=iso.split_sel(st['before'],p1,p2,mover,sel)
    p1=np.asarray(p1,float)
    u=np.asarray(p2)-p1
    u/=np.linalg.norm(u)
    im=Image.new('RGBA',(270,176))
    d=ImageDraw.Draw(im)
    lo,hi=st['before'].bounds()
    scale=min(250/(hi[0]-lo[0]),155/(hi[1]-lo[1]))
    def face(f,moving):
        points=np.asarray(f.cur())
        if moving:
            rel=points-p1
            along=(rel@u)[:,None]*u
            points=p1+along+(rel-along)*math.cos(math.radians(angle))
        pts=[(135+(a-(lo[0]+hi[0])/2)*scale,88-(b-(lo[1]+hi[1])/2)*scale) for a,b in points]
        front=f.front()!=(moving and angle>90)
        d.polygon(pts,fill=PAPER if front else BACK)
        d.line(pts+[pts[0]],fill=ORANGE if moving else INK,width=3)
    groups=[(stay,False),(move,True)]
    if op=='mountain': groups.reverse()
    for group,moving in groups:
        for f in sorted(group,key=lambda f:f.z,reverse=moving and angle>90): face(f,moving)
    return im


def fold_pose(i,t):
    st=MODEL.steps[i-1]
    crease=st['op'][0]=='crease'
    start=4.7 if i in (3,6,8,10) else 2
    angle=100*ease(t,start,start+2.6)
    cam=ease(t,8.1,10.9)
    finish=11 if crease else 12
    angle+=80*ease(t,finish,finish+2.8)
    if crease: angle*=1-ease(t,15.3,18.6)
    phase_end=15.3 if crease else finish
    phase=0 if t<start else 1 if t<phase_end else 2
    return angle,cam,phase


def params(i,t):
    st=MODEL.steps[i-1]
    action=sum(t>=at for at in CUES[i])-1
    if i in (1,2,7,9,13):
        if i==1: p=.6*ease(t,5,10)+.4*ease(t,14,18)
        elif i==7: p=.15*ease(t,1,4)+.35*ease(t,6,10)+.5*ease(t,14,19)
        elif i==13: p=ease(t,8,14)
        else: p=ease(t,6 if i==2 else 2,14 if i==2 else 10)
        phase=0 if t<(5 if i!=9 else 2) else 1 if t<(15 if i!=9 else 12) else 2
        if i==13: phase=action
        return action,phase,round(p,4),round(ease(t,0.5,3.5) if t<8 else ease(t,16,19),4) if i==13 else 0
    a,cam,phase=fold_pose(i,t)
    return action,phase,round(a,3),round(cam,4)


def step_frame(i,key,still):
    action,phase,p,cam=key
    st=MODEL.steps[i-1]
    im=stage(i)
    d=ImageDraw.Draw(im)
    pill(d,(80,256,1179,904),STAGE,24)
    final=False
    if i in (1,2,7,9):
        labels={1:['Pon el billete acostado','Mide con la regla','Haz una marquita'],
                2:PHASE_CUT,7:['Levanta la solapa','Pon pegamento','Aprieta'],
                9:['Empieza plano','Corta por la marca','Así queda']}[i]
        if i in (2,9) and phase==2:
            scene=still['cut']
        else:
            scene=tools_diagram(i,p,align=i==2 and action==0)
        place(im,scene,(95,276,1070,610))
        mini=scene.copy()
        final=p==1 and phase==2
    elif i==13:
        labels=['Voltea el cuerpo','Pega una manga a cada lado','Vuelve a voltear']
        if action==0 and cam<1 or action==2:
            view=(0,60)
            turning=st if action==0 else dict(st,before=st['after'])
            phi=180*(cam if action==0 else 1-cam)
            sc=iso.scene_turn(turning,phi=phi,view=view)
            if phi==0:
                sc=iso.scene_flat(turning['before'],view=view)[0]
                if action==0: iso.add_dims(sc,st)
        else:
            view=(180,-60)
            sc=manual.asm_liqui(st,view,separation=1-p)
            if p>=1: sc.items=[(k,v) for k,v in sc.items if k=='group']
        scene=scene_image(sc,view)
        mini=scene.copy()
        place(im,scene,(98,276,1065,610))
        final=action==2 and cam==1
    else:
        crease=st['op'][0]=='crease'
        labels=list(sample.PHASES)
        if crease: labels=['Empieza plano','Dobla y marca','Abre otra vez']
        if st['op'][0]=='mountain': labels=['Empieza plano','Dobla hacia atrás','Marca bien con la uña']
        if i==6:
            sample.draw_fold(im,p,cam,1 if phase==0 else 2 if phase==1 or p<179 else 3)
        else:
            target=iso.mover_side_view(st) if st['op'][0]=='mountain' else (15,50)
            view=(-45+(target[0]+45)*cam,35.264+(target[1]-35.264)*cam)
            sc=iso.scene_fold(st,theta=p,view=view,labels=[],arrows=p<179 and not (crease and phase==2 and p==0))
            pic=scene_image(sc,view)
            place(im,pic,(103,278,1054,604))
        mini=mini_fold(st,p)
        final=phase==2 and (p==0 if crease else p==180)
    if final:
        if i!=1: mini=still['after'].copy()
        if i==12 and action==2:
            pair=Image.new('RGBA',(280,178))
            place(pair,mini,(0,8,280,72))
            place(pair,mini,(0,96,280,72))
            mini=pair
    footer(d,labels,phase)
    x=1248
    disc(d,x+24,324,24,ORANGE)
    txt(d,(x+24,322),str(action+1),34,'white','Bold','mm')
    txt(d,(x+63,323),'Haz esto',34,GREEN,'SemiBold','lm')
    act=FIG['steps'][i]['acts'][action]
    first=re.match(r'<b>(.*?)</b>(.*)',act)
    verb,body=plain(first[1]),plain(first[2]).strip()
    if body.startswith((':',',','.')):
        verb+=body[0]
        body=body[1:].lstrip()
    y=lines(d,x,382,verb,62,595,'Bold')
    fs=43
    while y+20+len(wrap(body,fs,590))*round(fs*1.23)>700: fs-=1
    lines(d,x,y+17,body,fs,590)
    label='Así queda' if final else labels[phase]
    lines(d,x,745,label,31,295,'SemiBold',MUTE)
    place(im,mini,(1558,711,269,169))
    return im


def encode(i):
    target=CACHE/f'{i:02}.mp4'
    if target.exists(): return
    partial=target.with_suffix('.part.mp4')
    # Un fotograma fuente cada dos muestras de salida; FFmpeg mantiene las pausas a 30 fps.
    rate=15
    cmd=['ffmpeg','-v','error','-y','-filter_threads','1','-f','rawvideo','-pix_fmt','rgb24',
         '-s','1920x1080','-r',str(rate),'-i','pipe:0','-vf','fps=30','-an','-c:v','libx264',
         '-threads','2','-preset','veryfast','-crf','20','-profile:v','high','-level:v','4.1',
         '-pix_fmt','yuv420p','-movflags','+faststart',str(partial)]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
        still={}
        if i:
            st=MODEL.steps[i-1]
            still['after']=paper_image(st['after'],(375,245))
            if i in (2,9): still['cut']=scene_image(iso.scene_cut(st),'left')
        last=None
        for n in range(rate*(STEP_SECONDS if i else 4)):
            t=n/rate
            key=params(i,t) if i and t<REVIEW_START else 'review' if i else 'cover'
            if key!=last:
                im=cover() if not i else review(i) if key=='review' else step_frame(i,key,still)
                pixels=im.tobytes()
                last=key
            proc.stdin.write(pixels)
        proc.stdin.close()
        if proc.wait(): raise RuntimeError(f'FFmpeg falló en {i}')
    partial.replace(target)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--pasos',type=int,nargs='+',choices=range(14))
    args=parser.parse_args()
    CACHE.mkdir(exist_ok=True)
    SALIDA.mkdir(exist_ok=True)
    for i in args.pasos if args.pasos is not None else range(14):
        print('Segmento',i,flush=True)
        encode(i)
    if args.pasos is None:
        listing=CACHE/'liqui.txt'
        listing.write_text(''.join(f"file '{i:02}.mp4'\n" for i in range(14)))
        subprocess.run(['ffmpeg','-v','error','-y','-f','concat','-safe','1','-i',str(listing),
                        '-c','copy','-an','-movflags','+faststart',str(VIDEO)],check=True)
        subprocess.run(['ffmpeg','-v','error','-y','-ss',str(4+5*STEP_SECONDS+8),'-i',str(VIDEO),
                        '-frames:v','1','-threads','1',str(SALIDA/'frame-liqui-liqui.png')],check=True)

if __name__=='__main__':
    main()

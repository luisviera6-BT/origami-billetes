"""Muestra del Liqui liqui. Ejecutar con python3 -B render_muestra.py."""
import io
import math
import os
import re
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

import cairosvg
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'lib'))
from lib import isokp
from models import liquiliqui

MODEL = liquiliqui()
W, H, FPS, SECONDS = 1920, 1080, 30, 38
SALIDA = ROOT / 'salida'
VIDEO = SALIDA / 'muestra-liqui-paso06.mp4'
SHOTS = {1: 'frame-01-inicio', 12: 'frame-02-puerta',
         16: 'frame-03-otro-angulo', 32: 'frame-04-revisa'}
INK, GREEN, MUTE = '#132e29', '#195749', '#46645a'
ORANGE, BLUE = '#c2410c', '#1d4ed8'
PAPER, BACK, STAGE, RULE = '#93c5ce', '#d9ecee', '#eef4f0', '#c4d5cd'
BG = '#fcfcf8'
FONTDIR = Path(os.environ.get('BARLOW_DIR', '/usr/share/fonts/truetype/sand-box/google/Barlow'))
DEJAVU = Path(os.environ.get('DEJAVU_DIR', '/usr/share/fonts/truetype/dejavu'))
PHASES = ['Empieza plano', 'Levántalo como una puerta', 'Acuéstalo encima y aplana']


@lru_cache(None)
def font(size, weight):
    path = FONTDIR / f'Barlow-{weight}.ttf'
    if not path.exists():
        suffix = '-Bold' if weight != 'Regular' else ''
        path = DEJAVU / f'DejaVuSans{suffix}.ttf'
    return ImageFont.truetype(str(path), size)


def txt(d, xy, string, size, color=INK, weight='Regular', anchor='lt', halo=0):
    d.text(xy, string, font=font(size, weight), fill=color, anchor=anchor,
           stroke_width=halo, stroke_fill=STAGE)


def pill(d, box, color, radius=16, outline=None):
    d.rounded_rectangle(box, radius, fill=color, outline=outline, width=2)


def disc(d, x, y, r, color):
    d.ellipse((x-r, y-r, x+r, y+r), fill=color)


def ease(t, start, end):
    u = min(1, max(0, (t-start)/(end-start)))
    return u*u*(3-2*u)


def header(d):
    d.rectangle((0, 0, W, 114), fill=INK)
    txt(d, (80, 40), 'Liqui liqui · paso 6 de 13', 37, 'white', 'SemiBold')
    txt(d, (1100, 43), 'Parte B · Haz el cuerpo', 32, '#e3f0eb', 'Medium')
    for n in range(13):
        x = 1488+n*28
        if n <= 5:
            disc(d, x, 57, 10 if n == 5 else 7, '#ff9863' if n == 5 else '#99c8b9')
        else:
            d.ellipse((x-7,50,x+7,64), outline='#91a89d', width=2)
    txt(d, (80, 150), 'Dobla el lado derecho al centro', 71, INK, 'Bold')


def flat(d, x, y, unit, done):
    """Vista de frente con la franja del cuello que queda visible en cada cara."""
    def panel(a, b, col):
        d.rectangle((x+a*unit, y, x+b*unit, y+5.9*unit),
                    fill=col, outline=INK, width=3)
    panel(0,2.2,BACK)
    panel(2.2,4.4,BACK if done else PAPER)
    for a in ([0,2.2] if done else [0]):
        d.rectangle((x+a*unit,y,x+(a+2.2)*unit,y+unit),fill=PAPER,outline=INK,width=3)
    if not done:
        panel(4.4,6.6,PAPER)
        d.line([(x+4.4*unit,y),(x+6.6*unit,y),(x+6.6*unit,y+5.9*unit),
                (x+4.4*unit,y+5.9*unit)],fill=ORANGE,width=5)
        for yy in range(round(y),round(y+5.9*unit),18):
            d.line((x+4.4*unit,yy,x+4.4*unit,min(yy+9,y+5.9*unit)),fill=ORANGE,width=4)


def guide(d, point, offset, label):
    x,y = point
    dx,dy = offset
    end = (x+dx, y+dy)
    d.line((point,end),fill=INK,width=2)
    disc(d,x,y,4,INK)
    txt(d,(end[0]+(5 if dx>0 else -5),end[1]),label,32,INK,'SemiBold',
        'lm' if dx>0 else 'rm',3)


def draw_fold(im, angle, cam, action):
    az, el = -45+60*cam, 35.264+14.736*cam
    side = (az,el)
    iso = isokp.Iso(10,side)
    scale = 8.05
    cx,cy = iso.P((5.5,2.65,.15))
    # Deja espacio para el vértice alto también a mitad de la órbita.
    lift_margin = 12*(1-cam) + 22*math.sin(math.pi*cam)
    ox,oy = 619-scale*cx, 577+lift_margin-scale*cy
    def screen(p):
        x,y = iso.P(p)
        return ox+scale*x,oy+scale*y

    svg = isokp.iso_svg(MODEL,6,theta_deg=angle,side=side,S=10,
                        ghost=action!=3,show_arrow=action==2,show_dims=action in (0,2))
    # Encadre fijo en coordenadas del modelo durante el cambio de vista.
    width,height = 1100,640
    left,top = 80,266
    vb = f'{(left-ox)/scale} {(top-oy)/scale} {width/scale} {height/scale}'
    svg = re.sub(r'viewBox="[^"]+" width="[^"]+" height="[^"]+"',
                 f'viewBox="{vb}" width="{width}" height="{height}"',svg,count=1)
    layer = Image.open(io.BytesIO(cairosvg.svg2png(bytestring=svg.encode()))).convert('RGBA')
    im.paste(layer,(left,top),layer)
    d = ImageDraw.Draw(im)
    guide(d,screen((2.9,5.45,.28)),(-47,-41),'cuello')
    if action==1:
        d.line((screen((4.4,.04,.15)),screen((4.4,5.85,.15))),fill=GREEN,width=6)
    guide(d,screen((4.4,.18,.21)),(-55,101-36*cam),'se tocan' if action==3 else 'línea del centro')
    if action in (0,2):
        th = math.radians(angle)
        underside = np.dot([-math.sin(th),0,math.cos(th)],iso.CAM)<0
        edge = isokp.moved_point(MODEL,6,(8.8,4.2),angle,bottom_face=underside)
        guide(d,screen(edge),(65+42*cam,-47),'borde derecho')


def phases(d, active):
    edges = [80,625,1238,1840]
    for i, label in enumerate(PHASES):
        x,end = edges[i],edges[i+1]-12
        color = ORANGE if i==active else MUTE
        d.line((x,940,end,940),fill=ORANGE if i==active else RULE,width=5 if i==active else 2)
        disc(d,x+22,993,22,color if i==active else STAGE)
        txt(d,(x+22,991),'abc'[i],32,'white' if i==active else color,'Bold','mm')
        txt(d,(x+60,991),label,35,color,'SemiBold' if i==active else 'Regular','lm')


def instructions(d,action):
    x = 1248
    if action == 0:
        txt(d,(x,299),'Haz esto',48,GREEN,'Bold')
        flat(d,x+72,420,58,False)
        guide(d,(x+72+2.2*58,420),(0.01,-43),'centro')
        return
    disc(d,x+24,324,24,ORANGE)
    txt(d,(x+24,322),str(action),34,'white','Bold','mm')
    txt(d,(x+63,323),'Haz esto',34,GREEN,'SemiBold','lm')
    lines = {
        1:['Mira','la solapa izquierda:','su borde ya está en la','línea del centro.'],
        2:['Lleva','el borde derecho hasta','que toque ese borde:','del punto • al aro ○.'],
        3:['Aplana y marca','el doblez con la uña.','Queda a 2,2 cm del borde.']}[action]
    txt(d,(x,400),lines[0],65,INK,'Bold')
    for i,line in enumerate(lines[1:]):
        if '○' in line:
            prefix,tail = line.split('○')
            y = 495+i*61
            baseline = y + font(46,'Regular').getbbox('H',anchor='ls')[1]*-1
            txt(d,(x,baseline),prefix,46,INK,'Regular','ls')
            pos = x+d.textlength(prefix,font=font(46,'Regular'))
            symbol = ImageFont.truetype(str(DEJAVU / 'DejaVuSans.ttf'),43)
            d.text((pos,baseline),'○',font=symbol,fill=INK,anchor='ls')
            txt(d,(pos+symbol.getlength('○'),baseline),tail,46,INK,'Regular','ls')
        else:
            txt(d,(x,495+i*61),line,46,INK,'Regular')
    # Un dibujo frontal pequeño permite comparar la isometría con el papel en la mesa.
    txt(d,(x,780),'Así queda' if action==3 else 'Empieza plano',31,MUTE,'SemiBold')
    flat(d,x+360,700,29,action==3)


def review(d,closing):
    pill(d,(80,263,1840,916),STAGE,24,RULE)
    txt(d,(132,310),'Revisa antes de seguir',61,GREEN,'Bold')
    entries = [
        ['Los dos bordes se tocan en el centro:', 'sin hueco y sin encimarse.'],
        ['Arriba se ve la franja del cuello en las dos solapas.'],
        ['Pon tu papel sobre el dibujo de al lado: lo tapa justo.',
         'Mide 4,4 cm de ancho y 5,9 cm de alto.']]
    for y,lines in zip([420,549,629],entries):
        pill(d,(136,y+2,172,y+38),'white',6,GREEN)
        for j,line in enumerate(lines):
            txt(d,(192,y+48*j),line,43)
    d.line((136,760,1265,760),fill=RULE,width=2)
    txt(d,(136,789),'¿No te quedó así? Abre el doblez y vuelve a llevar el borde',37,INK,'Medium')
    txt(d,(136,838),'al centro. Luego sigue con el paso 7.',37,INK,'Medium')
    flat(d,1373,400,80,True)
    guide(d,(1549,405),(45,-48),'se tocan')
    if closing:
        pill(d,(1346,948,1840,1026),GREEN,39)
        txt(d,(1593,984),'Muestra para aprobar',39,'white','SemiBold','mm')


def render(t):
    im = Image.new('RGB',(W,H),BG)
    d = ImageDraw.Draw(im)
    header(d)
    if t>=24:
        review(d,t>=36)
    else:
        action = 0 if t<3 else 1 if t<7 else 2 if t<19.5 else 3
        angle = 100*ease(t,7.7,11.4)+80*ease(t,16.6,19.5)
        cam = ease(t,12.5,15.6)
        pill(d,(80,256,1179,904),STAGE,24)
        draw_fold(im,angle,cam,action)
        instructions(d,action)
        phases(d,0 if t<7.7 else 1 if t<16.6 else 2)
    return im


def main():
    SALIDA.mkdir(exist_ok=True)
    args = ['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24',
            '-s','1920x1080','-r','30','-i','pipe:0','-an','-c:v','libx264',
            '-threads','4','-preset','veryfast','-crf','16','-pix_fmt','yuv420p',
            '-movflags','+faststart',str(VIDEO)]
    with subprocess.Popen(args,stdin=subprocess.PIPE) as p:
        last = None
        for n in range(FPS*SECONDS):
            t = n/FPS
            # Volver a usar los píxeles cuando la escena está en pausa.
            key = (next((a for a,b in [(0,3),(3,7),(7,7.7),(11.4,12.5),
                       (15.6,16.6),(19.5,24),(24,36),(36,38)] if a<=t<b),t))
            if key!=last:
                pixels = render(t).tobytes()
                last = key
            p.stdin.write(pixels)
        p.stdin.close()
        if p.wait():
            raise RuntimeError('Falló la codificación.')
    for sec,name in SHOTS.items():
        subprocess.run(['ffmpeg','-loglevel','error','-y','-ss',str(sec),'-i',str(VIDEO),
                        '-frames:v','1','-threads','1',str(SALIDA/(name+'.png'))],check=True)


if __name__ == '__main__':
    main()

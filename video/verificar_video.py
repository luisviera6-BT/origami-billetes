"""Verifica los segmentos y el MP4 unido; extrae un muestreo reproducible del vídeo."""
import json
import random
import struct
import subprocess

from PIL import Image, ImageDraw
from render_completo import CACHE, SALIDA, VIDEO, STEP_SECONDS


def probe(path):
    data=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams',
                    '-show_format','-of','json',str(path)]))
    s,=data['streams']
    assert (s['codec_name'],s['profile'],s['pix_fmt'],s['width'],s['height'])==(
        'h264','High','yuv420p',1920,1080)
    assert s['level']<=42 and s['avg_frame_rate']==s['r_frame_rate']=='30/1'
    return float(data['format']['duration']),int(s['nb_frames']),int(data['format']['size'])


def faststart(path):
    with path.open('rb') as f:
        while head:=f.read(8):
            size,kind=struct.unpack('>I4s',head)
            if kind in (b'moov',b'mdat'): return kind==b'moov'
            f.seek(size-8,1)
    return False


def main():
    for i in range(14):
        duration,count,_=probe(CACHE/f'{i:02}.mp4')
        expected=STEP_SECONDS if i else 4
        assert duration==expected and count==expected*30
    duration,count,size=probe(VIDEO)
    assert duration==4+13*STEP_SECONDS and count==duration*30 and faststart(VIDEO)
    print(f'{duration:.3f} s · {count} fotogramas · {size} bytes')
    rng=random.Random(13074)
    groups=[([3,4,5,6,8,10,11,12],7.5,11),([1,2,7,9,13],6,13),
            ([2,7,12,13],22,31)]
    times=[2.0]
    for steps,start,end in groups:
        for i in rng.sample(steps,3):
            times.append(round(4+(i-1)*STEP_SECONDS+rng.uniform(start,end),2))
    for batch in range(2):
        sheet=Image.new('RGB',(1440,3*435),'#ffffff')
        draw=ImageDraw.Draw(sheet)
        for j,sec in enumerate(times[5*batch:5*(batch+1)]):
            cmd=['ffmpeg','-v','error','-threads','1','-ss',str(sec),'-i',str(VIDEO),
                 '-frames:v','1','-threads','1','-f','rawvideo','-pix_fmt','rgb24','pipe:1']
            pic=Image.frombytes('RGB',(1920,1080),subprocess.check_output(cmd))
            pic.thumbnail((720,405))
            x=j%2*720
            y=j//2*435
            sheet.paste(pic,(x,y))
            draw.text((x+10,y+408),f'{sec:.2f} s',fill='black')
        sheet.save(CACHE/f'verificacion-{batch+1}.jpg',quality=93)
    print('Muestreo en segundos:',times)
    assert Image.open(SALIDA/'frame-liqui-liqui.png').size==(1920,1080)


if __name__=='__main__':
    main()

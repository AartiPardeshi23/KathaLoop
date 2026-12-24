"""OPTIONAL developer tool: regenerate original posters and narrated storyboard MP4s.
Requires Pillow, ffmpeg, ffprobe and espeak on PATH. Not needed to run the demo.
No fonts are redistributed. Set KATHALOOP_FONT_DIR when regenerating elsewhere.
"""
from __future__ import annotations
import concurrent.futures, json, math, os, random, shutil, subprocess, sys, tempfile, wave
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.content import SERIES, EPISODES
ASSETS = ROOT/'frontend/assets'
MEDIA = ROOT/'media'
FONTDIR = Path(os.getenv('KATHALOOP_FONT_DIR', '/usr/share/fonts/truetype/dejavu'))

def font(size, bold=False):
    name = 'DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf'
    try: return ImageFont.truetype(str(FONTDIR/name), size)
    except OSError: return ImageFont.load_default(size=size)

def wrapped(text, f, width, draw):
    lines, line = [], ''
    for word in text.split():
        candidate = (line+' '+word).strip()
        if draw.textlength(candidate, font=f) > width and line:
            lines.append(line); line = word
        else: line = candidate
    if line: lines.append(line)
    return lines

def art(key, w=600, h=900, title=None):
    palettes = {'voice-note':((45,21,35),(172,78,95)), 'promotion':((18,24,53),(84,110,185)),
                'flat302':((60,30,36),(238,154,108)), 'tomorrow':((29,23,54),(130,97,177)),
                'platform':((13,36,40),(58,145,130)), 'envelope':((12,30,52),(64,126,168)),
                'table':((45,28,22),(172,113,63)), 'alibi':((43,21,26),(169,69,66))}
    dark, light = palettes[key]
    im = Image.new('RGB',(w,h)); pix = im.load(); rng=random.Random(key)
    for y in range(h):
        for x in range(w):
            dist = ((x/w-.65)**2+((y/h-.31)*.8)**2)**.5
            glow = max(0,1-dist*1.6)**1.5
            noise=rng.randint(-4,4)
            pix[x,y]=tuple(max(0,min(255,int(dark[i]*(1-glow)+light[i]*glow)+noise)) for i in range(3))
    d=ImageDraw.Draw(im)
    sx=lambda x:int(x*w/600); sy=lambda y:int(y*h/900)
    def rect(box,fill,outline=None,width=1):d.rectangle((sx(box[0]),sy(box[1]),sx(box[2]),sy(box[3])),fill=fill,outline=outline,width=width)
    def line(points, fill, width=2):d.line([(sx(x),sy(y))for x,y in points], fill=fill,width=max(1,sx(width)))
    # Repeating cinematic architectural motifs, hand-authored; no stock photos.
    if key in ('voice-note','flat302','alibi'):
        rect((90,110,515,650),(26,24,31)); rect((112,131,494,650),light)
        for x in [112,238,365,492]: line([(x,132),(x,650)],(30,28,36),7)
        for y in [295,465]: line([(112,y),(492,y)],(30,28,36),6)
        for i in range(13):
            x=115+i*29; ht=rng.randint(32,150);rect((x,465-ht,x+22,465),(48,46,57))
            for yy in range(465-ht+10,450,18):rect((x+5,yy,x+8,yy+5),(155,120,118))
        # Woman in silhouette, holding a softly lit phone.
        d.ellipse((sx(282),sy(284),sx(369),sy(394)),fill=(24,22,31))
        d.polygon([(sx(x),sy(y))for x,y in [(289,367),(268,410),(237,620),(405,620),(382,413),(352,370)]],fill=(22,22,32))
        d.polygon([(sx(x),sy(y))for x,y in [(370,430),(405,473),(442,423),(450,435),(413,512),(360,482)]],fill=(22,22,32))
        rect((426,393,454,438),(26,25,35));rect((430,398,450,432),(198,173,171))
        if key=='flat302':
            d.ellipse((sx(149),sy(307),sx(222),sy(395)),fill=(35,25,32))
            d.polygon([(sx(x),sy(y))for x,y in [(156,389),(132,430),(117,625),(256,625),(239,422),(211,390)]],fill=(35,25,32))
            d.text((sx(125),sy(160)),'302',font=font(sx(44),True),fill=(250,215,186))
    elif key=='promotion':
        for i in range(8):
            x=55+i*67; top=rng.randint(90,275);rect((x,top,x+48,650),(25+i%3*7,35+i%3*5,63+i%3*7))
            for yy in range(top+20,610,32):line([(x+9,yy),(x+35,yy)],(92,116,160),3)
        line([(300,65),(300,630)],(149,164,192),4)
        d.ellipse((sx(255),sy(325),sx(333),sy(422)),fill=(16,21,35))
        d.polygon([(sx(x),sy(y))for x,y in [(261,407),(231,451),(210,670),(367,670),(348,451),(322,411)]],fill=(17,22,37))
        rect((320,518,389,570),(149,155,181))
    elif key=='tomorrow':
        d.ellipse((sx(96),sy(172),sx(506),sy(582)),outline=(181,159,204),width=sx(5))
        d.ellipse((sx(113),sy(189),sx(489),sy(565)),outline=(97,77,130),width=sx(2))
        for n in range(12):
            a=n*math.pi/6; line([(300+165*math.sin(a),377-165*math.cos(a)),(300+180*math.sin(a),377-180*math.cos(a))],(191,173,209),3)
        line([(300,377),(242,282)],(219,205,224),8);line([(300,377),(408,328)],(219,205,224),6)
        d.ellipse((sx(290),sy(367),sx(310),sy(387)),fill=(226,209,222))
        for n in range(10):
            x=rng.randint(70,540);y=rng.randint(120,630);d.ellipse((sx(x),sy(y),sx(x+3),sy(y+3)),fill=(226,209,222))
    elif key=='platform':
        for x in [60,200,340,480]: line([(x,90),(x,590)],(26,45,49),9)
        for y in [180,350,520]:line([(0,y),(600,y)],(27,54,56),7)
        d.polygon([(sx(x),sy(y))for x,y in [(65,620),(320,430),(365,430),(520,620)]],fill=(25,37,43))
        line([(112,620),(330,430)],(166,184,169),3);line([(470,620),(355,430)],(166,184,169),3)
        rect((75,161,226,230),(31,50,56));d.text((sx(94),sy(173)),'07',font=font(sx(40),True),fill=(203,216,199))
        for x in [248,350]:
            d.ellipse((sx(x),sy(330),sx(x+47),sy(391)),fill=(19,32,36));rect((x-8,388,x+57,558),(19,32,36))
    elif key=='envelope':
        d.polygon([(sx(x),sy(y))for x,y in [(93,290),(473,253),(510,520),(120,562)]],fill=(57,98,137),outline=(160,188,209))
        line([(93,290),(313,405),(473,253)],(174,193,207),3);line([(120,562),(261,389)],(120,155,181),2)
        d.ellipse((sx(280),sy(380),sx(328),sy(429)),fill=(176,74,83))
        d.text((sx(149),sy(475)),'MIDNIGHT',font=font(sx(19),True),fill=(204,219,229))
    elif key=='table':
        d.ellipse((sx(65),sy(440),sx(535),sy(610)),fill=(88,55,41),outline=(170,115,72),width=sx(3))
        d.ellipse((sx(164),sy(463),sx(426),sy(562)),fill=(205,188,156),outline=(107,85,63),width=sx(3))
        d.ellipse((sx(194),sy(477),sx(397),sy(548)),fill=(215,198,169),outline=(188,162,127),width=sx(2))
        line([(300,450),(300,313)],(229,209,177),12)
        d.ellipse((sx(290),sy(277),sx(310),sy(315)),fill=(248,209,120))
        rect((108,120,491,141),(38,30,29))
        for x in [164,300,435]:
            line([(x,141),(x,225)],(35,28,27),3);d.ellipse((sx(x-25),sy(211),sx(x+25),sy(239)),fill=(206,163,102))
    # Deep vignette / lower title safe area.
    overlay=Image.new('RGBA',(w,h)); od=ImageDraw.Draw(overlay)
    for y in range(h):
        a=int(max(0,(y/h-.48)/.52)*235);od.line((0,y,w,y),fill=(9,10,16,min(245,a)))
    im=Image.alpha_composite(im.convert('RGBA'),overlay).convert('RGB');d=ImageDraw.Draw(im)
    if title:
        f=font(sx(38),True); lines=wrapped(title.upper(),f,w-sx(78),d)
        y=h-sy(65)-len(lines)*sy(48)
        d.text((sx(40),sy(47)),'K / ORIGINAL CONCEPT',font=font(sx(13),True),fill=(229,221,220))
        for text in lines:
            d.text((sx(38),y),text,font=f,fill=(251,244,237));y+=sy(48)
        d.text((sx(40),h-sy(49)),'A LITTLE TIME. A WHOLE OTHER WORLD.',font=font(sx(9)),fill=(179,174,177))
    return im

def make_posters():
    ASSETS.mkdir(parents=True,exist_ok=True)
    for s in SERIES:
        art(s['poster'],title=s['title']).save(ASSETS/(s['poster']+'.jpg'),quality=92,optimize=True)
    # Wide hero artwork leaves the left half quiet for live HTML typography.
    hero=Image.new('RGB',(1800,940),(12,13,20));scene=art('voice-note',900,1350).crop((0,100,900,1040))
    hero.paste(scene,(900,0));d=ImageDraw.Draw(hero,'RGBA')
    for x in range(1800):
        alpha=int(255*max(0,min(1,(1250-x)/620)))
        d.line((x,0,x,940),fill=(12,13,20,alpha))
    for y in range(940):
        alpha=int(245*max(0,(y-650)/290));d.line((0,y,1800,y),fill=(12,13,20,alpha))
    hero.save(ASSETS/'hero.jpg',quality=93,optimize=True)
    (ASSETS/'logo.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="18" fill="#fa3564"/><path d="M20 16v32h8V34l14 14h11L35 30l17-14H41L28 28V16z" fill="white"/></svg>')

def vttstamp(seconds):
    ms=round(seconds*1000);return f'{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02}.{ms%1000:03}'

def build_episode(ep):
    series=next(s for s in SERIES if s['id']==ep['series_id'])
    bg=art(series['poster'],648,1152)
    with tempfile.TemporaryDirectory(prefix='katha_') as tmp:
        tmp=Path(tmp);pieces=[];cues=[];at=0
        for i,(speaker,text) in enumerate(ep['scenes']):
            wav=tmp/f'{i}.wav'
            voice='en-IN-NeerjaNeural' if speaker in ('AANYA','MEERA','RHEA','TARA') else 'en-IN-PrabhatNeural'
            mp3=tmp/f's{index}.mp3'
            subprocess.run([sys.executable,'-m','edge_tts','--voice',voice,'--text',text,'--write-media',str(mp3)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            subprocess.run(['ffmpeg','-loglevel','error','-y','-i',str(mp3),str(wav)],check=True)
            with wave.open(str(wav),'rb') as f: audio_seconds=f.getnframes()/f.getframerate()
            duration=math.ceil(max(5.7,audio_seconds+.8)*24)/24
            im=bg.copy();d=ImageDraw.Draw(im,'RGBA')
            d.rounded_rectangle((28,31,620,97),radius=16,fill=(12,13,20,200))
            d.text((47,46),f'KATHALOOP  /  EPISODE {ep["number"]:02}',font=font(19,True),fill=(244,233,227))
            d.text((40,126),ep['title'].upper(),font=font(29,True),fill=(255,241,232))
            d.rounded_rectangle((28,680,620,1030),radius=23,fill=(12,13,20,235),outline=(121,84,103,150),width=1)
            d.text((51,706),speaker,font=font(17,True),fill=(255,144,169))
            lines=wrapped(text,font(29),542,d)
            for j,line in enumerate(lines):d.text((51,751+j*43),line,font=font(29),fill=(250,243,237))
            d.text((40,1066),'ORIGINAL ANIMATED STORYBOARD  /  SYNTHETIC NARRATION',font=font(12),fill=(180,173,181))
            for j in range(len(ep['scenes'])):
                x=40+j*(568/len(ep['scenes']));d.rounded_rectangle((int(x),1100,int(x+568/len(ep['scenes'])-7),1104),radius=2,fill=(250,71,113) if j<=i else (88,71,87))
            frame=tmp/f'{i}.png';im.convert('RGB').save(frame)
            out=tmp/f'{i}.mp4'
            vf=f"scale=432:768,zoompan=z='min(zoom+0.00018,1.022)':d=1:x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':s=432x768:fps=24,fade=t=in:st=0:d=0.18,fade=t=out:st={duration-.2}:d=0.2"
            subprocess.run(['ffmpeg','-loglevel','error','-y','-loop','1','-i',str(frame),'-i',str(wav),'-vf',vf,'-af','apad','-t',str(duration),'-c:v','libx264','-preset','veryfast','-threads','2','-crf','26','-pix_fmt','yuv420p','-c:a','aac','-b:a','72k','-ar','44100',str(out)],check=True)
            pieces.append(out);cues.append((at,at+duration-.2,f'{speaker}: {text}'));at+=duration
        playlist=tmp/'concat.txt';playlist.write_text('\n'.join("file '"+str(p)+"'"for p in pieces))
        dest=MEDIA/(ep['id']+'.mp4')
        subprocess.run(['ffmpeg','-loglevel','error','-y','-f','concat','-safe','0','-i',str(playlist),'-c','copy','-movflags','+faststart',str(dest)],check=True)
        info=json.loads(subprocess.check_output(['ffprobe','-v','quiet','-show_format','-of','json',str(dest)]))
        duration=float(info['format']['duration'])
        caption='WEBVTT\n\n'+'\n\n'.join(f'{i+1}\n{vttstamp(a)} --> {vttstamp(b)}\n{text}'for i,(a,b,text)in enumerate(cues))+'\n'
        (MEDIA/'captions'/(ep['id']+'.vtt')).write_text(caption,encoding='utf-8')
        print(f'Built {ep["id"]}: {duration:.1f}s / {dest.stat().st_size/1e6:.2f} MB',flush=True)
        return ep['id'],round(duration,3)

if __name__=='__main__':
    make_posters()
    if '--posters-only' not in sys.argv:
        for tool in ('ffmpeg','ffprobe'):
            if not shutil.which(tool):raise SystemExit(f'Missing optional build tool: {tool}')
        (MEDIA/'captions').mkdir(parents=True,exist_ok=True)
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
            lengths=dict(ex.map(build_episode,EPISODES))
        (MEDIA/'manifest.json').write_text(json.dumps(lengths,indent=2))
        print('Media complete.',flush=True)

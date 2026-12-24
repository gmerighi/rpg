# corta um laço exato (compassos inteiros), com a emenda cruzada, volume igualado e 0,25 s de sobra em cada ponta
import subprocess,sys,numpy as np
SR=44100
def ler(f): return np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',f,'-vn','-ac','2','-ar',str(SR),'-f','f32le','-'],capture_output=True).stdout,'f4').reshape(-1,2)
def fazer(f,ini,dur,sai,lufs):
    x=ler(f);a=int(ini*SR);n=int(round(dur*SR));c=int(.03*SR);y=x[a:a+n].copy();r=np.linspace(0,1,c)[:,None]
    y[-c:]=y[-c:]*np.cos(r*np.pi/2)+x[a-c:a]*np.sin(r*np.pi/2)
    s=int(.25*SR);y=np.concatenate([y[-s:],y,y[:s]])
    med=subprocess.run(['ffmpeg','-hide_banner','-f','f32le','-ac','2','-ar',str(SR),'-i','-','-af','ebur128=framelog=quiet','-f','null','-'],input=y.tobytes(),capture_output=True).stderr.decode()
    i=float(med.split('I:')[1].split('LUFS')[0]);y=y*10**((lufs-i)/20)
    subprocess.run(['ffmpeg','-v','error','-y','-f','f32le','-ac','2','-ar',str(SR),'-i','-','-b:a','112k','-map_metadata','-1',sai],input=y.astype('f4').tobytes(),check=True)
    # confere: a emenda não pode saltar mais que o resto da música
    d=ler(sai);p=int(.25*SR);laco=d[p:p+n];salto=np.abs(laco[0]-laco[-1]).max();print(sai.split('/')[-1],'dur',len(d)/SR,'salto',round(float(salto),3),'p99,9 normal',round(float(np.quantile(np.abs(np.diff(laco[:,0])),.999)),3),'de',i)
R='/Volumes/HD EXTERNO/Projetos/rpg/'
if len(sys.argv)<2: # com argumento, só refaz vitória e derrota
    fazer(R+'trilha/luta/luta-bigorna.wav',18.46,24*240/130,R+'jogo/som/luta.mp3',-18.5)
    fazer(R+'trilha/chefe/chefe-salao-verde.wav',5.6+.085,76.8,R+'jogo/som/chefe.mp3',-17.5)
    # música por região: 24 compassos a 80 (floresta), 20 e 16 compassos a 70 (ruínas, à espera do mapa abrir)
    for i,ini in enumerate((2.0,5.6,5.64),1): fazer(R+f'trilha/regioes/floresta/{i}.wav',ini,72,R+f'jogo/som/floresta-{i}.mp3',-18.5)
    for i,(ini,c) in enumerate(((5.08,20),(26.72,16),(20.76,16)),1): fazer(R+f'trilha/regioes/ruinas/{i}.wav',ini,c*240/70,R+f'trilha/regioes/ruinas-{i}.mp3',-18.5)

# Vitória e derrota: tocam do começo e repetem inteiras. O fim apaga em 1 s e a volta entra no ataque da abertura.
def inteira(f,dur,sai,lufs):
    x=ler(f);a=int(np.argmax(np.abs(x).max(1)>.02));n=int(dur*SR);y=x[a:a+n].copy();y[-SR:]*=np.linspace(1,0,SR)[:,None]**1.5
    s=int(.25*SR);y=np.concatenate([np.zeros((s,2),'f4'),y,y[:s]])
    med=subprocess.run(['ffmpeg','-hide_banner','-f','f32le','-ac','2','-ar',str(SR),'-i','-','-af','ebur128=framelog=quiet','-f','null','-'],input=y.astype('f4').tobytes(),capture_output=True).stderr.decode()
    y=y*10**((lufs-float(med.split('I:')[1].split('LUFS')[0]))/20)
    subprocess.run(['ffmpeg','-v','error','-y','-f','f32le','-ac','2','-ar',str(SR),'-i','-','-b:a','112k','-map_metadata','-1',sai],input=y.astype('f4').tobytes(),check=True)
    print(sai.split('/')[-1],'começa em',round(a/SR,2),'dur',round(len(ler(sai))/SR,2),'pico',round(float(np.abs(y).max()),2))
for i in (1,2,3):
    inteira(R+f'trilha/vitoria/{i}.wav',28.8,R+f'jogo/som/vitoria-{i}.mp3',-18.5)
    inteira(R+f'trilha/derrota/{i}.wav',28,R+f'jogo/som/derrota-{i}.mp3',-19.5)

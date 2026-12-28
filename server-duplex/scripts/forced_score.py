# How much of the forced sentence Whisper hears: word error rate and the 5 facts
import sys,glob,os,re,numpy as np
from faster_whisper import WhisperModel
REF={"cup":("Argentina won the 2022 World Cup They beat France on penalties in Qatar","argentina 2022 france penalties qatar"),
"rain":("It is 18 degrees in Madrid now with light rain until 7 tonight","18 madrid rain 7 tonight"),
"museum":("The new museum opens on Tuesday the 14 and entry is free for students","museum tuesday 14 free students")}
num={"eighteen":"18","seven":"7","fourteenth":"14","14th":"14","penalty":"penalties"}
def norm(t): return [num.get(w,w) for w in re.sub(r"[^a-z0-9 ]"," ",t.lower().replace("twenty twenty-two","2022")).split()]
def wer(h,R):
    d=[0]*(len(h)+1)
    for i,r in enumerate(R,1):
        p,d=d,[i]+[0]*len(h)
        for j,w in enumerate(h,1): d[j]=min(p[j]+1,d[j-1]+1,p[j-1]+(r!=w))
    return min(d)/len(R)
import collections; T=collections.defaultdict(list)
m=WhisperModel("small.en",device="cpu",compute_type="int8",cpu_threads=8)
for f in sorted(glob.glob(sys.argv[1]+"/*.eimy.f32")):
    name=os.path.basename(f)[:-9]; how,what,seed=name.split("-"); R,F=REF[what]; R=norm(R); F=F.split()
    on=[int(l.split("\t")[0])/12.5 for l in open(f.replace(".eimy.f32",".tsv")) if l.split("\t")[5]=="true"]
    x=np.fromfile(f,dtype="<f4")[int((on[0]-.1)*24000):int((on[-1]+1.2)*24000)]
    n=int(len(x)*2/3); y=np.interp(np.linspace(0,len(x)-1,n),np.arange(len(x)),x).astype("float32")
    t=" ".join(s.text.strip() for s in m.transcribe(y,language="en",beam_size=5,condition_on_previous_text=False)[0]); h=norm(t)
    facts=sum(w in h for w in F); T[how].append((wer(h,R),facts))
    print(f"{name:16} WER {wer(h,R):4.0%} facts {facts}/5 | {t}")
for k,v in T.items(): print(f"== {k}: mean WER {np.mean([a for a,_ in v]):.0%}, all facts right in {sum(b==5 for _,b in v)}/{len(v)}")

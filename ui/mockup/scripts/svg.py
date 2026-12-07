import json, itertools, math, sys
d=json.load(open('net.json')); P=d['P']; plants=d['plants']; E=[tuple(e) for e in d['E']]; deg=d['deg']
def crossings(po, pl):
    pi={p:i for i,p in enumerate(po)}; qi={q:i for i,q in enumerate(pl)}
    es=[(pi[a],qi[b]) for a,b in E]; return sum(1 for (a,b),(c,e) in itertools.combinations(es,2) if (a-c)*(b-e)<0)
best=None
for po in ([tuple(P)] if len(P)>6 else itertools.permutations(P)):
    pi={p:i for i,p in enumerate(po)}
    bc={q:sum(pi[a] for a,b in E if b==q)/sum(1 for a,b in E if b==q) for q in plants}
    pl=sorted(plants,key=lambda q:(bc[q],-deg[q],q)); c=crossings(po,pl)
    if best is None or c<best[0]: best=(c,po,pl)
_,PO,PL=best; PO=list(PO)
W,H=700,780; XP,XQ=210,480
ys_q={q:24+i*(H-48)/(len(PL)-1) for i,q in enumerate(PL)}
ys_p={}
for p in PO:  # pollinator at mean of its plants
    ys_p[p]=sum(ys_q[b] for a,b in E if a==p)/deg[p]
# spread pollinators min gap 70
order=sorted(PO,key=lambda p:ys_p[p])
for i,p in enumerate(order): ys_p[p]=70+i*(H-140)/(len(order)-1)
def r(v): return 7+2.6*math.sqrt(deg[v]) if v in P else 4.5+1.6*math.sqrt(deg[v])
def build(sug=(),prot=(),rem=(),lost=(),hi=(),size=None):
    gone=set(rem)|set(lost); out=[f'<svg viewBox="0 0 {W} {H}" width="100%" role="img" aria-label="Bipartite network: pollinators left, plants right" style="display:block;max-height:780px"><defs><radialGradient id="gP" cx="0.32" cy="0.28" r="0.75"><stop offset="0" stop-color="#FFFFFF"></stop><stop offset="0.18" stop-color="#A9BFCF"></stop><stop offset="0.6" stop-color="#3E5C74"></stop><stop offset="1" stop-color="#172C3D"></stop></radialGradient><radialGradient id="gQ" cx="0.32" cy="0.28" r="0.75"><stop offset="0" stop-color="#FFFFFF"></stop><stop offset="0.35" stop-color="#F1F6F9"></stop><stop offset="0.75" stop-color="#C3D4E0"></stop><stop offset="1" stop-color="#8EA7BA"></stop></radialGradient></defs>']
    for a,b in E:
        cls='el' if (a in gone or b in gone) else ('eh' if (a in hi or b in hi) else 'e')
        out.append(f'<line class="{cls}" x1="{XP}" y1="{ys_p[a]:.1f}" x2="{XQ}" y2="{ys_q[b]:.1f}"></line>')
    for v in PO+PL:
        x=XP if v in P else XQ; y=ys_p[v] if v in P else ys_q[v]; rr=(size[v] if size else r(v))
        base='pn' if v in P else 'pl'
        if v in rem:
            out.append(f'<circle class="rem" cx="{x}" cy="{y:.1f}" r="{rr:.1f}"></circle>')
            k=rr*0.55; out.append(f'<path class="xm" d="M{x-k:.1f} {y-k:.1f}L{x+k:.1f} {y+k:.1f}M{x+k:.1f} {y-k:.1f}L{x-k:.1f} {y+k:.1f}"></path>')
        elif v in lost: out.append(f'<circle class="dead" cx="{x}" cy="{y:.1f}" r="{rr:.1f}"></circle>')
        else: out.append(f'<circle class="{base}" cx="{x}" cy="{y:.1f}" r="{rr:.1f}"></circle>')
        if v in prot: out.append(f'<circle class="prot" cx="{x}" cy="{y:.1f}" r="{rr+5:.1f}"></circle>')
        if v in sug: out.append(f'<circle class="sug" cx="{x}" cy="{y:.1f}" r="{rr+6:.1f}"></circle>')
        tcls='t tm' if v in gone else ('t tb' if (v in sug or v in prot) else 't')
        if v in P: out.append(f'<text class="{tcls}" x="{x-rr-10:.1f}" y="{y+4.5:.1f}" text-anchor="end">{v}</text>')
        else: out.append(f'<text class="{tcls}" x="{x+rr+8:.1f}" y="{y+4.5:.1f}">{v}</text>')
    out.append('</svg>'); return ''.join(out)
C="Cynanthus latirostris"; excl=[q for q in plants if sum(1 for a,b in E if b==q)==1 and (C,q) in E]
open('game.svg','w').write(build(sug=[C],hi=[C]))
open('result.svg','w').write(build(prot=[C],rem=["Amazilia rutila"],lost=["Tillandsia dasyliriifolia","Malvaviscus arboreus","Calliandra houstoniana"],hi=[C]))
import random; random.seed(3)
size={v:(9+random.random()*14 if v in P else 5+random.random()*8) for v in P+plants}
size["Amazilia rutila"]=22; size["Caesalpinia pulcherrima"]=13
open('explore.svg','w').write(build(sug=["Caesalpinia pulcherrima"],size=size))
print(max(ys_p.values()),min(ys_p.values()),best[0], PO, len(open('game.svg').read()), len(open('result.svg').read()), excl)

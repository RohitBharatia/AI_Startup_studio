import itertools, json, random
L = {
 "Amazilia rutila": ["Caesalpinia pulcherrima","Ipomoea bracteata","Hamelia versicolor","Combretum farinosum","Ceiba aesculifolia","Opuntia excelsa","Ipomoea wolcottiana","Psittacanthus calyculatus","Erythrina lanata","Vitex mollis","Tillandsia dasyliriifolia","Malvaviscus arboreus","Calliandra houstoniana","Russelia equisetiformis"],
 "Cynanthus latirostris": ["Caesalpinia pulcherrima","Hamelia versicolor","Justicia mexicana","Nopalea karwinskiana","Cordia seleriana","Tabebuia donnell-smithii","Ipomoea quamoclit","Mirabilis sp."],
 "Chlorostilbon canivetii": ["Ipomoea bracteata","Combretum farinosum","Ceiba aesculifolia","Opuntia excelsa","Psittacanthus calyculatus","Croton suberosus","Pithecellobium mangense"],
 "Heliomaster constantii": ["Caesalpinia pulcherrima","Erythrina lanata","Vitex mollis","Tillandsia paucifolia","Tillandsia barthlottii","Agave salmiana"],
 "Archilochus colubris": ["Hamelia versicolor","Ipomoea wolcottiana","Ceiba aesculifolia","Salvia elegans","Russelia equisetiformis"],
 "Eugenes fulgens": ["Salvia elegans","Salvia mexicana","Fuchsia microphylla","Penstemon roseus","Castilleja tenuiflora","Agave salmiana","Lobelia laxiflora"],
 "Lampornis clemenciae": ["Salvia mexicana","Lobelia laxiflora","Bouvardia ternifolia","Cuphea aequipetala","Castilleja tenuiflora"],
 "Selasphorus platycercus": ["Bouvardia ternifolia","Cuphea aequipetala","Anisacanthus quadrifidus","Lonicera pilosa","Penstemon roseus","Salvia elegans"],
}
P=list(L); E=[(a,b) for a in P for b in L[a]]; nbr={}
for a,b in E: nbr.setdefault(a,[]).append(b); nbr.setdefault(b,[]).append(a)
V=list(nbr); Q=[v for v in V if v not in L]
print(len(P),len(Q),len(V),len(E))
def cas(rem,prot):
    al=set(V)-set(rem)
    while True:
        d={v for v in al if v not in prot and not any(u in al for u in nbr[v])}
        if not d: return al
        al-=d
byDeg=sorted(V,key=lambda v:-len(nbr[v]))
def att(prot):
    best=None
    for c in byDeg:
        if c in prot: continue
        n=len(cas([c],prot))
        if best is None or n<best[1]: best=(c,n)
    return best
W={v:att([v]) for v in V}
for v in sorted(V,key=lambda v:-W[v][1])[:8]: print(v,W[v], len(nbr[v]), sum(1 for q in Q if nbr[q]==[v]))
print('none',att([]),'rand',sum(W[v][1] for v in V)/len(V))
print('HD',byDeg[0],W[byDeg[0]])

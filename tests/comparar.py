import json, sys
a = json.load(open(sys.argv[1])); b = json.load(open(sys.argv[2]))
dif = 0
for k, va in a["documentos"].items():
    vb = b["documentos"].get(k)
    if vb is None:
        print("FALTA", k); dif += 1; continue
    for campo in ("modos", "hallazgos", "texto_salida", "paginas_salida", "residuo"):
        if va[campo] != vb[campo]:
            dif += 1
            if campo == "hallazgos":
                sa = {tuple(x) for x in va[campo]}; sb = {tuple(x) for x in vb[campo]}
                print(f"{k}: hallazgos  solo antes={sorted(sa-sb)}  solo ahora={sorted(sb-sa)}")
            elif campo == "texto_salida":
                ta, tb = va[campo] or "", vb[campo] or ""
                i = next((n for n in range(min(len(ta), len(tb))) if ta[n] != tb[n]), min(len(ta), len(tb)))
                print(f"{k}: texto_salida difiere en pos {i}: antes={ta[i-30:i+40]!r} ahora={tb[i-30:i+40]!r}")
            else:
                print(f"{k}: {campo} antes={va[campo]} ahora={vb[campo]}")
print("IDÉNTICO" if dif == 0 else f"{dif} diferencias")

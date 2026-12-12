#!/usr/bin/env python3
"""Varre o cofre Obsidian LOGISTICA-FISCAL e gera dados.js para o dashboard.

Uso: python3 -I gerar_dados.py [caminho_do_cofre]
"""
import json
import re
import sys
from datetime import date
from pathlib import Path

COFRE = Path(sys.argv[1] if len(sys.argv) > 1 else "/home/gamba/OBSIDIAN/obsidian/LOGISTICA-FISCAL")
SAIDA = Path(__file__).resolve().parent / "dados.js"

WIKI = re.compile(r"\[\[([^\]\|#]+)(?:#[^\]\|]*)?(?:\|[^\]]*)?\]\]")
FM = re.compile(r"\A---\n(.*?)\n---\n?", re.S)


def parse_frontmatter(txt):
    m = FM.match(txt)
    if not m:
        return {}, txt
    fm, key, lst = {}, None, None
    for line in m.group(1).split("\n"):
        if re.match(r"^\s+-\s", line) and key is not None:
            fm.setdefault(key, [])
            if not isinstance(fm[key], list):
                fm[key] = []
            fm[key].append(line.split("-", 1)[1].strip().strip('"'))
            continue
        kv = re.match(r"^([\w\-]+):\s*(.*)$", line)
        if kv:
            key, val = kv.group(1), kv.group(2).strip()
            if val == "[]":
                fm[key] = []
            elif val == "":
                fm[key] = []
            else:
                fm[key] = val.strip('"')
    return fm, txt[m.end():]


def tem_secao(corpo, nome):
    return re.search(r"^#{1,4}\s.*" + re.escape(nome), corpo, re.I | re.M) is not None


def main():
    arquivos = sorted(p for p in COFRE.rglob("*.md") if ".obsidian" not in p.parts)
    notas, idx = [], {}
    for p in arquivos:
        rel = p.relative_to(COFRE).as_posix()
        txt = p.read_text(encoding="utf-8")
        fm, corpo = parse_frontmatter(txt)
        partes = rel.split("/")
        pasta = partes[0]
        sub = partes[1] if len(partes) > 2 else ""
        tags = fm.get("tags", []) if isinstance(fm.get("tags"), list) else []
        tipo = next((t.split("/", 1)[1] for t in tags if t.startswith("tipo/")), "outro")
        trilha = next((t.split("/", 1)[1] for t in tags if t.startswith("trilha/")), "")
        tributos = [t.split("/", 1)[1] for t in tags if t.startswith("tributo/")]
        docs = [t.split("/", 1)[1] for t in tags if t.startswith("documento/")]
        tempo = re.search(r"\d+", str(fm.get("tempo_leitura", "")))
        palavras = len(re.findall(r"\w+", corpo))
        fontes = fm.get("fontes", [])
        n = {
            "id": len(notas),
            "caminho": rel,
            "pasta": pasta,
            "modulo_pasta": sub,
            "titulo": fm.get("title") or p.stem,
            "arquivo": p.stem,
            "tipo": tipo,
            "trilha": trilha,
            "ordem": fm.get("ordem", ""),
            "nivel": fm.get("nivel", ""),
            "status": fm.get("status", ""),
            "tempo": int(tempo.group()) if tempo else 0,
            "tags": tags,
            "tributos": tributos,
            "documentos": docs,
            "palavras": palavras,
            "fontes": len(fontes) if isinstance(fontes, list) else 0,
            "atualizado": str(fm.get("atualizado", "")),
            "teste": tem_secao(corpo, "Teste rápido"),
            "sistema": tem_secao(corpo, "Do papel ao sistema"),
            "mermaid": "```mermaid" in corpo,
            "callouts": len(re.findall(r"^> \[!", corpo, re.M)),
            "saida": [],
            "quebrados": [],
            "entrada": 0,
        }
        if pasta == "90 - Modelos":
            n["modelo"] = True
        n["_alvos"] = [m.group(1).strip() for m in WIKI.finditer(txt)]
        aliases = fm.get("aliases", []) if isinstance(fm.get("aliases"), list) else []
        for k in {p.stem.lower(), rel[:-3].lower(), str(n["titulo"]).lower(), *[a.lower() for a in aliases]}:
            idx.setdefault(k, n["id"])
        notas.append(n)

    arestas = set()
    for n in notas:
        for a in n.pop("_alvos"):
            k = a.lower()
            if k.endswith(".md"):
                k = k[:-3]
            alvo = idx.get(k) if k in idx else idx.get(k.split("/")[-1])
            if alvo is None:
                if n.get("modelo"):
                    continue
                if not re.search(r"\.(png|jpg|pdf|canvas|base)$", k):
                    n["quebrados"].append(a)
            elif alvo != n["id"]:
                arestas.add((n["id"], alvo))
    for s, t in arestas:
        notas[s]["saida"].append(t)
        notas[t]["entrada"] += 1

    out = {
        "gerado": date.today().isoformat(),
        "cofre": COFRE.name,
        "notas": notas,
        "arestas": sorted(arestas),
    }
    SAIDA.write_text("const COFRE = " + json.dumps(out, ensure_ascii=False) + ";\n", encoding="utf-8")
    por_tipo = {}
    for n in notas:
        por_tipo[n["tipo"]] = por_tipo.get(n["tipo"], 0) + 1
    print(f"{len(notas)} notas, {len(arestas)} links -> {SAIDA}")
    print(por_tipo)
    print("quebrados:", sum(len(n["quebrados"]) for n in notas), "| órfãs:",
          sum(1 for n in notas if n["entrada"] == 0 and not n["saida"]))


main()

"""One recursive filesystem deck library. Deck IDs survive folder moves."""
import json
import logging
import os
from pathlib import Path

DECK_ROOT=Path(os.environ.get("YUGIOH_DECKS_DIR",str(Path(__file__).resolve().parent.parent/"decks")))
KINDS={"kaiba","yugi","imported","wc2004"}

def is_anime_deck(entry):
    return entry.get("kind") == "imported" and entry.get("anime_deck") is True

def read_entries(root=None, *, paths=None):
    root=Path(root) if root is not None else DECK_ROOT
    entries={}
    for path in sorted(root.rglob("*.json"),key=lambda p:p.as_posix().casefold()):
        try:
            if not path.is_file() or path.is_symlink():continue
            entry=json.loads(path.read_text(encoding="utf-8-sig"))
            if not isinstance(entry,dict):raise ValueError("Expected a deck object")
            key=entry["id"]
            kind=entry.get("kind","imported")
            if not isinstance(key,str) or not key or kind not in KINDS:raise ValueError("Invalid deck ID or kind")
            if kind=="imported" and not key.startswith("ydke_"):raise ValueError("Invalid imported deck ID")
            if kind!="imported" and not key.startswith(kind+"_"):raise ValueError("Invalid built-in deck ID")
            if not isinstance(entry["name"],str) or not entry["name"].strip():raise ValueError("Invalid deck name")
            for section in ("main","extra","side"):
                cards=entry.get(section,[])
                if not isinstance(cards,list) or any(type(c)!=int or c<=0 for c in cards):
                    raise ValueError(f"Invalid {section} card IDs")
                entry[section]=cards
            if not 0<=len(entry["main"])<=60 or len(entry["extra"])>15 or len(entry["side"])>15:
            if not (6 if is_anime_deck(entry) else 40)<=len(entry["main"])<=60 or len(entry["extra"])>15 or len(entry["side"])>15:
                raise ValueError("Invalid deck size")
            if key in entries:
                logging.warning("Duplicate deck ID %s in %s; keeping first file",key,path)
                continue
            entry["kind"]=kind
            entry["folder"]=list(path.relative_to(root).parent.parts)
            entries[key]=entry
            if paths is not None:
                paths[key]=path
        except (OSError,ValueError,TypeError,KeyError) as error:
            logging.warning("Skipping deck file %s: %s",path,error)
    return entries

def builtin_decks(kind,entries=None):
    if entries is None:entries=read_entries()
    return {key:(entry["name"],entry.get("description",""),tuple(entry["main"]),tuple(entry["extra"]))
            for key,entry in entries.items() if entry["kind"]==kind}

def save_entry(path,entry):
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_suffix(".json.tmp")
    temp.write_text(json.dumps({k:v for k,v in entry.items() if k!="folder"},ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    temp.replace(path)

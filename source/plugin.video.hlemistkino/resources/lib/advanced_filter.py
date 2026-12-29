"""Small, TV-friendly draft editor. Only established, bounded filter values."""
import json
import re
from .cache_io import atomic_json

CATALOG_SORT = [("popular","Nejpopulárnější"),("rating","Nejlépe hodnocené"),("newest","Nejnovější")]
FILE_SORT = [("recommended","Doporučené"),("resolution","Nejvyšší rozlišení"),("audio","Nejlepší zvuk"),("smallest","Nejmenší soubor"),("largest","Největší soubor")]
QUALITY = [("4K","4K"),("1080p","1080p"),("720p","720p"),("SD","SD")]
LANG = [("czsk","CZ/SK zvuk či titulky"),("dub","Dabing CZ/SK"),("sub","Titulky CZ/SK")]
ANY = ("","Vše")
FIELDS = ("fq","fl","fy","fhdr","fdv","fatmos","fcodec","fsize","fbitrate","sort")
STATIC = {
    "fhdr": [ANY,("yes","Označené HDR / DV"),("no","Bez označení HDR / DV")],
    "fdv": [ANY,("yes","Označené Dolby Vision"),("no","Bez označení Dolby Vision")],
    "fatmos": [ANY,("yes","Označené Dolby Atmos"),("no","Bez označení Dolby Atmos")],
    "fcodec": [ANY,("HEVC / H.265","HEVC / H.265"),("AVC / H.264","AVC / H.264"),("AV1","AV1"),("XviD / DivX","XviD / DivX")],
    "fsize": [ANY,("max2","Do 2 GB"),("max5","Do 5 GB"),("max10","Do 10 GB"),("min5","Od 5 GB"),("min10","Od 10 GB"),("min20","Od 20 GB")],
    "fbitrate": [ANY,("max5","Do 5 Mb/s"),("max10","Do 10 Mb/s"),("max20","Do 20 Mb/s"),("min10","Od 10 Mb/s"),("min20","Od 20 Mb/s")],
}
TECH_LABELS = {"fhdr":"HDR (odhad)","fdv":"Dolby Vision (odhad)","fatmos":"Dolby Atmos (odhad)","fcodec":"Video kodek (odhad)","fsize":"Velikost souboru","fbitrate":"Datový tok (odhad)"}

def _year(v):
    return v if isinstance(v,str) and re.fullmatch(r"(?:18|19|20)[0-9]{2}",v) else ""

def _field(key,label,choices):
    return (key,label,choices)

def file_fields(items, current, saved=None):
    saved=saved if isinstance(saved,dict) else {}
    # Dynamic values are bounded to the known vocabulary, not arbitrary filenames.
    available_q = {r.get("quality") for r in items if isinstance(r.get("quality"),str)}
    available_lang = {k for r in items if isinstance(r.get("classes"),list) for k in r["classes"] if isinstance(k,str)}
    years = sorted({_year(r.get("year")) for r in items if _year(r.get("year"))},reverse=True)
    for candidate in (current.get("fy"),saved.get("fy")):
        if _year(candidate) and candidate not in years:
            years.insert(0,candidate)
    def dynamic(opts,avail,current_value,saved_value):
        return [ANY]+[(k,v) for k,v in opts if k in avail or k==current_value or k==saved_value]
    return [
        _field("fq","Kvalita",dynamic(QUALITY,available_q,current.get("fq"),saved.get("fq"))),
        _field("fl","Jazyk",dynamic(LANG,available_lang,current.get("fl"),saved.get("fl"))),
        _field("fy","Rok v názvu souboru",[ANY]+[(y,y) for y in years]),
        *[_field(k,TECH_LABELS[k],opts) for k,opts in STATIC.items()],
        _field("sort","Seřadit podle",FILE_SORT),
    ]

def catalog_fields(genres):
    return [_field("genre","Žánr",[ANY]+[(g,g) for g in genres]),
            _field("year","Rok vydání",None),
            _field("sort","Seřadit podle",CATALOG_SORT)]

def normalize(values, fields):
    values=values if isinstance(values,dict) else {}
    result={}
    for key,_,choices in fields:
        val=values.get(key)
        if choices is None:
            result[key]=_year(val)
        else:
            result[key]=val if isinstance(val,str) and val in {k for k,_ in choices} else choices[0][0]
    return result

def read_preset(path):
    if not path:
        return {}
    try:
        with open(path,encoding="utf-8") as f:
            raw=f.read(4097)
        if len(raw)>4096:
            return {}
        data=json.loads(raw)
        return data if isinstance(data,dict) else {}
    except (OSError,ValueError,TypeError,RecursionError):
        return {}

def edit(dialog, fields, current, title, preset_path=None):
    """Edit a temporary draft; no route change until Použít filtr."""
    draft=normalize(current,fields)
    selected=0
    commands=["Použít filtr","Reset","Zrušit"]
    if preset_path:
        commands[2:2]=["Uložit filtr","Načíst uložený filtr"]
    while True:
        labels=[]
        for key,label,choices in fields:
            value=draft[key]
            display=next((v for k,v in choices if k==value),"Vše") if choices is not None else (value or "Vše")
            labels.append(label+": "+display)
        options=labels+commands
        idx=dialog.select(title,options,preselect=selected)
        if not isinstance(idx,int) or idx<0 or idx>=len(options):
            return None
        selected=idx
        if idx<len(fields):
            key,label,choices=fields[idx]
            if choices is None:
                entry=dialog.numeric(0,"Rok (prázdný = bez omezení)",draft[key])
                if isinstance(entry,str):
                    draft[key]=_year(entry)
                continue
            current_idx=next((i for i,(k,_) in enumerate(choices) if k==draft[key]),0)
            choice=dialog.select(label,[v for _,v in choices],preselect=current_idx)
            if isinstance(choice,int) and 0<=choice<len(choices):
                draft[key]=choices[choice][0]
            continue
        command=commands[idx-len(fields)]
        if command=="Použít filtr":
            return draft
        if command=="Reset":
            draft=normalize({},fields)
        elif command=="Zrušit":
            return None
        elif command=="Uložit filtr":
            try:
                atomic_json(preset_path,draft)
                dialog.notification("Pokročilý filtr","Předvolba uložena.")
            except (OSError,ValueError,TypeError):
                dialog.notification("Pokročilý filtr","Předvolbu se nepodařilo uložit.")
        elif command=="Načíst uložený filtr":
            saved=read_preset(preset_path)
            if saved:
                draft=normalize(saved,fields)
            else:
                dialog.notification("Pokročilý filtr","Žádná uložená předvolba.")

def tech_description(values):
    return [label for k,opts in STATIC.items() for val,label in opts if val and values.get(k)==val]

def _number_limit(value,token,unit):
    if not token:
        return True
    if not value or not isinstance(token,str) or not re.fullmatch(r"(?:min|max)[0-9]{1,2}",token):
        return False
    cutoff=int(token[3:])*unit
    return value<=cutoff if token.startswith("max") else value>=cutoff

def matches_technical(item, params):
    meta=item.get("release_meta")
    meta=meta if isinstance(meta,dict) else {}
    for key,evidence in (("fhdr",bool(meta.get("hdr"))),
                         ("fdv",meta.get("hdr")=="Dolby Vision"),
                         ("fatmos",meta.get("audio_feature")=="Dolby Atmos")):
        val=params.get(key)
        if val=="yes" and not evidence or val=="no" and evidence:
            return False
    if params.get("fcodec") and meta.get("video_codec")!=params["fcodec"]:
        return False
    if params.get("fsize") or params.get("fbitrate"):
        from .providers import size_bytes, duration_seconds
        try:
            size=size_bytes(item.get("size"))
            length=duration_seconds(item.get("duration"))
            bitrate=size*8/length if size>0 and length>0 else 0
        except (ValueError,TypeError,OverflowError,ZeroDivisionError):
            size=bitrate=0
        if not _number_limit(size,params.get("fsize"),10**9):
            return False
        if not _number_limit(bitrate,params.get("fbitrate"),10**6):
            return False
    return True

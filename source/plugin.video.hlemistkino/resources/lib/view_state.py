"""One lazy snapshot per directory and active viewer."""
from .playback import content_identity


def source(row):
    value = row.get("src") or row.get("url")
    return value.split("|",1)[0].strip() if isinstance(value,str) else ""


class Snapshot:
    def __init__(self, completed, progress):
        self.by_id = {}
        self.files = {}
        self.shows = {}
        for rows, done in ((completed,True),(progress,False)):
            for row in rows:
                if not isinstance(row,dict):
                    continue
                try:
                    identity = content_identity(row)
                    if done:
                        state = (True,100)
                    else:
                        pos,total = float(row.get("position",0)),float(row.get("total",0))
                        if pos <= 5 or total <= 0:
                            continue
                        state = (False,max(0,min(99,int(100*pos/total))))
                except (TypeError,ValueError,OverflowError):
                    continue
                if identity:
                    self.by_id[identity] = max(state,self.by_id.get(identity,state))
                src = source(row)
                if src:
                    records = self.files.setdefault(src,{})
                    records[identity] = max(state,records.get(identity,state))
        for key,state in self.by_id.items():
            if key[0]=="series":
                counts = self.shows.setdefault(key[1],[0,0])
                counts[0 if state[0] else 1] += 1

    def label(self, label, row, render):
        try:
            identity = content_identity(row)
        except (ValueError,TypeError,OverflowError):
            return label
        state = self.by_id.get(identity)
        records = self.files.get(source(row),{})
        if not state and len(records)==1:
            known, value = next(iter(records.items()))
            if not identity or not known or known == identity:
                state = value
        if state:
            return render(label,state)
        if not identity and not source(row) and row.get("section")=="series" and not row.get("episode"):
            counts = self.shows.get(str(row.get("show_tmdb_id") or row.get("tmdb_id")))
            if counts:
                if counts[0]:
                    label += "  [COLOR yellow]✓ Zhlédnuto: %d[/COLOR]" % counts[0]
                if counts[1]:
                    label += "  ▶ Rozkoukáno: %d" % counts[1]
        return label

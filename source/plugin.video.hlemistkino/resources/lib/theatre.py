"""Small public catalogue. No profile, provider or playback data."""
import sqlite3
from contextlib import closing

# Title, alternative spelling, stage, cast surnames, production year, runtime in minutes.
# ČT programme IDs 1017410935, 1005323179 and 1023280819 respectively.
PLAYS = (
    ("Sluha dvou pánů", "Sluha 2 pánů", "Národní divadlo", "Donutil", 2000, 158),
    ("Brouk v hlavě", "", "Městské divadlo Brno", "Dvořák Herfortová Pardus", 1998, 151),
    ("Drobečky z perníku", "", "", "Medvecká Balzerová Preiss Křížová", 2000, 84),
    ("Blbec k večeři", "", "", "", None, None),
    ("Testosteron", "", "", "", None, None),
    ("Vše o mužích", "", "", "", None, None),
    ("Vše o ženách", "", "", "", None, None),
)


def catalogue(path):
    try:
        with closing(sqlite3.connect(path, timeout=0.2)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS plays(title TEXT PRIMARY KEY, alias TEXT, "
                       "stage TEXT, actors TEXT, year INTEGER, minutes INTEGER)")
            rows = db.execute("SELECT * FROM plays ORDER BY rowid").fetchall()
            if tuple(rows) != PLAYS:
                db.execute("DELETE FROM plays")
                db.executemany("INSERT INTO plays VALUES(?,?,?,?,?,?)", PLAYS)
                rows = db.execute("SELECT * FROM plays ORDER BY rowid").fetchall()
            return rows
    except (sqlite3.Error, OSError):
        return PLAYS

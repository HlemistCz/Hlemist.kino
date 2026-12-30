"""Local artwork mapping; no network or changes to navigation."""
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
MEDIA = ROOT / 'resources' / 'media' / 'menu'
GENRES = dict(zip(['Akční','Komedie','Drama','Horor','Krimi','Sci-fi','Romantické','Thriller','Dokumentární','České','Slovenské','Kids'], 'action comedy drama horror crime scifi romance thriller documentary czech slovak kids'.split()))
GENRES.update({"Fantasy": "fantasy", "Sci-fi a fantasy": "scifi"})
ACTIONS = dict(zip('setup_menu clear_search_history newgenres filter_prompt continue mylist watched history my_cinema fastshare_top diagnostics_menu settings show_help check_addon_update show_support check_sources version_lifetime'.split(), 'setup clear_history news_genres filter continue mylist recent search_history my_cinema downloads settings addon_settings help update kofi diagnostics lifetime'.split()))
ACTIONS.update(theatre="theatre", theatre_other="theatre")
MODES = dict(zip('weekly_movies weekly_series monthly_movies monthly_series fairy_cz christmas_all christmas_cz christmas_foreign cz_movies sk_movies cz_series sk_series best_cz_movies best_cz_series cimrman for_you'.split(), 'top10_movie top10_series top30_movie top30_series fairy christmas christmas christmas czech slovak czech slovak local_best local_best theatre for_you'.split()))
ACTIONS.update(
    offline_download="downloads", offline_storage="offline", offline_export="offline",
    offline_auto="settings", offline_space="offline", result_filter="filter",
    relax="relax", ambient_play="relax", relax_loop="relax",
    sport="sport", sport_numbers="sport", sport_prompt="sport", tvguide="tvguide",
    profiles="profiles", profile_create="profile_add", profile_admin="profiles",
    profile_switch="profiles", kids_create="kids", kids_manage="kids", kids_exit="profiles",
    offline_menu="offline", offline_list="offline", offline_jobs="queue",
    christmas_menu="christmas", home="my_cinema", movie_search="search_movie",
    series_search="search_series", tv_episodes="series",
)
MODES["czsk_movies"] = "local_movies"

def artwork_key(label, query):
    a = query.get('action'); s = query.get('section'); movie = s == 'movies'
    if label.startswith('Další strana'): return 'next'
    if label.startswith("« Předchozí strana"): return "previous"
    if label.startswith("Dalších 30 turnajů"): return "next"
    if a == "themes": return "discover"
    if a == "explore":
        return {"personal":"for_you", "filmography":"actors", "cast":"actors", "collection":"collection",
                "similar":"similar", "family":"kids", "crime":"crime", "animation":"anime",
                "docs":"documentary"}.get(query.get("mode"), "discover")
    if a == "reality_menu": return "reality"
    if a == "az":
        return {"filter":"filter", "refresh":"language_refresh"}.get(query.get("mode"), "az")
    if a == "available_news":
        return "language_refresh" if query.get("refresh") else ("news_movie" if movie else "news_series")
    if a == "catalog_notice" and query.get("period") == "anime": return "anime"
    if s == "music" and a in ("section", "genres", "catalog_notice", "search_prompt"): return "music"
    if a == "search" and query.get("sport_kind"): return "sport"
    if a == "search" and query.get("theatre_play"): return "theatre"
    if a == 'news_menu' and query.get('filters') == '1': return 'filter'
    if a == 'featured' and query.get('mode') == 'reality_cz': return 'czech'
    if a == 'featured' and query.get('mode') == 'reality_other': return 'genres_series'
    if 'era' in query: return {'':'era_all','2011':'era_2011','2001':'era_2001','1981':'era_1981','1980':'era_1980'}.get(query['era'])
    if a == 'section': return {'movies':'movies','series':'series'}.get(s)
    if a in ('search_menu','news_menu','genres','local_catalog','completed'):
        return {'search_menu':('search_movie','search_series'),'news_menu':('news_movie','news_series'),'genres':('genres_movie','genres_series'),'local_catalog':('local_movies','local_series'),'completed':('watched_movies','watched_series')}[a][not movie] if s in ('movies','series') else None
    if a == 'search_prompt': return 'search_new'
    if a == 'search': return 'search_history' if query.get('hist') == '1' else 'search_new'
    if a == 'language_news': return 'language_refresh' if query.get('refresh') else {'cz_audio':'dub_cz','sk_audio':'dub_sk','cz_sub':'sub_cz'}.get(query.get('lang'))
    if a == 'catalog_notice': return GENRES.get(query.get('genre')) or {'week':'week','month':'month','csfd':'best','best_rated':'best'}.get(query.get('period'))
    if a in ('featured','era_menu'): return MODES.get(query.get('mode'))
    return ACTIONS.get(a)
def apply(li, label, query):
    key = artwork_key(label, query)
    path = MEDIA / (key + '.png') if key else ROOT / 'icon.png'
    if not path.is_file(): path = ROOT / 'icon.png'
    if path.is_file():
        art = dict.fromkeys(("poster",), str(path))
        background = MEDIA.parent / 'background' / (path.stem + '.jpg')
        if background.is_file():
            art.update(landscape=str(background), fanart=str(background))
        li.setArt(art)

# Palette agreed with the community on 26 Dec 2026. Text remains visible
# without colour support; ARGB values are constants, not provider markup.
QUALITY_COLORS = {"4K":"FFFFD76A","1080p":"FF8FE39D","720p":"FF9ACDFF","SD":"FFE2E2E2"}

def quality_badge(quality):
    color = QUALITY_COLORS.get(quality) if isinstance(quality,str) else None
    return "[COLOR %s]%s[/COLOR]" % (color,quality) if color else ""


def compact_filename(name, limit=44):
    """Presentation only. Preserve start and tail; never change play identity."""
    import re
    value = str(name or "")
    value = re.sub(r"\.(?:mkv|mp4|avi|mov|wmv|m4v|ts|webm|mpg|mpeg)$","",value,flags=re.I)
    value = re.sub(r"[._]+"," ",value)
    value = " ".join(value.split())
    # Avoid accidental markup originating from filename brackets.
    value = value.replace("[","(").replace("]",")")
    if len(value) <= limit:
        return value
    tail = min(12,max(4,limit//3))
    return value[:limit-tail-1].rstrip() + "…" + value[-tail:].lstrip()


def compact_language(full):
    """Keep actual CZ/SK and subtitle labels, communicate evidence compactly."""
    value = str(full or "").replace(" + 💬","+tit.").replace("🇨🇿 ","").replace("🇸🇰 ","").replace("💬 ","")
    value = value.replace(" / ","/").replace(" TIT"," tit.")
    value = value.replace(" (odhad)"," ~").replace(" (ověřeno)"," ✓")
    return {"❔ Jazyk neověřen":"Jazyk ?", "Jiné / nezjištěné stopy":"Jiné / ?"}.get(full,value)

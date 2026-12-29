"""Local artwork mapping; no network or changes to navigation."""
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
MEDIA = ROOT / 'resources' / 'media' / 'menu'
GENRES = dict(zip(['Akční','Komedie','Drama','Horor','Krimi','Sci-fi','Romantické','Thriller','Dokumentární','České','Slovenské','Kids'], 'action comedy drama horror crime scifi romance thriller documentary czech slovak kids'.split()))
GENRES.update({"Fantasy": "fairy", "Sci-fi a fantasy": "scifi"})
ACTIONS = dict(zip('setup_menu clear_search_history newgenres filter_prompt continue mylist watched history my_cinema fastshare_top diagnostics_menu settings show_help check_addon_update show_support check_sources version_lifetime'.split(), 'setup clear_history news_genres filter continue mylist recent search_history my_cinema downloads settings addon_settings help update kofi diagnostics lifetime'.split()))
ACTIONS.update(theatre="theatre", theatre_other="theatre")
MODES = dict(zip('weekly_movies weekly_series monthly_movies monthly_series fairy_cz christmas_all christmas_cz christmas_foreign cz_movies sk_movies cz_series sk_series best_cz_movies best_cz_series cimrman for_you'.split(), 'top10_movie top10_series top30_movie top30_series fairy christmas christmas christmas czech slovak czech slovak local_best local_best theatre for_you'.split()))
def artwork_key(label, query):
    a = query.get('action'); s = query.get('section'); movie = s == 'movies'
    if label.startswith('Další strana'): return 'next'
    if a == 'reality_menu': return 'series'
    if a == 'news_menu' and query.get('filters') == '1': return 'filter'
    if a == 'featured' and query.get('mode') == 'reality_cz': return 'czech'
    if a == 'featured' and query.get('mode') == 'reality_other': return 'genres_series'
    if 'era' in query: return {'':'era_all','2011':'era_2011','2001':'era_2001','1981':'era_1981','1980':'era_1980'}.get(query['era'])
    if a == 'section': return {'movies':'movies','series':'series'}.get(s)
    if a in ('search_menu','news_menu','genres','local_catalog','completed'):
        return {'search_menu':('search_movie','search_series'),'news_menu':('news_movie','news_series'),'genres':('genres_movie','genres_series'),'local_catalog':('local_movies','local_series'),'completed':('watched_movies','watched_series')}[a][not movie] if s in ('movies','series') else None
    if a == 'search_prompt': return 'search_new'
    if a == 'search': return 'search_history' if query.get('hist') == '1' else None
    if a == 'language_news': return 'language_refresh' if query.get('refresh') else {'cz_audio':'dub_cz','sk_audio':'dub_sk','cz_sub':'sub_cz'}.get(query.get('lang'))
    if a == 'catalog_notice': return GENRES.get(query.get('genre')) or {'week':'week','month':'month','csfd':'best'}.get(query.get('period'))
    if a in ('featured','era_menu'): return MODES.get(query.get('mode'))
    return ACTIONS.get(a)
def apply(li, label, query):
    key = artwork_key(label, query)
    if not key: return
    path = MEDIA / (key + '.png')
    if not path.is_file(): path = ROOT / 'icon.png'
    if path.is_file():
        # Keep the original folder icon and thumb; skins choose the preview artwork.
        background = MEDIA.parent / 'background' / (path.stem + '.jpg')
        li.setArt({'poster': str(path), 'landscape': str(background), 'fanart': str(background)})

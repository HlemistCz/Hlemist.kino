"""Discord A-Z acceptance and local Kodi metadata fixtures; no network."""
import json, tempfile, unittest, sys
from pathlib import Path
from unittest.mock import Mock, patch
ROOT=Path(sys.argv.pop(1)).resolve() if __name__=='__main__' and len(sys.argv)>1 and not sys.argv[1].startswith('-') else Path(__file__).resolve().parents[1]/'source/plugin.video.hlemistkino'
sys.path.insert(0,str(ROOT))
from resources.lib import kodi_index as k, az_menu, catalogs

class Feedback(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=tmp.name
        self.idx=k.index_for(self.root,'main','movies')
        self.rows=[dict(movieid=1,title='Život', originaltitle='The Life',year=2020,genre=['Fantasy'],tag=['alias:Živobytí'],streamdetails={'audio':[{'language':'ces'}],'subtitle':[{'language':'slk'}],'video':[{'width':1920,'height':800}]}),
                   dict(movieid=2,title='Alfa',originaltitle='Life Again',year=2020,genre=['Fantasy'],tag=[],streamdetails={'audio':[{'language':'eng'}],'subtitle':[{'language':'slk'}],'video':[{'width':3840,'height':2160}]}),
                   dict(movieid=3,title='1984',originaltitle='Nineteen Eighty-Four',year=1984,genre=['Drama'],tag=[],streamdetails={}),
                   dict(movieid=4,title='Čáp',originaltitle='Child',year=2020,genre=['Drama'],tag=[],streamdetails={})]
    def rpc(self,payload):
        p=json.loads(payload)['params'];a=p['limits']['start'];b=min(p['limits']['end'],len(self.rows))
        return json.dumps({'result':{'movies':self.rows[a:b],'limits':{'start':a,'end':b,'total':len(self.rows)}}})
    def sync(self,rpc=None):return k.refresh(self.root,'main','movies',rpc or self.rpc,lambda:False,lambda n,t:None,size=2)
    def ids(self,**kwargs):return [r['id'] for r in self.idx.browse('main','movies',**kwargs)[0]]
    def ui(self):
        u=Mock(ACTIVE_PROFILE='main');u._profile_root.return_value=self.root;return u
    def test_both_names_articles_and_duplicates(self):
        self.sync();self.assertEqual(self.ids(initial='Z'),['1']);self.assertEqual(self.ids(initial='L'),['1','2']);self.assertEqual(self.ids(initial='T'),['1']);self.assertEqual(self.ids(initial='C'),['4'])
    def test_digits_and_empty(self):
        self.sync();self.assertEqual(self.ids(initial='0-9'),['3']);self.assertEqual(self.ids(initial='N'),['3']);self.assertEqual(self.ids(initial='X'),[]);self.assertEqual(self.ids(initial='#'),[])
    def test_combined_stream_facets(self):
        self.sync();self.assertEqual(self.ids(initial='L',genre='Fantasy',year=2020,audio='cs',subtitle='sk',quality='1080p'),['1']);self.assertEqual(self.ids(initial='L',audio='en',quality='4K'),['2']);self.assertEqual(self.ids(initial='L',audio='sk'),[])
    def test_top_menu_and_digits(self):
        u=self.ui();az_menu.show(u,{'_viewer':'main'});u.add_folder.assert_any_call('Filmy · moje knihovna Kodi',action='az',section='movies');u.add_folder.assert_any_call('Seriály · moje knihovna Kodi',action='az',section='series');self.sync();u.reset_mock();az_menu.show(u,{'_viewer':'main','section':'movies'});u.add_folder.assert_any_call('0–9',action='az',section='movies',initial='0-9',mode='list')
    def test_open_title_preserves_year(self):
        self.sync();u=self.ui();az_menu.show(u,{'_viewer':'main','section':'movies','mode':'list','initial':'Z'});u.add_folder.assert_called_with('Život (2020)',action='movie_search',section='movies',q='Život (2020)')
    def test_empty_filter_reset(self):
        self.sync();u=self.ui();dlg=u.xbmcgui.Dialog.return_value;dlg.select.return_value=0;dlg.numeric.return_value='';dlg.input.return_value='';az_menu.show(u,{'_viewer':'main','section':'movies','mode':'filter','initial':'L','year':'1984','query':'other','page':'2'});u.add_pagination_navigation.assert_called_with({'action':'az','section':'movies','mode':'list'},1,False)
    def test_same_size_mutation_refuses_mixed_snapshot(self):
        self.sync();old=self.idx.status('main','movies');seen=[False]
        def shifted(payload):
            value=self.rpc(payload)
            if not seen[0]:
                seen[0]=True;self.rows[0]['title']='Změněný'
            return value
        with self.assertRaises(ValueError):self.sync(shifted)
        self.assertEqual(self.idx.status('main','movies'),old)
        self.assertEqual(self.idx.browse('main','movies',initial='Z')[0][0]['title'],'Život')
    def test_series_names_and_metadata_tags(self):
        rows=[dict(tvshowid=11,title='Český seriál',originaltitle='The Series',year=2020,
                   genre=['Animation'],tag=['audio:sk','sub:cs','quality:1080p']),
              dict(tvshowid=12,title='Český jiný',originaltitle='Series Two',year=2021,genre=['Animation'],tag=['lang:sk'])]
        def rpc(payload):
            value=json.loads(payload);self.assertEqual(value['method'],'VideoLibrary.GetTVShows')
            self.assertNotIn('streamdetails',value['params']['properties'])
            a=value['params']['limits']['start'];b=min(value['params']['limits']['end'],len(rows))
            return json.dumps({'result':{'tvshows':rows[a:b],'limits':{'start':a,'end':b,'total':len(rows)}}})
        k.refresh(self.root,'main','series',rpc,lambda:False,lambda n,t:None,size=2)
        idx=k.index_for(self.root,'main','series')
        for letter in ('C','S','T'):
            items,_=idx.browse('main','series',initial=letter,audio='sk',subtitle='cs',quality='1080p',year=2020)
            self.assertEqual([x['id'] for x in items],['11'])
        u=self.ui();az_menu.show(u,{'_viewer':'main','section':'series','mode':'list','initial':'T'})
        u.add_folder.assert_called_with('Český seriál (2020)',action='series_search',section='series',q='Český seriál',az_year='2020')

    def test_old_v2_snapshot_dual_titles_without_reimport(self):
        import sqlite3
        self.sync()
        with sqlite3.connect(self.idx.path) as conn:
            conn.execute("DELETE FROM aliases WHERE external_id='1' AND name='life'")
            conn.execute("DELETE FROM facets WHERE field IN ('audio_languages','subtitle_languages','qualities')")
        # Legacy alias rows still provide literal original/translated names.
        self.assertEqual(self.ids(initial='Z'),['1'])
        self.assertEqual(self.ids(initial='T'),['1'])
        self.assertEqual(self.ids(initial='0-9'),['3'])
        self.assertEqual(self.ids(quality='1080p'),[])  # no unverified metadata invented
        self.sync()
        self.assertEqual(self.ids(initial='L',quality='1080p'),['1'])

    def test_series_year_hint_exact(self):
        response={'results':[{'id':1,'name':'Fixture','first_air_date':'2020-01-01','overview':'x'},{'id':2,'name':'Fixture','first_air_date':'2022-01-01','overview':'x'}],'total_pages':1}
        with patch.object(catalogs,'_tmdb',return_value=response) as tmdb:
            items,_=catalogs.search_tv_shows('Fixture','fixture',1,year='2020')
        self.assertEqual([x['tmdb_id'] for x in items],[1]);self.assertEqual(tmdb.call_args.args[2]['first_air_date_year'],'2020')

if __name__=='__main__':unittest.main(verbosity=2)

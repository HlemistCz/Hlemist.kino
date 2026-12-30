import ast,json,os,sys,time,tempfile,urllib.parse,unittest
from pathlib import Path
from unittest.mock import Mock
root=Path(sys.argv.pop(1)).resolve() if __name__=='__main__' and len(sys.argv)>1 and not sys.argv[1].startswith('-') else Path(__file__).resolve().parents[1]/'source/plugin.video.hlemistkino'
tree=ast.parse((root/'default.py').read_bytes())
tree.body=[x for x in tree.body if getattr(x,'name','') in ('load_language_news','show_language_news','_news_files','url_for','add_folder')]
class Tests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.path=Path(t.name)/'language-news.json'
        self.ns=dict(_marked=lambda label,row:label,os=os,json=json,time=time,urllib=urllib,BASE='plugin://fixture',ACTIVE_PROFILE='main',HANDLE=1,
            ADDON=Mock(),xbmcgui=Mock(),xbmcplugin=Mock(),menu_art=Mock(),add_info=Mock(),
            language_news_path=lambda:str(self.path),language_scan_due=lambda s:False,
            load_language_scan_state=lambda:{})
        self.ns['ADDON'].getSetting.side_effect=lambda k:'true' if k=='hellspy_enabled' else ''
        exec(compile(tree,'default.py','exec'),self.ns)
    def row(self,q,first,**kw):
        return dict(first=first,lang='cz_audio',verified=True,params=dict(section='movies',q=q,tmdb_id='123',**kw))
    def assert_visible(self):
        self.ns['show_language_news']('movies','cz_audio')
        urls=[c.args[1] for c in self.ns['xbmcplugin'].addDirectoryItem.call_args_list]
        self.assertTrue(any('q=Healthy' in u for u in urls))
    def test_bad_title_surrogate_isolated(self):
        now=time.time();self.path.write_text(json.dumps({'x':self.row('\ud800',now),'y':self.row('Healthy',now-1)}))
        self.assert_visible()
    def test_bad_metadata_surrogate_isolated(self):
        now=time.time();self.path.write_text(json.dumps({'x':self.row('Malformed',now,poster='\ud800'),'y':self.row('Healthy',now-1)}))
        self.assert_visible()
    def test_valid_titles_visible(self):
        now=time.time();self.path.write_text(json.dumps({'x':self.row('Fixture',now),'y':self.row('Healthy',now-1)}))
        self.assert_visible()
    def test_bad_nul_and_valid_unicode(self):
        now=time.time();self.path.write_text(json.dumps({'x':self.row('Bad\x00title',now),'y':self.row('Healthy',now-1),'z':self.row('Český film 🐌',now-2)}))
        self.assert_visible()
        urls=[urllib.parse.unquote_plus(c.args[1]) for c in self.ns['xbmcplugin'].addDirectoryItem.call_args_list]
        self.assertFalse(any('Bad\x00title' in u for u in urls))
        self.assertTrue(any('Český film 🐌' in u for u in urls))
    def test_deep_json_returns_safe_empty(self):
        self.path.write_text('['*20000+']'*20000)
        self.assertEqual(self.ns['load_language_news'](),{})
if __name__=='__main__':unittest.main(verbosity=2)

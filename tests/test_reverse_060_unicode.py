"""Independent tests from the actual installation package. Synthetic data only."""
import ast, json, os, sys, tempfile, time, unittest, sqlite3, urllib.parse
from pathlib import Path
from unittest.mock import Mock
ROOT=Path(__file__).resolve().parents[1] / 'source/plugin.video.hlemistkino'
if __name__ == '__main__' and len(sys.argv)>1 and not sys.argv[1].startswith('-'):
    ROOT=Path(sys.argv.pop(1)).resolve()
sys.path.insert(0,str(ROOT))
from resources.lib import news_db as n

def functions(names,scope):
    tree=ast.parse((ROOT/'default.py').read_bytes())
    tree.body=[node for node in tree.body if getattr(node,'name','') in names]
    exec(compile(tree,'default.py','exec'),scope);return scope
class ReverseBoundaries(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory();self.addCleanup(d.cleanup);self.root=Path(d.name)
        self.path=self.root/'language.json';self.cfg={'webshare_enabled':'true','webshare_user':'fixture'}
        self.params={'section':'movies','q':'Fixture','strict':'1','tmdb_id':'123'}
        self.good={'source':'WebShare','url':'webshare://SYNTH','name':'Fixture.mp4','tags':['CZ dabing']}
    def scope(self):
        return functions({'load_language_scan_state','language_scan_due','load_language_news','_remember_language_news','_track_codes'},
            {'json':json,'time':time,'os':os,'language_news_path':lambda:str(self.path),'is_playable':lambda row:True})
    def test_scan_state_deep_corruption_falls_back(self):
        Path(str(self.path)+'.scan').write_text('['*2000+'0'+']'*2000)
        env=self.scope();self.assertEqual(env['load_language_scan_state'](),{});self.assertTrue(env['language_scan_due']('movies'))
    def test_scan_decoder_recursion_exception_injected(self):
        Path(str(self.path)+'.scan').write_text('{}')
        env=self.scope(); decoder=Mock();decoder.load.side_effect=RecursionError('fixture');env['json']=decoder
        self.assertEqual(env['load_language_scan_state'](),{})
    def test_scan_state_normal_corruption_falls_back(self):
        Path(str(self.path)+'.scan').write_text('{oops')
        env=self.scope();self.assertEqual(env['load_language_scan_state'](),{});self.assertTrue(env['language_scan_due']('movies'))
    def test_language_cache_write_invalid_metadata_isolated(self):
        env=self.scope();write=env['_remember_language_news'];read=env['load_language_news']
        write(self.params,[self.good],str(self.path),lambda:True)
        self.assertEqual(len(read(str(self.path))),1)
        # Optional cache must never break caller when metadata contains an invalid scalar.
        write(dict(self.params,tmdb_id='124',plot='\ud800'),[self.good],str(self.path),lambda:True)
        self.assertEqual(len(read(str(self.path))),1)
        write(dict(self.params,tmdb_id='125',q='Healthy'),[self.good],str(self.path),lambda:True)
        self.assertEqual(len(read(str(self.path))),2)
    def test_sql_reconcile_invalid_name_keeps_healthy_cache(self):
        p=self.root/n.CACHE;bad=dict(self.good,name='\ud800',url='webshare://BAD')
        n.reconcile(p,123,self.cfg,[self.good,bad],[],100)
        rows=n.reconcile(p,123,self.cfg,[],['WebShare: unavailable'],101)
        self.assertEqual([x['url'] for x in rows],['webshare://SYNTH'])
    def test_sql_invalid_cached_name_not_returned(self):
        p=self.root/n.CACHE;n.reconcile(p,123,self.cfg,[self.good],[],100)
        bad=dict(self.good,name='\ud800',url='webshare://BAD')
        with sqlite3.connect(p) as c:c.execute('UPDATE hits SET payload=?',(json.dumps([self.good,bad],ensure_ascii=True),))
        rows=n.reconcile(p,123,self.cfg,[],['WebShare: unavailable'],101)
        self.assertEqual([x['url'] for x in rows],['webshare://SYNTH'])
    def test_sql_invalid_extra_tag_keeps_healthy_cache(self):
        p=self.root/n.CACHE;bad=dict(self.good,url='webshare://BAD',tags=['\ud800'])
        n.reconcile(p,123,self.cfg,[self.good,bad],[],100)
        rows=n.reconcile(p,123,self.cfg,[],['WebShare: unavailable'],101)
        self.assertTrue(any(x['url']=='webshare://SYNTH' for x in rows))
        for row in rows:json.dumps(row,ensure_ascii=False).encode('utf-8')
    def test_provider_rejects_non_unicode_scalar_name_only(self):
        from resources.lib.providers import _clean
        self.assertEqual(_clean('\ud800'),'')
        self.assertEqual(_clean('x\x00y'),'')
        self.assertEqual(_clean(' Příliš  žluťoučký 🐌 '),'Příliš žluťoučký 🐌')
    def test_czech_slovak_emoji_remain_valid(self):
        p=self.root/n.CACHE;row=dict(self.good,name='Příliš žluťoučký kôň 🐌.mp4')
        n.reconcile(p,123,self.cfg,[row],[],100)
        self.assertEqual(n.reconcile(p,123,self.cfg,[],['WebShare: unavailable'],101)[0]['name'],row['name'])
if __name__=='__main__':unittest.main(verbosity=2)

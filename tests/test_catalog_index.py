"""Synthetic, authorized metadata fixtures only; no Kodi or network calls."""
import datetime
from pathlib import Path
import sqlite3
import subprocess
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(sys.argv.pop(1)).resolve() if __name__ == '__main__' and len(sys.argv)>1 and not sys.argv[1].startswith('-') else Path(__file__).resolve().parents[1] / 'source/plugin.video.hlemistkino'
sys.path.insert(0,str(ROOT))
from resources.lib.catalog_index import CatalogIndex, CatalogIndexError, normalized, bucket


def row(i, title, **fields):
    return dict(source='fixture', id=str(i), title=title, **fields)


class IndexTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name)/'catalog.db'
        self.index = CatalogIndex(self.path)

    def tearDown(self):
        self.tmp.cleanup()

    def publish(self, items, scope='profile1', kind='movies', **kw):
        kw.setdefault('complete', True)
        state = self.index.status(scope,kind)
        kw.setdefault('expected_revision', state['revision'] if state else None)
        return self.index.replace_snapshot(scope,kind,items,**kw)

    def titles(self, **kw):
        return [r['title'] for r in self.index.browse('profile1','movies',**kw)[0]]

    def test_accent_and_alphabet(self):
        self.publish([row(1,'Žlutý'),row(2,'Čaroděj'),row(3,'1984'),row(4,'Ábel'),row(5,'映画')])
        self.assertEqual(self.titles(initial='C'),['Čaroděj'])
        self.assertEqual(self.titles(initial='A'),['Ábel'])
        self.assertEqual(self.titles(initial='Z'),['Žlutý'])
        self.assertEqual(set(self.titles(initial='#')),{'映画'})
        self.assertEqual(self.titles(initial='0-9'),['1984'])

    def test_search_original_and_other_alias(self):
        self.publish([row(1,'Český titul', original_title='Original Name', aliases=['Alternativní jméno'],year=2020)])
        for query in ('cesky','original name','alternativni jmeno'):
            self.assertEqual(self.titles(query=query),['Český titul'])
        self.assertEqual(self.titles(query='cesky',year=2021),[])

    def test_pagination_across_full_snapshot(self):
        self.publish([row(i,'Alfa %03d'%i) for i in reversed(range(115))]+[row(200,'Zebra')])
        parts=[]
        for page in (1,2,3):
            results,more=self.index.browse('profile1','movies',initial='A',page=page,size=50)
            self.assertEqual(more,page<3); parts.extend(r['id'] for r in results)
        self.assertEqual(parts,[str(i) for i in range(115)])

    def test_scopes_and_types_never_mix(self):
        self.publish([row(1,'Film')]); self.publish([row(1,'Seriál')],kind='series'); self.publish([row(1,'Jiný')],scope='profile2')
        self.assertEqual(self.titles(),['Film'])
        self.assertEqual(self.index.browse('profile1','series')[0][0]['title'],'Seriál')
        self.assertEqual(self.index.browse('profile2','movies')[0][0]['title'],'Jiný')

    def test_incomplete_preserves_previous(self):
        self.publish([row(1,'Původní')]); old=self.index.status('profile1','movies')
        with self.assertRaises(CatalogIndexError): self.publish([row(2,'Nový')],complete=False)
        self.assertEqual(self.titles(),['Původní']); self.assertEqual(self.index.status('profile1','movies'),old)

    def test_cancel_after_writes(self):
        self.publish([row(1,'Původní')]); count=[0]
        def cancel(): count[0]+=1; return count[0]>2
        with self.assertRaises(CatalogIndexError): self.publish([row(i,'Nový') for i in range(10,100)],cancel=cancel)
        self.assertEqual(self.titles(),['Původní'])

    def test_callback_failure_rolls_back(self):
        self.publish([row(1,'Původní')])
        def fail(_): raise RuntimeError('simulated')
        with self.assertRaises(RuntimeError): self.publish([row(2,'Nový')],progress=fail)
        self.assertEqual(self.titles(),['Původní'])

    def test_malformed_row_rolls_back(self):
        self.publish([row(1,'Původní')])
        for bad in (row(9,'\ud800'), row(9,'x\x00y'), row(9,'x',year=True), row(9,'x',aliases='abc'),row(9,''),{'source':'fixture','id':'https://example.invalid','title':'x'}):
            with self.subTest(bad=repr(bad)), self.assertRaises(CatalogIndexError): self.publish([row(2,'Nový'),bad])
            self.assertEqual(self.titles(),['Původní'])

    def test_duplicate_rolls_back(self):
        self.publish([row(1,'Původní')])
        with self.assertRaises(CatalogIndexError): self.publish([row(2,'Nový'),row(2,'Jiný')])
        self.assertEqual(self.titles(),['Původní'])

    def test_stale_snapshot_rejected(self):
        self.publish([row(1,'Původní')]); rev=self.index.status('profile1','movies')['revision']
        self.publish([row(2,'Novější')])
        with self.assertRaises(CatalogIndexError): self.publish([row(3,'Starý snímek')],expected_revision=rev)
        self.assertEqual(self.titles(),['Novější'])

    def test_first_seen_not_release_date(self):
        self.publish([row(1,'Starý')],now=datetime.date(2026,1,1))
        self.publish([row(1,'Starý'),row(2,'Nově nalezený')],now=datetime.date(2026,1,2))
        values={r['id']:r for r in self.index.browse('profile1','movies')[0]}
        self.assertEqual((values['1']['first_seen'],values['1']['new_item']),('2026-01-01',0))
        self.assertEqual((values['2']['first_seen'],values['2']['new_item']),('2026-01-02',1))

    def test_safe_parameterized_query(self):
        self.publish([row(1,'Film')])
        self.assertEqual(self.titles(query="' OR 1=1 --"),[])
        self.assertEqual(self.titles(query='%_'),[])
        self.assertEqual(self.titles(),['Film'])

    def test_unknown_database_not_overwritten(self):
        with sqlite3.connect(self.path) as conn: conn.execute('CREATE TABLE unrelated (x)'); conn.execute('INSERT INTO unrelated VALUES (42)')
        with self.assertRaises(CatalogIndexError): self.index.initialize()
        with sqlite3.connect(self.path) as conn: self.assertEqual(conn.execute('SELECT x FROM unrelated').fetchone(),(42,))

    def test_empty_snapshot_distinct_from_uninitialized(self):
        self.assertIsNone(self.index.status('profile1','movies'))
        self.publish([])
        self.assertEqual(self.index.status('profile1','movies')['count'],0)
        self.assertEqual(self.titles(),[])

    def test_reopen_persistence(self):
        self.publish([row(1,'Trvalý')]); self.index=CatalogIndex(self.path)
        self.assertEqual(self.titles(),['Trvalý'])

    def test_size_cap_rolls_back(self):
        self.publish([row(1,'Trvalý')])
        with patch('resources.lib.catalog_index._MAX_ROWS',1),self.assertRaises(CatalogIndexError):
            self.publish([row(2,'Nový'),row(3,'Nadměrný')])
        self.assertEqual(self.titles(),['Trvalý'])

    def test_process_death_preserves_previous_snapshot(self):
        self.publish([row(1,'Původní')])
        code = """
import os,sys
from resources.lib.catalog_index import CatalogIndex
index=CatalogIndex(sys.argv[1])
def die(n): os._exit(73)
index.replace_snapshot('profile1','movies', [{'source':'fixture','id':str(i),'title':'Nový'} for i in range(500)], complete=True,expected_revision=1,progress=die)
"""
        env=dict(os.environ,PYTHONPATH=str(ROOT))
        result=subprocess.run([sys.executable,'-c',code,str(self.path)],env=env,timeout=10)
        self.assertEqual(result.returncode,73)
        self.assertEqual(self.titles(),['Původní'])
        self.assertEqual(self.index.status('profile1','movies')['revision'],1)

    def test_reader_sees_previous_snapshot_during_write(self):
        self.publish([row(1,'Původní')])
        observed=[]
        self.publish([row(i,'Nový') for i in range(2,502)],progress=lambda _: observed.append(self.titles()))
        self.assertTrue(observed)
        self.assertTrue(all(x==['Původní'] for x in observed))
        self.assertEqual(self.index.status('profile1','movies')['count'],500)

    def test_normalization_and_validation(self):
        self.assertEqual(normalized(' Černý–kůň '),'cerny kun')
        self.assertEqual(normalized('C\u030cau'),'cau')
        self.assertEqual(bucket('Žába'),'Z')
        for args in ({'page':0},{'size':101},{'initial':'%'},{'year':False}):
            with self.subTest(args=args), self.assertRaises(CatalogIndexError): self.index.browse('profile1','movies',**args)

if __name__ == '__main__': unittest.main()

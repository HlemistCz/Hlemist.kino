"""Regression tests for removal of the optional external video integration."""
import ast
import datetime
import importlib
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import Mock, patch
import xml.etree.ElementTree as ET

ROOT = Path(sys.argv.pop(1)).resolve() if len(sys.argv)>1 and not sys.argv[1].startswith('-') else Path(__file__).resolve().parents[1]/'source/plugin.video.hlemistkino'
sys.path.insert(0,str(ROOT))
sys.modules['resources.lib.menu_art']=types.SimpleNamespace(apply=Mock())
ambient=importlib.import_module('resources.lib.ambient')

class RelaxTests(unittest.TestCase):
    def setUp(self):
        self.xbmc, self.gui, self.plugin, self.folder = Mock(), Mock(), Mock(), Mock()
        modules=patch.dict(sys.modules,{'xbmc':self.xbmc,'xbmcgui':self.gui,'xbmcplugin':self.plugin,'xbmcvfs':Mock()})
        modules.start(); self.addCleanup(modules.stop)
        self.dialog=self.gui.Dialog.return_value

    def route(self,action='relax',root=None,**params):
        return ambient.dispatch(dict(action=action,**params),1,lambda **p:p,self.folder,'main',root)

    def rows(self):
        return [c.args[1] for c in self.plugin.addDirectoryItem.call_args_list]

    def assert_no_external(self):
        self.xbmc.executebuiltin.assert_not_called()
        self.xbmc.getCondVisibility.assert_not_called()
        self.dialog.yesno.assert_not_called()
        self.dialog.textviewer.assert_not_called()
        self.plugin.addDirectoryItem.assert_not_called()

    def test_root_only_fire_saved_and_search(self):
        self.assertTrue(self.route())
        self.assertEqual([x.kwargs for x in self.folder.call_args_list], [dict(action='relax',scene='fire'),dict(action='relax',view='saved'),dict(action='relax',view='categories')])
        self.assert_no_external()

    def test_six_categories_are_search_only(self):
        self.assertTrue(self.route(view='categories'))
        self.assertEqual([x.kwargs for x in self.folder.call_args_list], [dict(action='relax',scene=k,view='sources') for k in ambient.SEARCH_ONLY])
        self.assertEqual(len(ambient.SEARCH_ONLY),6)
        self.assert_no_external()

    def test_old_scenes_can_only_search(self):
        for k in ambient.SEARCH_ONLY:
            for params in ({'scene':k},{'scene':k,'view':'sources'}):
                with self.subTest(params=params):
                    self.folder.reset_mock()
                    self.assertTrue(self.route(**params))
                    self.assertEqual([c.kwargs for c in self.folder.call_args_list], [dict(action='search',section='movies',files='1',q=q,strict='0') for q in ambient.QUERIES[k]])
        self.assert_no_external()

    def test_obsolete_settings_and_help_inert(self):
        for view in ('youtube_help','youtube_settings','invalid'):
            for k in (None,'river','fire'):
                with self.subTest(view=view,scene=k):
                    self.assertFalse(self.route(view=view,scene=k))
        self.folder.assert_not_called()
        self.assert_no_external()

    def test_fire_independent(self):
        self.assertTrue(self.route(scene='fire'))
        self.assertIn(dict(action='ambient_play',scene='fire'),self.rows())
        for minutes in ambient.TIMES:
            self.assertIn(dict(action='relax_loop',scene='fire',minutes=minutes),self.rows())
        self.assertIn(dict(action='offline_download',source='relax',scene='fire'),self.rows())
        self.xbmc.executebuiltin.assert_not_called()
        self.xbmc.getCondVisibility.assert_not_called()

    def test_fire_direct(self):
        self.assertIsNone(self.route('ambient_play',scene='fire'))
        self.gui.ListItem.assert_called_once_with(path=ambient.SCENES['fire'][1])
        self.plugin.setResolvedUrl.assert_called_once_with(1,True,self.gui.ListItem.return_value)

    def test_removed_scenes_do_not_play(self):
        for scene in ambient.SEARCH_ONLY:
            self.plugin.reset_mock()
            self.assertIsNone(self.route('ambient_play',scene=scene))
            self.plugin.setResolvedUrl.assert_called_once_with(1,False,self.gui.ListItem.return_value)
        self.assert_no_external()

    def test_saved_list(self):
        with patch.object(ambient,'saved_scene',return_value='/data/fire.mp4'):
            self.assertTrue(self.route(view='saved',root='/profile'))
            self.folder.assert_called_once_with('Praskající krb',action='relax',scene='fire',view='disk')
        self.assert_no_external()

    def test_local_fire_play_and_loop_options(self):
        with patch.object(ambient,'saved_scene',return_value='/data/fire.mp4'):
            self.assertTrue(self.route(scene='fire',view='disk',root='/profile'))
            self.assertEqual(self.rows(), [dict(action='ambient_play',scene='fire',local='1'),dict(action='relax_loop',scene='fire',minutes='local')])
            self.assertIsNone(self.route('ambient_play',scene='fire',local='1',root='/profile'))
            self.plugin.setResolvedUrl.assert_called_once_with(1,True,self.gui.ListItem.return_value)
        self.xbmc.executebuiltin.assert_not_called()

    def test_missing_local_file(self):
        with patch.object(ambient,'saved_scene',return_value=None):
            self.assertTrue(self.route(scene='fire',view='disk',root='/profile'))
            self.dialog.notification.assert_called_once()
            self.assertIsNone(self.route('ambient_play',scene='fire',local='1',root='/profile'))
            self.plugin.setResolvedUrl.assert_called_once_with(1,False,self.gui.ListItem.return_value)
        self.assert_no_external()

    def test_native_fire_loop_retained(self):
        self.assertIsNone(self.route('relax_loop',scene='fire',minutes='30'))
        self.xbmc.executebuiltin.assert_called_once_with('RunScript(special://home/addons/plugin.video.hlemistkino/relax.py,fire,30,main)')

    def test_no_loop_for_search_categories(self):
        for scene in ambient.SEARCH_ONLY:
            self.assertIsNone(self.route('relax_loop',scene=scene,minutes='30'))
        self.assert_no_external()

    def test_radio_routes_still_inert(self):
        self.assertFalse(self.route('radio'))
        self.assertIsNone(self.route('radio_play',station='old'))
        self.assertIsNone(self.route('ambient_play',station='old'))
        self.assert_no_external()

class ReleaseTests(unittest.TestCase):
    def test_manifest(self):
        a=ET.parse(ROOT/'addon.xml').getroot()
        self.assertEqual((a.get('id'),a.get('version')),('plugin.video.hlemistkino','0.6.2.13'))
        self.assertEqual([(i.get('addon'),i.get('version')) for i in a.findall('requires/import')],[('xbmc.python','3.0.0')])

    def test_no_external_reference_in_code_settings_or_help(self):
        for p in ROOT.rglob('*'):
            if p.suffix in ('.py','.xml','.txt','.po') and p.is_file():
                text=p.read_text(encoding='utf-8').lower()
                if p == ROOT/'addon.xml':
                    # Release note describes removal; it is not an integration.
                    news=ET.parse(p).findtext('.//news')
                    self.assertIn('odstraněna integrace YouTube',news)
                    text=text.replace(news.lower(),'')
                for obsolete in ('youtube','youtu.be','plugin.audio.radio'):
                    self.assertNotIn(obsolete,text,str(p))

    def test_python_xml_parse(self):
        for p in ROOT.rglob('*.py'): ast.parse(p.read_bytes(),str(p))
        for p in ROOT.rglob('*.xml'): ET.parse(p)

    def test_license_notice(self):
        self.assertIn('GNU GENERAL PUBLIC LICENSE',(ROOT/'LICENSE.txt').read_text())
        self.assertIn('GPL-2.0-or-later',(ROOT/'NOTICE.txt').read_text())
        self.assertEqual(ET.parse(ROOT/'addon.xml').findtext("extension[@point='xbmc.addon.metadata']/license"),'GPL-2.0-or-later')

    def test_lifetime_unchanged(self):
        from resources.lib import version_lifetime as v
        self.assertEqual(v.RELEASE_DATE,datetime.date(2026,12,30))
        self.assertEqual(v.EXPIRY_DATE,datetime.date(2027,2,28))
        self.assertEqual(v.VALID_DAYS,60)
        self.assertFalse(v.ENFORCE_EXPIRY)

    def test_root_menu_unchanged(self):
        self.assertIn('add_folder("Relax", action="relax")',(ROOT/'default.py').read_text())

if __name__=='__main__': unittest.main(verbosity=2)

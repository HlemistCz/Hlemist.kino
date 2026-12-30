import importlib, sys, types, unittest
from pathlib import Path
from unittest.mock import Mock, patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'source'/'plugin.video.hlemistkino'))
sys.modules['resources.lib.menu_art']=types.SimpleNamespace(apply=Mock())
ambient=importlib.import_module('resources.lib.ambient')

class RelaxYouTubeTest(unittest.TestCase):
    def setUp(self):
        self.xbmc=Mock()
        self.gui=Mock()
        self.plugin=Mock()
        self.folder=Mock()
        self.vfs=Mock()
        self.modules=patch.dict(sys.modules,{'xbmc':self.xbmc,'xbmcgui':self.gui,'xbmcplugin':self.plugin,'xbmcvfs':self.vfs})
        self.modules.start()
        self.addCleanup(self.modules.stop)
        self.dialog=self.gui.Dialog.return_value
        self.dialog.yesno.return_value=True
        self.xbmc.getCondVisibility.return_value=False

    def route(self,action='relax',**params):
        return ambient.dispatch(dict(action=action,**params),1,lambda **p:p,self.folder,'main')
    
    def rows(self):
        return [x.args[1] for x in self.plugin.addDirectoryItem.call_args_list]

    def test_root_all_scenes_no_installer(self):
        self.assertTrue(self.route())
        scenes=[c.kwargs['scene'] for c in self.folder.call_args_list if 'scene' in c.kwargs]
        self.assertEqual(scenes,['fire','river','reef','sea','storm','rain','forest'])
        self.xbmc.executebuiltin.assert_not_called()
        self.dialog.yesno.assert_not_called()
        self.assertIn(dict(action="relax",view="youtube_help"), self.rows())
        self.assertIn(dict(action="relax",view="youtube_settings"), self.rows())

    def test_fire_independent(self):
        self.assertTrue(self.route(scene='fire'))
        self.xbmc.getCondVisibility.assert_not_called()
        self.xbmc.executebuiltin.assert_not_called()
        self.assertIn(dict(action='ambient_play',scene='fire'),self.rows())
        for minutes in ambient.TIMES:
            self.assertIn(dict(action='relax_loop',scene='fire',minutes=minutes),self.rows())
        self.assertIn(dict(action='offline_download',source='relax',scene='fire'),self.rows())

    def test_fire_direct_mp4(self):
        self.assertIsNone(self.route('ambient_play',scene='fire'))
        self.gui.ListItem.assert_called_once_with(path=ambient.SCENES['fire'][1])
        self.plugin.setResolvedUrl.assert_called_once_with(1,True,self.gui.ListItem.return_value)

    def test_already_installed_all_six(self):
        self.xbmc.getCondVisibility.return_value=True
        for key,(_,video_id,_) in ambient.EXTERNAL.items():
            with self.subTest(key=key):
                self.plugin.reset_mock()
                self.route(scene=key)
                self.assertIn('plugin://plugin.video.youtube/play/?video_id='+video_id,self.rows())
                self.assertIn(dict(action='relax',scene=key,view='youtube_settings'),self.rows())
        self.xbmc.executebuiltin.assert_not_called()
        self.dialog.yesno.assert_not_called()

    def test_missing_install_not_yet_ready(self):
        self.route(scene='river')
        self.xbmc.executebuiltin.assert_called_once_with('InstallAddon(plugin.video.youtube)')
        self.dialog.yesno.assert_called_once()
        self.assertEqual(self.rows(), [dict(action="relax",view="youtube_help")])
        self.dialog.notification.assert_called_once()
        self.assertIn('Obnovit po instalaci / zkusit znovu',[c.args[0] for c in self.folder.call_args_list])

    def test_missing_install_completed(self):
        self.xbmc.getCondVisibility.side_effect=[False,False,True]
        self.route(scene='river')
        self.xbmc.executebuiltin.assert_called_once_with('InstallAddon(plugin.video.youtube)')
        self.assertIn('plugin://plugin.video.youtube/play/?video_id='+ambient.EXTERNAL['river'][1],self.rows())
        self.dialog.notification.assert_not_called()

    def test_disabled_enable_native(self):
        self.xbmc.getCondVisibility.side_effect=[False,True,True]
        self.route(scene='sea')
        self.xbmc.executebuiltin.assert_called_once_with('EnableAddon(plugin.video.youtube)')
        self.assertIn('plugin://plugin.video.youtube/play/?video_id='+ambient.EXTERNAL['sea'][1],self.rows())

    def test_user_cancel_missing(self):
        self.dialog.yesno.return_value=False
        self.route(scene='forest')
        self.xbmc.executebuiltin.assert_not_called()
        self.assertEqual(self.rows(), [dict(action="relax",view="youtube_help")])

    def test_user_cancel_disabled(self):
        self.xbmc.getCondVisibility.side_effect=[False,True]
        self.dialog.yesno.return_value=False
        self.route(scene='rain')
        self.xbmc.executebuiltin.assert_not_called()
        self.assertEqual(self.rows(), [dict(action="relax",view="youtube_help")])

    def test_kodi_install_error(self):
        self.xbmc.executebuiltin.side_effect=RuntimeError('test')
        self.assertTrue(self.route(scene='river'))
        self.dialog.notification.assert_called_once()
        self.assertEqual(self.rows(), [dict(action="relax",view="youtube_help")])

    def test_settings_enabled(self):
        self.xbmc.getCondVisibility.return_value=True
        self.assertIsNone(self.route(scene='river',view='youtube_settings'))
        self.xbmc.executebuiltin.assert_called_once_with('Addon.OpenSettings(plugin.video.youtube)')

    def test_settings_missing(self):
        self.assertIsNone(self.route(scene='river',view='youtube_settings'))
        self.xbmc.executebuiltin.assert_not_called()
        self.dialog.textviewer.assert_called_once()

    def test_other_sources_no_install(self):
        self.assertTrue(self.route(scene='river',view='sources'))
        self.xbmc.executebuiltin.assert_not_called()
        self.dialog.yesno.assert_not_called()

    def test_unknown_scene_no_install(self):
        self.assertFalse(self.route(scene='invalid'))
        self.xbmc.executebuiltin.assert_not_called()


    def test_removed_radio_menu_route(self):
        for enabled in (False, True):
            self.xbmc.getCondVisibility.return_value=enabled
            self.assertFalse(self.route('radio'))
        self.xbmc.executebuiltin.assert_not_called()
        self.dialog.notification.assert_called()

    def test_removed_radio_play_route(self):
        self.assertIsNone(self.route('radio_play',station='dlf'))
        self.plugin.setResolvedUrl.assert_called_once_with(1,False,self.gui.ListItem.return_value)
        self.xbmc.executebuiltin.assert_not_called()

    def test_legacy_ambient_radio_url(self):
        self.assertIsNone(self.route('ambient_play',station='obsolete'))
        self.plugin.setResolvedUrl.assert_called_once_with(1,False,self.gui.ListItem.return_value)
        self.xbmc.executebuiltin.assert_not_called()

    def test_youtube_help_no_addon(self):
        self.assertIsNone(self.route(view='youtube_help'))
        self.dialog.textviewer.assert_called_once()
        self.assertIn('YouTube Data API v3',self.dialog.textviewer.call_args.args[1])
        self.xbmc.executebuiltin.assert_not_called()

    def test_root_settings_enabled(self):
        self.xbmc.getCondVisibility.return_value=True
        self.assertIsNone(self.route(view='youtube_settings'))
        self.xbmc.executebuiltin.assert_called_once_with('Addon.OpenSettings(plugin.video.youtube)')

import zipfile, xml.etree.ElementTree as ET, datetime, ast
BASE=Path(__file__).resolve().parents[1]
HK=BASE/'source'/'plugin.video.hlemistkino'
ZIP=BASE/'packages'/'plugin.video.hlemistkino-0.6.2.6.zip'
from resources.lib import version_lifetime as v

class PackageTests(unittest.TestCase):
    def test_manifest(self):
        a=ET.parse(HK/'addon.xml').getroot()
        self.assertEqual(a.get('version'),'0.6.2.6')
        self.assertEqual([(i.get('addon'),i.get('version')) for i in a.findall('requires/import')],[('xbmc.python','3.0.0')])

    def test_no_radio_module_art_dependency(self):
        self.assertFalse((HK/'resources/lib/radio_menu.py').exists())
        self.assertFalse((HK/'resources/media/menu/radio.png').exists())
        for p in HK.rglob('*.py'):
            self.assertNotIn('plugin.audio.radio',p.read_text(encoding='utf-8'),str(p))

    def test_root_navigation(self):
        s=(HK/'default.py').read_text()
        self.assertNotIn('radio_item',s)
        self.assertIn('add_folder("Relax", action="relax")',s)

    def test_archive(self):
        with zipfile.ZipFile(ZIP) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(set(x.split('/')[0] for x in z.namelist()),{'plugin.video.hlemistkino'})
            self.assertFalse(any('radio_menu' in x or '/radio.png' in x or '__pycache__' in x for x in z.namelist()))
            self.assertEqual(z.read('plugin.video.hlemistkino/addon.xml'),(HK/'addon.xml').read_bytes())

    def test_every_python_file_parses(self):
        for p in HK.rglob('*.py'):
            ast.parse(p.read_bytes(),filename=str(p))

    def test_no_userdata_in_zip(self):
        with zipfile.ZipFile(ZIP) as z:
            self.assertFalse(any('/userdata/' in p or '/addon_data/' in p for p in z.namelist()))

class LifetimeTests(unittest.TestCase):
    def test_release_and_expiry(self):
        self.assertEqual(v.RELEASE_DATE,datetime.date(2026,12,30))
        self.assertEqual(v.VALID_DAYS,60)
        self.assertEqual(v.EXPIRY_DATE,datetime.date(2027,2,28))

    def test_boundary_dates(self):
        for d,days in [(datetime.date(2026,12,29),60),(datetime.date(2026,12,30),60),(datetime.date(2027,2,27),1),(datetime.date(2027,2,28),0),(datetime.date(2027,3,1),0)]:
            self.assertEqual(v.remaining_days(d),days)

    def test_status(self):
        self.assertEqual(v.status(v.RELEASE_DATE),'valid')
        self.assertEqual(v.status(v.EXPIRY_DATE-datetime.timedelta(days=30)),'warning')
        self.assertEqual(v.status(v.EXPIRY_DATE-datetime.timedelta(days=7)),'urgent')
        self.assertEqual(v.status(v.EXPIRY_DATE),'expired')

    def test_informational_behavior_preserved(self):
        self.assertFalse(v.ENFORCE_EXPIRY)

class DialogTests(unittest.TestCase):
    def setUp(self):
        class Window:
            def __init__(self):self.controls=[]
            def addControl(self,c):self.controls.append(c)
            def setFocus(self,c):self.focus=c
            def close(self):self.closed=True
        class Control:
            def __init__(self,*args,**kwargs):self.args=args;self.kwargs=kwargs
            def getId(self):return id(self)
        self.gui=types.SimpleNamespace(WindowDialog=Window,ControlImage=Control,ControlLabel=Control,ControlButton=Control,Dialog=Mock())
        self.xbmc=Mock(); self.xbmc.getCondVisibility.return_value=True;self.xbmc.Player.return_value.isPlayingVideo.return_value=False
        self.p=patch.dict(sys.modules,{'xbmc':self.xbmc,'xbmcgui':self.gui,'xbmcvfs':Mock()})
        self.p.start();self.addCleanup(self.p.stop)
        self.d=importlib.import_module('resources.lib.update_dialog')
        self.d=importlib.reload(self.d)

    def test_visual_dialog_contains_hlemist_and_support(self):
        a=self.d.UpdateDialog('0.6.2.6',str(HK))
        labels=[c.args[4] for c in a.controls if len(c.args)>4]
        self.assertTrue(any('hlemist.cz' in l for l in labels))
        self.assertTrue(any('ko-fi.com/hlemist' in l for l in labels))
        self.assertTrue(any('kofi.png' in l for l in labels))
        self.assertTrue(any('0.6.2.6' in l for l in labels))
        self.assertIs(a.focus,a.done)
        a.onClick(a.done.getId());self.assertTrue(a.dismissed)

    def test_dialog_validity(self):
        self.assertIn('60 dní',self.d.validity_text(v.RELEASE_DATE))
        self.assertIn('28. 02. 2027',self.d.validity_text(v.RELEASE_DATE))
        self.assertIn('Platnost skončila',self.d.validity_text(v.EXPIRY_DATE))

    def test_fallback_has_link_and_ack(self):
        with patch.object(self.d.lifecycle,'notice_pending',return_value=True),patch.object(self.d.lifecycle,'acknowledge_notice') as ack,patch.object(self.d,'UpdateDialog',side_effect=RuntimeError):
            self.d.show_pending('profile','0.6.2.6',str(HK))
            self.assertIn('https://hlemist.cz',self.gui.Dialog.return_value.ok.call_args.args[1])
            ack.assert_called_once_with('profile','0.6.2.6')

    def test_no_notice_when_not_pending(self):
        with patch.object(self.d.lifecycle,'notice_pending',return_value=False),patch.object(self.d,'UpdateDialog') as dialog:
            self.d.show_pending('profile','0.6.2.6',str(HK))
            dialog.assert_not_called()

if __name__=='__main__': unittest.main(verbosity=2)

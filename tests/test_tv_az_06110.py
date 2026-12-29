"""Reproduce the two reported failure boundaries; no live service required."""
import datetime as dt
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT=Path(sys.argv.pop(1)).resolve()
sys.path.insert(0,str(ROOT))
from resources.lib import tv_stations as tv, tvguide as guide, kodi_index as k, az_menu


class TV(unittest.TestCase):
    def setUp(self):
        self.day=dt.date.today()
        self.folders=Mock()
        self.info=Mock()
        self.good={"5":["HBO",[[100,90,"Fixture",True,"2010"]]]}

    def test_explicit_all_preserves_direct_station_listing(self):
        with patch.object(tv,"schedule",return_value=self.good):
            guide.show({"channel":"films","day":"today","view":"all"},None,"",self.folders,self.info,None)
        self.folders.assert_any_call("HBO  ·  1",action="tvguide",channel="films",
                                     day=self.day.isoformat(),group="filmove",station="5")
        self.info.assert_not_called()

    def test_thread_creation_failure_has_working_fallback(self):
        with patch.object(tv,"ThreadPoolExecutor",side_effect=RuntimeError("can't start new thread")):
            guide.show({"channel":"films","day":"today","view":"all"},None,"",self.folders,self.info,None)
        self.folders.assert_any_call("Vybrat skupinu stanic",action="tvguide",channel="films",
                                     day=self.day.isoformat(),view="groups")
        self.info.assert_called()

    def test_one_unexpected_bad_group_does_not_hide_others(self):
        def schedule(root,group,day):
            if group=="filmove":
                raise TypeError("malformed response")
            return self.good
        with patch.object(tv,"schedule",side_effect=schedule):
            guide.show({"channel":"films","day":"today","view":"all"},None,"",self.folders,self.info,None)
        self.folders.assert_any_call("HBO  ·  1",action="tvguide",channel="films",
                                     day=self.day.isoformat(),group="ceske",station="5")
        self.info.assert_called_once()

    def test_all_groups_fail_then_no_network_fallback(self):
        with patch.object(tv,"schedule",side_effect=OSError()):
            guide.show({"channel":"films","day":"today","view":"all"},None,"",self.folders,self.info,None)
        self.folders.assert_any_call("Vybrat skupinu stanic",action="tvguide",channel="films",
                                     day=self.day.isoformat(),view="groups")
        with patch.object(tv,"schedule") as fetch:
            self.folders.reset_mock()
            guide.show({"channel":"films","day":"today","view":"groups"},None,"",self.folders,self.info,None)
            fetch.assert_not_called()
            self.folders.assert_any_call("Filmové stanice",action="tvguide",channel="films",
                                         day=self.day.isoformat(),group="filmove",view="groups")

    def test_kodi_embedded_strptime_failure_public_schedule(self):
        class KodiDatetime(dt.datetime):
            @classmethod
            def strptime(cls, *args):
                raise TypeError("embedded datetime.strptime failed")
        day=dt.date(2026,12,29)
        page=('<li class="act"><a href="/filmove?dt=29.12.2026">'
              '<img class="tvlogo" title="HBO" data-channel="5">'
              '<a data-channel="5" data-show="9" data-start="1200"><div class="x-flm">'
              '<h3>Fixture</h3><p>Film (2010).</p></div></a>')
        with patch.object(dt,"datetime",KodiDatetime):
            self.assertEqual(tv.parse(page,day),{"5":["HBO",[[1200,0,"Fixture",True,"2010"]]]})
            for bad in ("30.12.2026","31.2.2026","29.13.2026"):
                with self.assertRaises(ValueError):
                    tv.parse(page.replace("29.12.2026",bad),day)

    def test_kodi_embedded_strptime_failure_pvr(self):
        class KodiDatetime(dt.datetime):
            @classmethod
            def strptime(cls,*args):
                raise TypeError("embedded datetime.strptime failed")
        rows=[{"starttime":"2026-12-29 17:00:00","endtime":"2026-12-29 18:00:00","title":"Fixture","broadcastid":1},
              {"starttime":"not a date","endtime":"2026-12-29 18:00:00","title":"Invalid","broadcastid":2}]
        with patch.object(dt,"datetime",KodiDatetime), patch.object(guide,"rpc",return_value={"broadcasts":rows}):
            result=list(guide.broadcasts(None,1))
        self.assertEqual([x[-1] for x in result],[1])
        self.assertEqual(result[0][0].astimezone(dt.timezone.utc).hour,17)

    def test_default_does_not_fetch_anything(self):
        for params in ({"channel":"films","day":"today"}, {"channel":"films","day":"today","view":"groups"}):
            self.folders.reset_mock()
            with patch.object(tv, "schedule") as fetch, patch.object(tv, "ThreadPoolExecutor") as pool:
                guide.show(params,None,"",self.folders,self.info,None)
                fetch.assert_not_called()
                pool.assert_not_called()
                self.folders.assert_any_call("Filmové stanice", action="tvguide", channel="films",
                                             day=self.day.isoformat(),group="filmove",view="groups")
                self.folders.assert_any_call("Všechny stanice (načíst)",action="tvguide",channel="films",
                                             day=self.day.isoformat(),view="all")

    def test_diagnostics_safe_and_retry(self):
        import ssl, urllib.error
        for error, expected in ((urllib.error.URLError(ssl.SSLError("secret")), "HTTPS"),
                                (urllib.error.HTTPError("https://secret",403,"secret",{},None),"HTTP 403"),
                                (TimeoutError("secret"), "neodpověděl"),
                                (ValueError("secret"), "platný program")):
            with tempfile.TemporaryDirectory() as root, patch.object(tv.urllib.request,"urlopen",side_effect=error):
                self.folders.reset_mock()
                self.info.reset_mock()
                guide.show({"channel":"films","day":"today","group":"filmove"},None,root,self.folders,self.info,None)
                report=[c.args[1] for c in self.info.call_args_list if c.args[0]=="Příčina nedostupnosti TV programu"]
                self.assertEqual(len(report),1)
                self.assertIn(expected,report[0])
                self.assertNotIn("secret",report[0])
                self.folders.assert_any_call("Zkusit skupinu znovu",action="tvguide",channel="films",
                                             day=self.day.isoformat(),group="filmove",view="groups")

    def test_single_group_no_parallel_pool(self):
        with patch.object(tv,"schedule",return_value=self.good) as fetch, patch.object(tv,"ThreadPoolExecutor") as pool:
            guide.show({"channel":"films","day":"today","view":"groups","group":"filmove"},None,"",self.folders,self.info,None)
            fetch.assert_called_once_with("","filmove",self.day)
            pool.assert_not_called()
        self.folders.assert_any_call("HBO  ·  1",action="tvguide",channel="films",
                                     day=self.day.isoformat(),group="filmove",station="5")

    def test_no_pvr_and_malformed_pvr_never_hide_public_groups(self):
        for result in (None, [], {"channels":[None,{"label":"Broken"},{"channelid":0,"label":"X"}]}):
            self.folders.reset_mock()
            with patch.object(guide,"rpc",return_value=result):
                guide.show({},None,"",self.folders,self.info,None)
            self.folders.assert_any_call("Filmové stanice",action="tvguide",channel="filmove")


class AZ(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=tmp.name
        self.ui=Mock(ACTIVE_PROFILE="main")
        self.ui._profile_root.return_value=self.root
        self.params={"section":"movies","_viewer":"main"}

    def test_empty_kodi_library_is_explicit(self):
        self.ui.xbmc.executeJSONRPC.return_value=json.dumps({"result":{"limits":{"start":0,"end":0,"total":0}}})
        az_menu.show(self.ui,self.params)
        self.ui.add_info.assert_called_with("Vlastní knihovna Kodi je prázdná",unittest.mock.ANY)
        self.assertIsNone(k.index_for(self.root,"main","movies").status("main","movies"))

    def test_invalid_kodi_response_is_explicit(self):
        for value in ("null","{}",'{"error":{"code":-32602}}'):
            self.ui.xbmc.executeJSONRPC.return_value=value
            az_menu.show(self.ui,self.params)
            self.ui.add_info.assert_called_with("Knihovnu Kodi nelze přečíst",unittest.mock.ANY)

    def test_worker_launch_uses_actual_addon_path(self):
        self.ui.ADDON.getAddonInfo.return_value=str(ROOT)
        self.ui.xbmcvfs.translatePath.side_effect=lambda value:value
        self.ui.xbmc.executeJSONRPC.return_value=json.dumps({"result":{"limits":{"total":0}}})
        az_menu.show(self.ui,dict(self.params,mode="refresh"))
        self.ui.xbmc.executebuiltin.assert_called_once_with('RunScript("%s",main,movies)' % (ROOT/"az_worker.py"))

    def test_empty_response_preserves_existing_snapshot(self):
        idx=k.index_for(self.root,"main","movies")
        idx.replace_snapshot("main","movies",[{"source":"kodi","id":"1","title":"Fixture"}],complete=True,expected_revision=None)
        before=idx.status("main","movies")
        with self.assertRaisesRegex(k.CatalogIndexError,"prázdná"):
            k.refresh(self.root,"main","movies",lambda q:json.dumps({"result":{"limits":{"total":0}}}),lambda:False,lambda n,t:None)
        self.assertEqual(idx.status("main","movies"),before)


if __name__=="__main__":
    unittest.main(verbosity=2)

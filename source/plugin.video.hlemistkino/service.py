# -*- coding: utf-8 -*-
"""Background progress tracker for Hlemist.kino streams."""
import os
from resources.lib.privacy import safe_error
import json
import math
import time
import urllib.parse

import xbmc
import xbmcgui
import xbmcvfs
import xbmcaddon

from resources.lib import playback

ADDON = xbmcaddon.Addon("plugin.video.hlemistkino")
from resources.lib import profiles, intro_markers, intro_osd, rating_offer
PROFILE = xbmcvfs.translatePath(ADDON.getAddonInfo("profile"))
NEXT_LEAD_SECONDS = 60
NEXT_SWITCH_TIMEOUT = 15
NEXT_DIALOG_MAX_ATTEMPTS = 3
NEXT_DIALOG_RETRY_SECONDS = 1.0


def load_items(viewer):
    from resources.lib import profile_rows
    try:
        return profile_rows.read(profiles.personal_path(PROFILE,viewer,"progress.json"))
    except (OSError,ValueError,RecursionError):
        return []


def save_items(items, viewer, original=None, completed=None):
    from resources.lib import profile_rows
    def merge(rows):
        if original is None:
            return items + [r for r in rows if not any(playback.same_progress_item(i,r) for i in items)]
        if original not in rows:
            return None
        return [items[0] if r == original else r for r in rows]
    try:
        path = profiles.personal_path(PROFILE,viewer,"progress.json")
        if completed is not None:
            entry = {k: v for k, v in completed.items() if k not in ("play_src", "play_key")}
            entry["t"] = time.time()
            return profile_rows.complete(path, original, entry, playback.same_progress_item)
        return profile_rows.edit(path, merge, 150)
    except Exception as exc:
        xbmc.log("Hlemist.kino progress service: " + type(exc).__name__, xbmc.LOGWARNING)
        return False


def record_completed(item, viewer):
    from resources.lib import profile_rows
    path = profiles.personal_path(PROFILE, viewer, "completed.json")
    entry = {k: v for k, v in item.items() if k not in ("play_src", "play_key")}
    entry["t"] = time.time()
    profile_rows.edit(path,lambda rows:[entry]+[e for e in rows if not playback.same_progress_item(e,entry)])


def _clean_url(value):
    """Normalize Kodi/provider URLs without discarding meaningful path information."""
    value = urllib.parse.unquote((value or "").split("|", 1)[0].strip())
    if not value:
        return ""
    try:
        parsed = urllib.parse.urlsplit(value)
        host = (parsed.hostname or "").lower()
        path = parsed.path or ""
        # Query strings may contain expiring signatures/cookies; matching uses host+path.
        return (host + path).rstrip("/").lower()
    except Exception:
        return value.rstrip("/").lower()




def _czsk_track_rank(label):
    """Return preference rank for Czech (0), Slovak (1), or None."""
    value = str(label or "").strip().lower()
    if any(x in value for x in ("commentary", "director", "description", "audio description", "komentář", "komentar")):
        return None
    import re
    if re.search(r"\b(cs|cz|ces|cze|český|cesky)\b", value):
        return 0
    if re.search(r"\b(sk|slk|slo|slovenský)\b", value):
        return 1
    code = value.split("-", 1)[0].split("_", 1)[0].strip()
    if code in ("cs", "cz", "ces", "cze") or any(x in value for x in ("czech", "cesky", "česky", "čeština", "czechia")):
        return 0
    if code in ("sk", "slk", "slo") or any(x in value for x in ("slovak", "slovensky", "slovenčina")):
        return 1
    return None


def _best_czsk_track(streams):
    ranked = [(rank, index) for index, label in enumerate(streams or [])
              for rank in [_czsk_track_rank(label)] if rank is not None]
    return min(ranked)[1] if ranked else None


class Player(xbmc.Player):
    def __init__(self):
        super().__init__()
        self.last_save = 0
        self.last_owned_sample = None
        self.owned_key = None
        self.viewer = profiles.MAIN
        self.retry_at = 0
        self.retry_item = None
        self.retry_history = {}
        self.resume_target = 0
        self.resume_until = 0
        self.session = 0
        self.next_item = None
        self.next_prompt_shown = False
        self.next_attempts = 0
        self.next_retry_at = 0.0
        self.next_sample_warned = False
        self.next_dialog = None
        self.next_dialog_session = None
        self.next_launch = None
        self.next_completed_key = None
        self.pending_rating = None
        self.intro_marker = None
        self.intro_dialog = None
        self.intro_shown = False
        self.credits_shown = False
        self.intro_attempts = 0
        self.credits_attempts = 0
        self.series_skip = False
        self.skip_kind = None
        self.intro_session = None
        self.offline_start_seq = 0
        self.offline_end_seq = 0
        self.offline_ended = False

    def onAVStarted(self):
        self.offline_start_seq = getattr(self, "offline_start_seq", 0) + 1
        self.attach_current(new_av=True)

    def attach_current(self, new_av=False):
        # The handoff identifies only the stream launched by this add-on.
        try:
            playing = self.getPlayingFile()
            key = playback.media_key(playing)
            ticket = playback.claim_playback(playing)
        except Exception as exc:
            xbmc.log("Hlemist.kino playback claim: %s" % type(exc).__name__, xbmc.LOGDEBUG)
            return
        if new_av:
            matched = bool(ticket or (key and key == self.owned_key))
            xbmc.log("Hlemist.kino AVStarted: playback ticket " + ("matched" if matched else "not matched"), xbmc.LOGDEBUG)
        if not ticket and (not new_av or (key and key == self.owned_key)):
            return
        self._dispose_intro()
        self._dispose_dialog()
        self.session += 1
        self.pending_rating = None
        self.intro_marker = None
        self.intro_shown = False
        self.credits_shown = False
        self.intro_attempts = 0
        self.credits_attempts = 0
        self.series_skip = False
        self.skip_kind = None
        self.next_launch = None
        self.next_completed_key = None
        self.next_item = None
        self.next_prompt_shown = False
        self.next_attempts = 0
        self.next_retry_at = 0.0
        self.next_sample_warned = False
        self.retry_item = None
        self.last_save = 0
        self.last_owned_sample = None
        self.owned_key = key if ticket else None
        self.resume_target = 0
        self.resume_until = 0
        if not self.owned_key:
            return
        try:
            self.viewer = ticket.get("viewer", profiles.MAIN)
            profiles.directory(PROFILE, self.viewer)
            if profiles.active(PROFILE) != self.viewer:
                self.owned_key = None
                return
        except (OSError, ValueError):
            self.owned_key = None
            return
        entry = ticket.get("episode")
        if isinstance(entry, dict) and entry.get("section") == "series" and not self.viewer_is_child():
            self.series_skip = True
            if entry.get("next_q"):
                self.next_item = entry
            else:
                status = "confirmed final" if entry.get("next_status") == "none" else "metadata unavailable"
                xbmc.log("Hlemist.kino: series successor " + status, xbmc.LOGDEBUG)
            try:
                self.intro_marker = intro_markers.lookup(
                    profiles.personal_path(PROFILE, self.viewer, "intro-markers.json"),
                    entry.get("show_tmdb_id") or entry.get("tmdb_id"), entry.get("season"))
            except (OSError, ValueError):
                self.intro_marker = None
        else:
            xbmc.log("Hlemist.kino: playback claimed without next episode metadata", xbmc.LOGDEBUG)
        # Kodi may ignore StartOffset for resolved HTTP streams.
        try:
            matches = [i for i in load_items(self.viewer) if i.get("play_key") == self.owned_key]
            if len(matches) == 1:
                target = float(matches[0].get("position", 0) or 0)
                if target > 5:
                    self.resume_target = target
                    self.resume_until = time.time() + 20
                    self.try_resume()
        except Exception as exc:
            xbmc.log("Hlemist.kino resume: %s" % type(exc).__name__, xbmc.LOGWARNING)
        local_audio = False
        if ADDON.getSetting("auto_select_czsk_audio") != "false":
            try:
                audio = self.getAvailableAudioStreams() or []
                index = _best_czsk_track(audio)
                if index is not None:
                    self.setAudioStream(index)
                    local_audio = True
                    xbmc.log("Hlemist.kino: automaticky vybrán CZ/SK zvuk (%s)." % audio[index], xbmc.LOGINFO)
            except Exception as exc:
                xbmc.log("Hlemist.kino audio selection: %s" % safe_error(exc), xbmc.LOGDEBUG)
        if ADDON.getSetting("auto_select_czsk_subtitles") == "true":
            try:
                # Respect Kodi and manual/forced subtitles on dubbed playback.
                if local_audio or _czsk_track_rank(xbmc.getInfoLabel("VideoPlayer.AudioLanguage")) is not None:
                    return
                subtitles = self.getAvailableSubtitleStreams() or []
                index = _best_czsk_track(subtitles)
                if index is not None:
                    self.setSubtitleStream(index)
                    self.showSubtitles(True)
                    xbmc.log("Hlemist.kino: automaticky vybrány CZ/SK titulky (%s)." % subtitles[index], xbmc.LOGINFO)
            except Exception as exc:
                xbmc.log("Hlemist.kino subtitle selection: %s" % safe_error(exc), xbmc.LOGDEBUG)

    def try_resume(self):
        if not self.resume_target:
            return False
        if time.time() > self.resume_until:
            self.resume_target = 0
            return False
        try:
            if playback.media_key(self.getPlayingFile()) != self.owned_key:
                return True
            target = self.resume_target
            if self.getTime() >= target - 3:
                self.resume_target = 0
                return False
            if self.getTotalTime() > target:
                self.seekTime(target)
        except Exception:
            pass
        return True

    def onPlayBackError(self):
        self.offline_ended = False
        self.offline_end_seq = getattr(self, 'offline_end_seq', 0) + 1
        self._dispose_intro()
        self._dispose_dialog()
        # Never treat a network/player error as a completed episode.
        owned = self.owned_key
        try:
            self.capture(force=True, failed=True)
        except Exception as exc:
            xbmc.log("Hlemist.kino error progress: " + type(exc).__name__, xbmc.LOGWARNING)
        self.pending_rating = None
        self.last_owned_sample = None
        self.owned_key = None
        self.next_item = None
        self.next_launch = None
        if self.viewer_is_child():
            xbmcgui.Dialog().notification("Dětské kino", "Přehrávání selhalo. Požádej rodiče o kontrolu.")
            return
        if owned:
            matches = [i for i in load_items(self.viewer) if i.get("play_key") == owned]
            if len(matches) == 1:
                item = matches[0]
                src = item.get("src", "")
                now = time.time()
                self.retry_history = {k: v for k, v in self.retry_history.items() if now - v < 600}
                if src and src not in self.retry_history and item.get("position", 0) > 5:
                    self.retry_history[src] = now
                    self.retry_item = item
                    self.retry_at = now + 5
                    return
                self.offer_recovery(item)
            else:
                xbmcgui.Dialog().notification("Hlemist.kino", "Přehrávání selhalo. Zkus Pokračovat ve sledování.", xbmcgui.NOTIFICATION_WARNING, 5000)

    def viewer_is_child(self):
        try:
            return profiles.is_child(profiles.load(PROFILE), self.viewer)
        except (OSError, ValueError):
            return True

    def viewer_current(self):
        try:
            return profiles.active(PROFILE) == self.viewer
        except (OSError, ValueError):
            return False

    def offer_recovery(self, item):
        if self.viewer_current() and not self.viewer_is_child() and item.get("q") and xbmcgui.Dialog().yesno("Hlemist.kino", "Přehrávání selhalo. Vyhledat jiný zdroj stejného titulu?"):
            query = {k: item[k] for k in ("q", "section", "name", "tmdb_id", "show_tmdb_id", "show_name", "search_name", "show_year", "season", "episode", "next_q", "next_name", "next_season", "next_episode") if k in item}
            query.update(action="search", _viewer=self.viewer)
            xbmc.executebuiltin("ActivateWindow(Videos,plugin://plugin.video.hlemistkino/?%s,return)" % urllib.parse.urlencode(query))

    def retry_pending(self):
        if not self.retry_item or time.time() < self.retry_at:
            return
        item = self.retry_item
        self.retry_item = None
        if self.isPlaying() or not self.viewer_current() or self.viewer_is_child():
            return
        query = {k: item[k] for k in ("src", "name", "section", "q", "tmdb_id", "show_tmdb_id", "show_name", "search_name", "show_year", "season", "episode", "next_q", "next_name", "next_season", "next_episode") if k in item}
        query.update(action="play", resume="1", recovery="1", _viewer=self.viewer)
        host = urllib.parse.urlsplit(item["src"]).hostname or ""
        if "fastshare" in host.lower():
            query["refresh_fs"] = "1"
        xbmc.executebuiltin("PlayMedia(plugin://plugin.video.hlemistkino/?%s)" % urllib.parse.urlencode(query))

    def onPlayBackStopped(self):
        self.offline_ended = False
        self.offline_end_seq = getattr(self, 'offline_end_seq', 0) + 1
        self._dispose_intro()
        self._dispose_dialog()
        self.retry_item = None
        explicit_next = bool(self.next_completed_key)
        completed = None
        try:
            completed = self.capture(force=True, stopped=True)
        except Exception as exc:
            xbmc.log("Hlemist.kino stop progress: " + type(exc).__name__, xbmc.LOGWARNING)
        if completed and not explicit_next and not self.next_launch:
            self.queue_rating(completed)
        self.next_completed_key = None
        self.last_owned_sample = None
        self.next_item = None
        self.owned_key = None

    def onPlayBackEnded(self):
        self.offline_ended = True
        self.offline_end_seq = getattr(self, 'offline_end_seq', 0) + 1
        self._dispose_intro()
        self._dispose_dialog()
        completed = None
        try:
            completed = self.capture(force=True, ended=True)
        except Exception as exc:
            xbmc.log("Hlemist.kino end progress: " + type(exc).__name__, xbmc.LOGWARNING)
        if completed and not self.next_completed_key and not self.next_launch:
            self.queue_rating(completed)
        self.next_completed_key = None
        self.last_owned_sample = None
        self.next_item = None
        self.owned_key = None

    def capture(self, force=False, ended=False, failed=False, stopped=False):
        if not self.owned_key:
            return
        if self.resume_target and not force and self.try_resume():
            return
        now = time.time()
        # Save often enough that a Kodi crash or power-off loses little progress.
        if not force and now - self.last_save < 5:
            return
        self.last_save = now
        playing = ""
        try:
            playing = self.getPlayingFile().split("|", 1)[0]
            if not playing:
                raise RuntimeError("no current file")
            pos = float(self.getTime())
            total = float(self.getTotalTime())
        except Exception:
            # At stop/end Kodi may already have released its player state.
            # Only reuse a recent sample that was matched to this add-on.
            sample = self.last_owned_sample
            if (not force or not sample or now - sample[3] > 15
                    or (playing and playback.media_key(playing) != playback.media_key(sample[0]))):
                return
            playing, pos, total, _ = sample

        playing_norm = _clean_url(playing)
        items = load_items(self.viewer)
        candidates = []
        active_key = playback.media_key(playing)
        if active_key != self.owned_key:
            return
        for item in items:
            if item.get("play_key"):
                if active_key and item["play_key"] == active_key:
                    candidates.append(item)
                continue
            source = item.get("play_src") or item.get("src") or ""
            source_norm = _clean_url(source)
            if source_norm and source_norm == playing_norm:
                candidates.append(item)

        # Only accept a relaxed unique match. Never attach progress to an
        # arbitrary item when two provider entries share a similar URL.
        if not candidates and playing_norm:
            for item in items:
                if item.get("play_key"):
                    continue
                source_norm = _clean_url(item.get("play_src") or "")
                if source_norm and (
                    playing_norm.endswith(source_norm) or source_norm.endswith(playing_norm)
                ):
                    candidates.append(item)

        if len(candidates) != 1:
            self.last_owned_sample = None
            return

        self.last_owned_sample = (playing, pos, total, now)
        match = candidates[0]
        next_key = getattr(self, "next_completed_key", None)
        explicit_next = bool(stopped and next_key and next_key == (self.session, self.owned_key))
        completed = not failed and (ended or explicit_next or (stopped and total > 0 and pos >= total * 0.92))
        original = dict(match)
        if completed:
            if save_items([], self.viewer, original=original, completed=match):
                return dict(match)
        elif total > 0 and not (failed and pos < 5 and match.get("position", 0) > 5):
            match["position"] = int(pos)
            match["total"] = int(total)
            match["updated"] = now
            save_items([match], self.viewer, original=original)
        return None

    def queue_rating(self, item):
        if item.get("section") != "movies":
            return
        if (ADDON.getSetting("show_csfd") == "false" or ADDON.getSetting("csfd_after_playback") != "true") or not self.viewer_current() or self.viewer_is_child():
            return
        title = rating_offer.title_query(item)
        if title:
            now = time.monotonic()
            self.pending_rating = (self.session, self.viewer, title, now + 1.0, now + 30.0)

    def tick_rating(self):
        pending = self.pending_rating
        if not pending:
            return
        session, viewer, title, ready, deadline = pending
        now = time.monotonic()
        if (now >= deadline or session != self.session or viewer != self.viewer or
                not self.viewer_current() or self.viewer_is_child() or self.next_launch or
                (ADDON.getSetting("show_csfd") == "false" or ADDON.getSetting("csfd_after_playback") != "true")):
            self.pending_rating = None
            return
        # The stop/end callback can precede Kodi leaving playback by a fraction of a second.
        if now < ready:
            return
        if self.isPlaying():
            self.pending_rating = None
            return
        if (self.next_dialog or xbmc.getCondVisibility("Window.IsActive(fullscreenvideo)") or
                xbmc.getCondVisibility("System.HasModalDialog")):
            return
        # Claim once before opening a dialog, and re-check ownership after the response.
        self.pending_rating = None
        if xbmcgui.Dialog().yesno("Ohodnotit na ČSFD", "Otevřít QR kód pro vyhledání titulu na ČSFD?\n" + title,
                                  yeslabel="QR kód", nolabel="Přeskočit"):
            if (self.session == session and self.viewer == viewer and self.viewer_current() and
                    not self.viewer_is_child() and not self.isPlaying() and not self.next_launch):
                xbmc.executebuiltin("RunPlugin(%s)" % rating_offer.plugin_url(title, viewer))

    def _video_sample(self):
        key = self.owned_key
        if not key:
            return None
        try:
            if not self.isPlayingVideo() or playback.media_key(self.getPlayingFile()) != key:
                return None
            pos, total = float(self.getTime()), float(self.getTotalTime())
            if not math.isfinite(pos) or not math.isfinite(total) or not 0 <= pos < total:
                return None
            return pos, total
        except (RuntimeError, ValueError, TypeError):
            return None

    def _dispose_dialog(self, cancel=True):
        dialog, self.next_dialog = self.next_dialog, None
        self.next_dialog_session = None
        try:
            if dialog and cancel and not dialog.closed:
                dialog.cancel()
        except Exception as exc:
            xbmc.log("Hlemist.kino next dialog cleanup: " + type(exc).__name__, xbmc.LOGWARNING)
        return dialog

    def _close_intro_dialog(self):
        dialog, self.intro_dialog = self.intro_dialog, None
        self.intro_session = None
        if dialog and not dialog.closed:
            dialog.cancel()
        return dialog

    def _dispose_intro(self):
        try:
            self._close_intro_dialog()
        except Exception:
            pass
        try:
            intro_osd.clear(xbmcgui.Window(intro_osd.WINDOW))
        except Exception:
            pass

    def tick_intro(self):
        """Publish timeline marks and offer one small explicit skip per playback."""
        if (not self.series_skip or self.resume_target or
                ADDON.getSetting("skip_intro_prompt") == "false" or
                not self.viewer_current() or self.viewer_is_child()):
            self._dispose_intro()
            return
        sample = self._video_sample()
        if not sample:
            self._dispose_intro()
            return
        pos, total = sample
        kind = "intro" if self.intro_marker else "manual"
        record = intro_osd.data(self.intro_marker, pos, total, self.viewer, self.owned_key)
        intro_osd.publish(xbmcgui.Window(intro_osd.WINDOW), record)
        if ADDON.getSetting("intro_small_dialog") == "false":
            self._close_intro_dialog()
            return
        eligible = bool(record and record["available"])
        if not self.intro_marker and total >= 300 and 10 <= pos <= 120 and pos + 60 < total * .5:
            eligible = True
        # Reserve the final minute for the next-episode prompt. A generic
        # end jump must never cover or pre-empt that prompt.
        has_next = bool(self.next_item and ADDON.getSetting("next_episode_prompt") != "false")
        if not has_next and total >= 300 and 3 < total - pos <= 60:
            kind, eligible = "credits", True
        if self.intro_dialog:
            if self.intro_session != self.session or self.skip_kind != kind or not eligible:
                self._close_intro_dialog()
                return
            if self.intro_dialog.closed:
                dialog = self._close_intro_dialog()
                if dialog.accepted and self.viewer_current() and not self.viewer_is_child():
                    fresh = self._video_sample()
                    if fresh:
                        target = None
                        if kind == "intro":
                            target = intro_osd.target(record, self.viewer, self.owned_key, *fresh)
                        elif kind == "manual" and 10 <= fresh[0] <= 120 and fresh[0]+60 < fresh[1]*.5:
                            target = fresh[0]+60
                        elif kind == "credits" and 3 < fresh[1]-fresh[0] <= 60:
                            target = fresh[1]-1
                        if target is not None:
                            self.seekTime(target)
                return
            return
        if ((self.credits_shown if kind == "credits" else self.intro_shown) or not eligible or self.next_dialog or self.next_launch or
                not xbmc.getCondVisibility("Window.IsActive(fullscreenvideo)") or
                xbmc.getCondVisibility("Window.IsVisible(videoosd)")):
            return
        attempts = "credits_attempts" if kind == "credits" else "intro_attempts"
        if getattr(self, attempts, 0) >= 3:
            return
        setattr(self, attempts, getattr(self, attempts, 0) + 1)
        try:
            from resources.lib.intro_dialog import IntroDialog
            self.intro_dialog = IntroDialog({"intro": "Přeskočit intro  »", "manual": "Posunout o 60 s  »", "credits": "Na konec videa  »"}[kind])
            self.skip_kind = kind
            self.intro_session = self.session
            self.intro_dialog.show()
            if kind == "credits":
                self.credits_shown = True
            else:
                self.intro_shown = True
        except Exception as exc:
            self._close_intro_dialog()
            xbmc.log("Hlemist.kino intro dialog: %s" % type(exc).__name__, xbmc.LOGWARNING)

    def tick_next_episode(self):
        """One short service tick, independent of progress and end callbacks."""
        if (ADDON.getSetting("next_episode_prompt") == "false" or
                not self.viewer_current() or self.viewer_is_child()):
            self.next_launch = None
            self.next_completed_key = None
            self._dispose_dialog()
            return
        if self.next_launch:
            generation, deadline, ready, item = self.next_launch
            now = time.monotonic()
            if generation != self.session:
                self.next_launch = None
                self.next_completed_key = None
            elif not self.isPlaying() and now >= ready:
                # Wait until Kodi has actually left fullscreen video.
                if now < deadline and xbmc.getCondVisibility("Window.IsActive(fullscreenvideo)"):
                    return
                self.next_launch = None
                try:
                    self.open_next_episode(item)
                except Exception:
                    xbmcgui.Dialog().notification("Hlemist.kino", "Výběr dalšího dílu se nepodařilo otevřít.")
                    raise
            elif now >= deadline:
                self.next_launch = None
                self.next_completed_key = None
                xbmc.log("Hlemist.kino: next episode navigation timed out", xbmc.LOGWARNING)
                xbmcgui.Dialog().notification("Hlemist.kino", "Video se nezastavilo. Vyber další díl ručně.", time=5000)
            return
        # The next-episode prompt takes priority over an optional end jump.
        if self.intro_dialog:
            if self.skip_kind == "credits" and self.next_item:
                self._close_intro_dialog()
            else:
                return
        item = self.next_item
        sample = self._video_sample() if item or self.next_dialog else None
        if item and not sample and not getattr(self,"next_sample_warned",False):
            self.next_sample_warned = True
            xbmc.log("Hlemist.kino next episode: waiting for valid playback time/identity",xbmc.LOGDEBUG)
        if self.next_dialog:
            if self.next_dialog_session != self.session:
                self._dispose_dialog()
                return
            if self.next_dialog.closed:
                dialog = self._dispose_dialog(cancel=False)
                # A stale Yes after stop/error/profile change must never open another video.
                self.next_prompt_shown = True
                if dialog.accepted and item:
                    try:
                        owns_stream = bool(self.owned_key and self.isPlaying() and
                                           playback.media_key(self.getPlayingFile()) == self.owned_key)
                    except Exception:
                        owns_stream = False
                    if not owns_stream:
                        return
                    now = time.monotonic()
                    self.next_launch = (self.session, now + NEXT_SWITCH_TIMEOUT, now + 0.35, dialog.episode)
                    # A cosmetic notification must never block the playback transition.
                    self.next_completed_key = (self.session, self.owned_key)
                    try:
                        self.stop()
                    except Exception:
                        self.next_completed_key = None
                        self.next_launch = None
                        raise
                    try:
                        xbmc.log("Hlemist.kino next episode: Yes accepted; stop requested", xbmc.LOGINFO)
                        xbmcgui.Dialog().notification("Hlemist.kino", "Otevírám výběr zdroje pro další díl…", time=2000)
                    except Exception:
                        pass
                return
            if not sample or not item:
                self._dispose_dialog()
                # Buffering can briefly remove a time sample. Only automatic
                # disposal may re-arm; a closed explicit Yes/No is handled above.
                if item:
                    self.next_prompt_shown = False
                    self.next_retry_at = time.monotonic() + NEXT_DIALOG_RETRY_SECONDS
                return
            if sample[1] - sample[0] > min(NEXT_LEAD_SECONDS, sample[1] * 0.25) + 10:
                self._dispose_dialog()
                self.next_prompt_shown = False
                self.next_attempts = 0
                self.next_retry_at = 0.0
            return
        if not item or not sample or self.next_prompt_shown:
            return
        pos, total = sample
        if total < 90 or total - pos > min(NEXT_LEAD_SECONDS, total * 0.25):
            if total >= 90 and total - pos > min(NEXT_LEAD_SECONDS, total * 0.25) + 10:
                self.next_attempts = 0
                self.next_retry_at = 0.0
            return
        now = time.monotonic()
        if getattr(self, "next_attempts", 0) >= NEXT_DIALOG_MAX_ATTEMPTS or now < getattr(self, "next_retry_at", 0):
            return
        self.next_attempts = getattr(self, "next_attempts", 0) + 1
        try:
            from resources.lib.next_episode_dialog import NextEpisodeDialog
            self.next_dialog = NextEpisodeDialog(item.get("next_name") or "Následující epizoda",
                                                  question="Vybrat další epizodu?")
            self.next_dialog.episode = dict(item)
            self.next_dialog_session = self.session
            self.next_dialog.show()
            # Mark as shown only after the actual window opens.
            self.next_prompt_shown = True
            xbmc.log("Hlemist.kino: next episode offered during playback (%ds left)" % (total - pos), xbmc.LOGINFO)
        except Exception as exc:
            self.next_prompt_shown = False
            self.next_retry_at = now + NEXT_DIALOG_RETRY_SECONDS
            try:
                self._dispose_dialog()
            except Exception:
                self.next_dialog = None
            xbmc.log("Hlemist.kino next episode dialog: %s" % type(exc).__name__, xbmc.LOGWARNING)

    def open_next_episode(self, item):
        """Open the existing source-selection directory, never auto-play."""
        ticket = str(time.monotonic())
        next_name = item.get("next_name") or "Následující epizoda"
        query = urllib.parse.urlencode({
            "action": "search", "_viewer": self.viewer, "q": item.get("next_q", ""),
            "files": "1", "next_transition": "1", "transition_id": ticket,
            "section": "series", "name": next_name,
            "show_tmdb_id": item.get("show_tmdb_id") or item.get("tmdb_id", ""),
            "season": item.get("next_season", 0), "episode": item.get("next_episode", 0),
            "show_name": item.get("show_name", ""), "search_name": item.get("search_name", ""), "show_year": item.get("show_year", "")
        })
        url = "plugin://plugin.video.hlemistkino/?" + query
        if xbmc.getCondVisibility("Window.IsActive(videos)"):
            xbmc.executebuiltin('Container.Update("%s")' % url)
        else:
            xbmc.executebuiltin('ActivateWindow(Videos,"%s",return)' % url)
        self.navigation_check = (self.session, ticket, url, time.monotonic() + 3, False)

    def verify_navigation(self):
        check = getattr(self, "navigation_check", None)
        if not check:
            return
        session, ticket, url, due, retried = check
        if time.monotonic() < due:
            return
        self.navigation_check = None
        if (session != self.session or self.isPlaying() or not self.viewer_current()
                or self.viewer_is_child() or self.next_launch
                or xbmcgui.Window(10000).getProperty("HK.NextEntered") == ticket):
            return
        if not retried and xbmc.getCondVisibility("Window.IsActive(videos)"):
            self.navigation_check = (session, ticket, url, time.monotonic() + 5, True)
            xbmc.executebuiltin('Container.Update("%s",replace)' % url)
        else:
            xbmcgui.Dialog().notification("Hlemist.kino", "Výběr zdroje se neotevřel. Vyber díl ze seznamu epizod.")


def run():
    player = Player()
    monitor = xbmc.Monitor()
    from resources.lib.startup_update import StartupUpdate
    updater = StartupUpdate(xbmc)
    import threading
    import news_service
    news_thread = threading.Thread(target=news_service.run, name="HlemistNews", daemon=True)
    news_thread.start()
    offline = None
    try:
        from resources.lib.offline_service import OfflineRuntime
        offline = OfflineRuntime(PROFILE, player, monitor, xbmc)
        offline.start()
    except Exception as exc:
        xbmc.log("Hlemist.kino offline startup: " + type(exc).__name__, xbmc.LOGWARNING)
        offline = None
    xbmc.log("Hlemist.kino progress service started", xbmc.LOGINFO)
    try:
        while not monitor.abortRequested():
            try:
                if player.isPlaying() and not player.owned_key:
                    player.attach_current()
            except Exception as exc:
                xbmc.log("Hlemist.kino attach tick: " + type(exc).__name__, xbmc.LOGWARNING)
            for name, tick in (("next", player.tick_next_episode), ("navigation", player.verify_navigation),
                               ("intro", player.tick_intro), ("rating", player.tick_rating),
                               ("offline", offline.tick if offline else lambda: None),
                               ("update", lambda: updater.tick() if not offline or not offline.is_busy() else None)):
                if monitor.abortRequested():
                    break
                try:
                    tick()
                except Exception as exc:
                    xbmc.log("Hlemist.kino %s tick: %s" % (name, type(exc).__name__), xbmc.LOGWARNING)
            if monitor.abortRequested():
                break
            try:
                if player.isPlaying():
                    player.capture()
            except Exception as exc:
                xbmc.log("Hlemist.kino progress tick: " + type(exc).__name__, xbmc.LOGWARNING)
            if monitor.abortRequested():
                break
            try:
                player.retry_pending()
            except Exception as exc:
                xbmc.log("Hlemist.kino recovery tick: " + type(exc).__name__, xbmc.LOGWARNING)
            if monitor.waitForAbort(0.2 if player.next_dialog or player.next_launch or player.intro_dialog else 1):
                break
    finally:
        if offline:
            try:
                offline.close()
            except Exception as exc:
                xbmc.log("Hlemist.kino offline shutdown: " + type(exc).__name__, xbmc.LOGWARNING)
        for name, cleanup in (("intro", player._dispose_intro),
                              ("dialog", player._dispose_dialog),
                              ("progress", lambda: player.capture(force=True)),
                              ("news", lambda: news_thread.join(timeout=2))):
            try:
                cleanup()
            except Exception as exc:
                xbmc.log("Hlemist.kino %s shutdown: %s" % (name, type(exc).__name__), xbmc.LOGWARNING)


if __name__ == "__main__":
    run()

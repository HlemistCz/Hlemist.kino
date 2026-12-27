# Historické kontroly 0.5.2.19 a 0.5.2.20

Obě verze mají shodných 55 PASS a 28 FAIL ze 83 starších kontrol. ERROR znamená chybu při provádění testu, FAIL nesplnění jeho tvrzení. Ani jedno není PASS.

- Intro (16) – 14 testů používá simulaci bez series_skip, další očekávání se týkají původního umístění nastavení a dialogu. Ověření v Kodi zůstává otevřené.
- Staré návody profilů (2) hledají věty o dříve neaktivních funkcích.
- Reverse audit (7) a stabilita 0.4.9.3 (3) kontrolují starší počty akcí a nastavení, někde chybí funkce _page_number v simulaci. Některé kontroly očekávají reprodukci původní chyby. Záznamy ponecháváme k porovnání.

| ID testu | .19 | .20 |
|---|---|---|
| test_intro.Intro.test_child_no_seek | ERROR | ERROR |
| test_intro.Intro.test_declined_no_seek | ERROR | ERROR |
| test_intro.Intro.test_disabled_no_seek | ERROR | ERROR |
| test_intro.Intro.test_outside_intro_no_seek | ERROR | ERROR |
| test_intro.Intro.test_resume_no_seek | ERROR | ERROR |
| test_intro.Intro.test_seek_only_after_accept | ERROR | ERROR |
| test_intro.Intro.test_stale_session_no_seek | ERROR | ERROR |
| test_intro_osd.Intro.test_child_no_markers | ERROR | ERROR |
| test_intro_osd.Intro.test_disabled_no_markers | ERROR | ERROR |
| test_intro_osd.Intro.test_outside_intro_retains_markers_but_disables_skip | ERROR | ERROR |
| test_intro_osd.Intro.test_resume_clears_markers | ERROR | ERROR |
| test_intro_osd.Intro.test_service_never_seeks_and_publishes_range | ERROR | ERROR |
| test_intro_visibility_0495.Visibility.test_episode_view_calls_setup | FAIL | FAIL |
| test_intro_visibility_0495.Visibility.test_retry_after_dialog_exception | ERROR | ERROR |
| test_intro_visibility_0495.Visibility.test_retry_bounded_and_no_marker_no_seek | ERROR | ERROR |
| test_intro_visibility_0495.Visibility.test_setup_visible_without_marker_and_with_marker | ERROR | ERROR |
| test_profile_ui.UI.test_help | FAIL | FAIL |
| test_profile_ui_482.UI.test_help | FAIL | FAIL |
| test_reverse_audit.ReproducedFindings.test_finding_christmas_partition_unlinked | ERROR | ERROR |
| test_reverse_audit.ReproducedFindings.test_finding_empty_ranked_page_stops_pagination | ERROR | ERROR |
| test_reverse_audit.ReproducedFindings.test_finding_movie_country_options_missing | FAIL | FAIL |
| test_reverse_audit.ReproducedFindings.test_finding_mylist_drops_identity_and_season_navigation | FAIL | FAIL |
| test_reverse_audit.ReproducedFindings.test_finding_ranking_disabled_by_display_switch | ERROR | ERROR |
| test_reverse_audit.VerifiedPaths.test_direct_menu_routes_dispatch | FAIL | FAIL |
| test_reverse_audit.VerifiedPaths.test_settings_ids_for_literal_calls | FAIL | FAIL |
| test_stability_0493.FixedPaths.test_ranked_catalog_display_off_and_empty_page_still_paginates | ERROR | ERROR |
| test_stability_0493.VerifiedPaths.test_direct_menu_routes_dispatch | FAIL | FAIL |
| test_stability_0493.VerifiedPaths.test_settings_ids_for_literal_calls | FAIL | FAIL |

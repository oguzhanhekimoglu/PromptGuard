# PromptGuard — Gereksinim İzlenebilirlik Matrisi

> Bu dosya otomatik üretilir, elle düzenlemeyin:
> `uv run pytest --collect-only -q -m "live or not live" --traceability <dosya>`

| Gereksinim | Açıklama | Öncelik / Hedef | Test sayısı | Doğrulama | Durum |
|---|---|---|---|---|---|
| FR-01 | Sistem, sağlayıcı ayarlarını, prompt şablonlarını, varsayılanları ve … | M | 4 | `TestValidSuite::test_effective_variant_defaults_to_default_model`, `TestValidSuite::test_load_from_file` (+2) | ✅ |
| FR-02 | Sistem, suite dosyasını çalıştırmadan önce bir şemaya göre doğrulamal… | M | 20 | `TestValidate::test_invalid_suite_exit_code_and_message`, `TestJsonSchema::test_invalid_schema_is_rejected_at_load_time` (+18) | ✅ |
| FR-03 | promptguard validate <dosya> komutu, LLM çağırmadan yalnızca doğrulam… | M | 13 | `TestValidate::test_invalid_suite_exit_code_and_message`, `TestValidate::test_missing_file` (+11) | ✅ |
| FR-04 | Suite içindeki varsayılan değerler (defaults), test durumu düzeyinde … | S | 2 | `TestRepeat::test_case_level_overrides_defaults`, `TestValidSuite::test_effective_variant_defaults_to_default_model` | ✅ |
| FR-05 | Test durumları etiketlenebilmeli (tags) ve --tag / --filter ile alt k… | S | 5 | `TestRun::test_tag_and_filter`, `TestSelection::test_by_name_case_insensitive` (+3) | ✅ |
| FR-06 | Prompt'lar değişken içeren şablonlar olarak tanımlanabilmeli; test du… | M | 3 | `TestBasicRun::test_request_contains_rendered_prompt_model_and_options`, `test_renders_variables` (+1) | ✅ |
| FR-07 | Şablonda kullanılan ancak test durumunda tanımlanmamış bir değişken, … | M | 6 | `test_template_errors_are_exact`, `test_variables_in_files_are_checked` (+4) | ✅ |
| FR-08 | Prompt'lar sistem mesajı ve kullanıcı mesajı olarak ayrı tanımlanabil… | S | 2 | `TestBasicRun::test_request_contains_rendered_prompt_model_and_options`, `TestConsistencyChecks::test_system_prompt_variables_are_checked` | ✅ |
| FR-09 | Prompt şablonu harici bir dosyadan (file: prompts/x.txt) okunabilmeli… | C | 4 | `test_bad_references_name_the_field[''-prompts\\.p\\.system\\.file: must be a path]`, `test_bad_references_name_the_field[3-prompts\\.p\\.system\\.file: must be a path]` (+2) | ✅ |
| FR-10 | Sistem, Ollama HTTP API'si üzerinden belirtilen modele istek gönderip… | M | 3 | `test_generate_sends_chat_request_and_parses_reply`, `test_generate` (+1) | ✅ |
| FR-11 | Model parametreleri (temperature, seed, top_p, num_predict) suite'ten… | M | 2 | `test_generate_forwards_model_options`, `TestBasicRun::test_request_contains_rendered_prompt_model_and_options` | ✅ |
| FR-12 | Geçici hatalarda (bağlantı hatası, HTTP 5xx, zaman aşımı) üstel bekle… | M | 3 | `test_client_errors_are_not_retried`, `test_gives_up_after_max_retries` (+1) | ✅ |
| FR-13 | Ollama sunucusuna ulaşılamıyorsa veya model yüklü değilse, testler ba… | M | 4 | `TestRun::test_unreachable_provider_exits_three`, `TestCheckModels::test_all_installed` (+2) | ✅ |
| FR-14 | Sağlayıcılar ortak bir arayüzü uygulamalı; yeni bir sağlayıcı mevcut … | M | 2 | `test_adapters_implement_the_ports`, `test_factory_builds_configured_provider` | ✅ |
| FR-15 | Metin kontrolleri: equals, contains, icontains (büyük/küçük harf duya… | M | 31 | `TestContainsFamily::test_contains_is_case_sensitive`, `TestContainsFamily::test_empty_needle_is_rejected` (+29) | ✅ |
| FR-16 | Uzunluk kontrolleri: min_length, max_length (karakter). | M | 8 | `TestLength::test_length_ignores_surrounding_whitespace`, `TestLength::test_max_length_boundaries[4-True]` (+6) | ✅ |
| FR-17 | Yapısal kontroller: is_json (geçerli JSON) ve json_schema (JSON Schem… | M | 24 | `test_json_is_found_inside_prose[List: [1, 2] done-expected1]`, `test_json_is_found_inside_prose[Sure: {"a": [1]} Bye-expected0]` (+22) | ✅ |
| FR-18 | Performans kontrolü: latency — yanıt süresi belirtilen milisaniyeyi a… | S | 4 | `TestLatency::test_boundaries[1000.0-True]`, `TestLatency::test_boundaries[1001.0-False]` (+2) | ✅ |
| FR-19 | Anlamsal benzerlik: similar — çıktı ile beklenen metin arasındaki emb… | M | 12 | `test_embed`, `test_embeddings_rank_paraphrase_higher` (+10) | ✅ |
| FR-20 | LLM-as-judge: judge — hakem model, çıktıyı verilen rubriğe göre 1–5 a… | M | 20 | `TestJudge::test_acceptance_low_score_shows_score_and_reason`, `TestJudge::test_missing_judge_is_an_error` (+18) | ✅ |
| FR-21 | Her kontrol not ile tersine çevrilebilmelidir (ör. not: true). | C | 1 | `test_not_inverts_result_and_reason` | ✅ |
| FR-22 | Her kontrol sonucu; geçti/kaldı bilgisini, varsa sayısal skoru ve ins… | M | 6 | `TestReasons::test_clip_keeps_the_limit`, `TestReasons::test_failure_reasons_describe_the_first_failing_attempt` (+4) | ✅ |
| FR-23 | Yeni kontrol türleri, bir kayıt (registry) mekanizması ile mevcut kod… | S | 4 | `test_all_built_in_types_registered`, `test_name_clash_is_rejected` (+2) | ✅ |
| FR-24 | promptguard run <dosya> komutu tüm test durumlarını çalıştırmalıdır. | M | 15 | `TestRun::test_baseline_detects_regression`, `TestRun::test_failing_suite_exits_one` (+13) | ✅ |
| FR-25 | Tekrarlı çalıştırma: Her test durumu repeat: n kez çalıştırılabilmeli… | M | 7 | `TestRepeat::test_case_level_overrides_defaults`, `TestRepeat::test_pass_rate_against_threshold[000-0.0-0.0-passed]` (+5) | ✅ |
| FR-26 | Matris çalıştırma: Aynı testler birden çok model ve/veya prompt varya… | S | 8 | `test_matrix_runs_every_case_on_every_variant`, `TestVariants::test_duplicate_variants_rejected` (+6) | ✅ |
| FR-27 | Test durumları yapılandırılabilir eşzamanlılıkla (--concurrency, vars… | S | 1 | `test_concurrent_run_keeps_deterministic_order` | ✅ |
| FR-28 | Bir test durumunda oluşan beklenmeyen hata, diğer test durumlarının ç… | M | 4 | `TestErrorIsolation::test_assertion_crash_is_recorded`, `TestErrorIsolation::test_partial_errors_count_as_failed_attempts` (+2) | ✅ |
| FR-29 | Aynı istek (model + prompt + parametreler) için yanıtlar isteğe bağlı… | C | 18 | `test_cache_flag_reuses_replies`, `test_any_difference_is_a_miss[attempt]` (+16) | ✅ |
| FR-30 | Her çalıştırmanın sonuçları, sürüm numaralı bir şemaya sahip JSON dos… | M | 4 | `TestRun::test_writes_all_reports`, `TestPersistence::test_not_a_result_file` (+2) | ✅ |
| FR-31 | promptguard compare <baseline.json> <current.json> komutu, test durum… | M | 20 | `TestCompare::test_alpha_fails_on_a_proven_regression`, `TestCompare::test_alpha_ignores_changes_that_may_be_chance` (+18) | ✅ |
| FR-32 | run komutu --baseline ile verildiğinde çalıştırma sonrası otomatik ka… | S | 1 | `TestRun::test_baseline_detects_regression` | ✅ |
| FR-33 | Terminalde renkli bir özet tablo (toplam, geçen, kalan, hata, süre) g… | M | 5 | `TestConsole::test_comparison`, `TestConsole::test_failure_reasons_are_listed` (+3) | ✅ |
| FR-34 | Tek dosyalık, harici bağımlılığı olmayan bir HTML rapor üretilebilmel… | M | 7 | `TestRun::test_writes_all_reports`, `TestHtml::test_comparison_section` (+5) | ✅ |
| FR-35 | CI araçlarının okuyabileceği JUnit XML raporu üretilebilmelidir (--ju… | M | 5 | `TestRun::test_writes_all_reports`, `TestJunit::test_control_characters_are_removed` (+3) | ✅ |
| FR-36 | CLI şu komutları sunmalıdır: run, validate, compare, init, --version,… | M | 4 | `TestGlobalOptions::test_help_lists_all_commands`, `TestGlobalOptions::test_module_entry_point_runs` (+2) | ✅ |
| FR-37 | Çıkış kodları: 0 tüm testler başarılı / regresyon yok; 1 başarısız te… | M | 3 | `TestRun::test_failing_suite_exits_one`, `TestRun::test_passing_suite_exits_zero` (+1) | ✅ |
| FR-38 | promptguard init komutu, çalıştırılabilir örnek bir suite dosyası olu… | S | 4 | `TestInit::test_creates_valid_suite`, `TestInit::test_does_not_overwrite_without_force` (+2) | ✅ |
| FR-39 | Sistem, OpenAI sohbet protokolünü konuşan sunucuları (LM Studio, vLLM… | S | 21 | `TestApiKey::test_a_pasted_key_is_not_a_variable_name`, `TestApiKey::test_key_is_read_from_the_environment` (+19) | ✅ |
| FR-40 | Raporlar varyant başına p50 / p95 gecikmeyi ve girdi / çıktı token to… | S | 13 | `test_run_records_every_attempt`, `test_token_totals_are_reported_everywhere` (+11) | ✅ |
| FR-41 | PR yorumu ve GitHub iş özeti için Markdown raporu üretilebilmelidir (… | S | 5 | `test_markdown_report_is_written`, `TestMarkdown::test_comparison_lists_changes_and_warnings` (+3) | ✅ |
| FR-42 | promptguard schema komutu, editörlerde otomatik tamamlama için suite … | S | 14 | `TestSchema::test_examples_match_the_schema[offline-demo-promptguard]`, `TestSchema::test_examples_match_the_schema[prompt-injection-promptguard]` (+12) | ✅ |
| FR-43 | Araç, başka depolarda tek adımla kullanılabilen bir GitHub Action ola… | C | 0 | CI `action` job (runs action.yml on the offline demo) | ✅ (araç) |
| FR-44 | --alpha verildiğinde yalnızca istatistiksel olarak anlamlı düşüşler r… | S | 22 | `TestCompare::test_alpha_fails_on_a_proven_regression`, `TestCompare::test_alpha_ignores_changes_that_may_be_chance` (+20) | ✅ |
| FR-45 | Karşılaştırma, her varyantın bütün testler üzerindeki toplam değişimi… | S | 15 | `TestSignificance::test_console`, `TestSignificance::test_html` (+13) | ✅ |
| FR-46 | Raporlar varyant geçme oranını %95 güven aralığıyla göstermelidir. | S | 8 | `TestWilson::test_higher_confidence_is_wider`, `TestWilson::test_impossible_counts[-1-3]` (+6) | ✅ |
| FR-47 | promptguard label komutu, bir insanın model cevaplarını 1-5 arası pua… | S | 18 | `TestCalibration::test_label_then_calibrate`, `TestCalibration::test_published_calibration_set_is_valid` (+16) | ✅ |
| FR-48 | promptguard calibrate komutu, bir veya daha çok hakem modelin insan p… | S | 21 | `TestCalibration::test_calibrate_without_scores_explains_what_to_do`, `TestCalibration::test_label_then_calibrate` (+19) | ✅ |
| FR-49 | Hakem kriteri (rubric) test değişkenlerini kullanabilmeli; eksik deği… | S | 3 | `TestRubricVariables::test_missing_variable_is_found_before_the_run`, `TestRubricVariables::test_valid_suite` (+1) | ✅ |
| FR-50 | run --history her sonucu zaman sıralı bir dosya adıyla klasörde birik… | S | 4 | `TestPanel::test_run_history_becomes_a_panel`, `TestHistoryFiles::test_names_sort_by_time_and_stay_portable` (+2) | ✅ |
| FR-51 | promptguard panel komutu; kayıtlı çalıştırmaların kalite grafiğini, i… | S | 18 | `test_a_link_opens_the_chosen_run_and_case`, `test_panel_renders_and_hostile_answers_stay_text` (+16) | ✅ |
| FR-52 | promptguard rank komutu, bir çalıştırmadaki varyantları ortalama geçm… | S | 11 | `TestRank::test_one_variant_cannot_be_ranked`, `TestRank::test_ranks_the_variants_of_a_run` (+9) | ✅ |
| FR-53 | Suite, seçilen metin değişkenlerinin yeniden yazılmış hâlleriyle de ç… | S | 20 | `test_variations_are_counted_and_reported`, `TestSuiteExpansion::test_a_test_can_replace_or_turn_off_the_default` (+18) | ✅ |
| FR-54 | Raporlar, yeniden yazılmış girdilerdeki başarıyı orijinalleriyle karş… | S | 8 | `test_rewritten_inputs_are_shown_next_to_their_originals`, `test_variations_are_counted_and_reported` (+6) | ✅ |
| FR-55 | Raporlar, hakem modelin harcadığı token toplamını test edilen modelle… | S | 9 | `test_judge_tokens_are_shown`, `test_judge_tokens_are_counted_even_for_unusable_replies[not a score]` (+7) | ✅ |
| FR-56 | Bir test, bir CSV veya JSONL tablosunun her satırı için ayrı bir test… | S | 19 | `test_a_table_needs_a_suite_file`, `test_every_row_becomes_a_test` (+17) | ✅ |
| FR-57 | Test, sorudan önceki sohbet geçmişini içerebilmelidir (history). Ceva… | S | 4 | `test_tool_calls_and_earlier_replies_are_shown`, `TestHistory::test_missing_variables_are_found_before_the_run` (+2) | ✅ |
| FR-58 | Araç çağrısı: Prompt'lar modele araç (fonksiyon) sunabilmeli; calls_t… | S | 18 | `test_tool_calls_and_earlier_replies_are_shown`, `test_calls_survive_the_cache_and_tools_are_part_of_the_key` (+16) | ✅ |
| FR-59 | promptguard plan komutu, model çağırmadan, farklı repeat değerlerinin… | S | 8 | `test_plan_marks_the_current_setting`, `test_case_power_equals_counting_every_outcome` (+6) | ✅ |
| FR-60 | run --failed-in SONUÇ, yalnızca önceki sonuçta geçemeyen testleri çal… | C | 1 | `test_failed_cases_can_be_run_again` | ✅ |
| FR-61 | Karşılaştırma, baseline'dan sonra değiştirilmiş testi (girdi, sohbet … | S | 13 | `test_a_new_expectation_is_not_a_regression[0.05]`, `test_a_new_expectation_is_not_a_regression[None]` (+11) | ✅ |
| FR-62 | Hatayla biten denemeler (zaman aşımı, bağlantı kopması, çalışmayan ha… | S | 8 | `test_a_busy_server_is_not_a_regression[0.05]`, `test_a_busy_server_is_not_a_regression[None]` (+6) | ✅ |
| NFR-01 | Tüm M öncelikli fonksiyonel gereksinimler en az bir otomatik testle d… | %100 | 0 | this matrix (every Must requirement has a test) | ✅ (araç) |
| NFR-02 | Deterministik kontroller, sabit girdiler için her zaman aynı sonucu ü… | %100 | 3 | `test_evaluation_is_deterministic`, `test_text_always_contains_itself` (+1) | ✅ |
| NFR-03 | Araç ek yükü (LLM süresi hariç) test durumu başına düşük olmalıdır. | < 20 ms / durum | 1 | `test_overhead_for_500_cases` | ✅ |
| NFR-04 | Sahte sağlayıcı ile 500 test durumluk bir suite hızlı tamamlanmalıdır. | < 10 s | 1 | `test_overhead_for_500_cases` | ✅ |
| NFR-05 | --concurrency 4 ile çalıştırma, gecikmeli sahte sağlayıcıda seri çalı… | ≥ 2.5× | 1 | `test_concurrency_speeds_up_slow_models` | ✅ |
| NFR-06 | Üretilen JUnit XML, GitHub Actions ve yaygın CI araçlarınca okunabilm… | Şemaya uygun | 4 | `TestJunit::test_control_characters_are_removed`, `TestJunit::test_model_output_in_system_out` (+2) | ✅ |
| NFR-07 | Sonuç JSON şeması sürümlenmeli; eski şema sürümüyle karşılaştırmada a… | — | 1 | `TestPersistence::test_other_schema_version_is_rejected_with_hint` | ✅ |
| NFR-08 | Yeni bir kullanıcı, kod veya yapılandırma yazmadan ilk başarılı testi… | ≤ 3 komut | 1 | `TestInit::test_onboarding_takes_three_commands_without_writing_code` | ✅ |
| NFR-09 | Tüm hata mesajları sorunu ve olası çözümü belirtmeli; Python yığın iz… | %100 | 2 | `TestRun::test_unexpected_error_is_summarised`, `TestValidate::test_invalid_suite_exit_code_and_message` | ✅ |
| NFR-10 | Tüm CLI komutları ve seçenekleri --help çıktısında açıklanmalıdır. | %100 | 6 | `TestGlobalOptions::test_every_command_has_help[compare]`, `TestGlobalOptions::test_every_command_has_help[init]` (+4) | ✅ |
| NFR-11 | Tek bir test durumundaki hata çalıştırmanın tamamını sonlandırmamalıd… | %100 | 5 | `test_a_crashing_assertion_keeps_what_was_measured`, `TestErrorIsolation::test_assertion_crash_is_recorded` (+3) | ✅ |
| NFR-12 | Geçici sağlayıcı hataları yeniden deneme ile tolere edilmelidir (FR-1… | 3 deneme | 2 | `test_retries_transient_failures_with_exponential_backoff`, `test_rate_limit_is_retried` | ✅ |
| NFR-13 | Kullanıcı Ctrl+C ile kesse bile o ana kadarki sonuçlar kaydedilmelidi… | — | 1 | `test_keyboard_interrupt_returns_partial_results` | ✅ |
| NFR-14 | YAML dosyaları yalnızca güvenli yükleyici (safe_load) ile okunmalı; d… | 0 ihlal | 5 | `test_suite_variables_cannot_inject_templates`, `test_yaml_tags_cannot_execute_code[!!python/name:os.system]` (+3) | ✅ |
| NFR-15 | HTML raporda model çıktıları HTML-kaçışlı (escape) gösterilmelidir; ç… | 0 ihlal | 3 | `test_html_report_escapes_model_output`, `test_markdown_report_neutralises_model_output` (+1) | ✅ |
| NFR-16 | LLM-as-judge'da test edilen çıktı, hakem prompt'unda sınırlayıcılarla… | Dokümante edilmiş test seti | 6 | `TestJudgeRequest::test_judge_is_deterministic_and_never_cached`, `TestJudgeRequest::test_message_layout` (+4) | ✅ |
| NFR-17 | Bağımlılıklarda bilinen yüksek/kritik güvenlik açığı bulunmamalıdır. | 0 | 0 | pip-audit (CI `security` job) | ✅ (araç) |
| NFR-18 | Statik güvenlik analizinde orta/yüksek seviye bulgu bulunmamalıdır. | 0 | 0 | bandit (CI `security` job) | ✅ (araç) |
| NFR-19 | Satır kapsamı (line coverage) | ≥ %85 | 0 | pytest-cov `fail_under = 85` (CI `test` job) | ✅ (araç) |
| NFR-20 | Dal kapsamı (branch coverage) | ≥ %80 | 0 | pytest-cov branch coverage (CI `test` job) | ✅ (araç) |
| NFR-21 | Çekirdek modüllerde mutasyon skoru | ≥ %70 | 0 | mutmut (CI `mutation` job) | ✅ (araç) |
| NFR-22 | Fonksiyon başına çevrimsel karmaşıklık (cyclomatic complexity) | ≤ 10 | 0 | radon / ruff C901 (CI `complexity` job) | ✅ (araç) |
| NFR-23 | Modül bakım yapılabilirlik indeksi | A (≥ 20) | 0 | radon mi (CI `complexity` job) | ✅ (araç) |
| NFR-24 | Statik tip denetimi (mypy --strict) | 0 hata | 0 | mypy --strict (CI `typecheck` job) | ✅ (araç) |
| NFR-25 | Lint ve biçimlendirme (ruff) | 0 ihlal | 0 | ruff check + ruff format (CI `lint` job) | ✅ (araç) |
| NFR-26 | Tüm genel (public) API'ler docstring içermelidir. | %100 | 0 | ruff pydocstyle rules (CI `lint` job) | ✅ (araç) |
| NFR-27 | Katmanlar arası bağımlılık kuralı (domain katmanı altyapıya bağımlı o… | 0 ihlal | 52 | `test_module_respects_layer_rules[promptguard.__main__]`, `test_module_respects_layer_rules[promptguard.application.calibrator]` (+50) | ✅ |
| NFR-28 | Windows, Linux ve macOS üzerinde çalışmalıdır. | 3 işletim sistemi | 0 | CI matrix: ubuntu / windows / macos | ✅ (araç) |
| NFR-29 | Python 3.11, 3.12 ve 3.13 sürümlerini desteklemelidir. | 3 sürüm | 0 | CI matrix: Python 3.11 / 3.12 / 3.13 | ✅ (araç) |
| NFR-30 | pip install / uv tool install ile tek komutta kurulabilmeli; ayrıca D… | — | 0 | CI `package` job (wheel install + Docker image) | ✅ (araç) |
| NFR-31 | API anahtarları suite dosyasına yazılmamalı, yalnızca ortam değişkeni… | 0 ihlal | 5 | `TestApiKey::test_a_pasted_key_is_not_a_variable_name`, `TestApiKey::test_key_is_read_from_the_environment` (+3) | ✅ |
| NFR-32 | Harici prompt dosyaları suite klasörünün dışına çıkamamalıdır (path t… | 0 ihlal | 3 | `test_tables_outside_the_suite_folder_are_refused`, `test_files_outside_the_suite_folder_are_refused[False]` (+1) | ✅ |
| NFR-33 | Sonuç panelinde model çıktısı yalnızca metin olarak gösterilmeli; içe… | 0 ihlal | 7 | `test_a_broken_link_falls_back_to_the_latest_run[#case=<img src=x>&variant=no]`, `test_a_broken_link_falls_back_to_the_latest_run[#run=99&suite=-1]` (+5) | ✅ |

**Kapsanan gereksinim:** 95 / 95

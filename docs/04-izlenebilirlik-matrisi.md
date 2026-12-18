# PromptGuard — Gereksinim İzlenebilirlik Matrisi

> Bu dosya otomatik üretilir, elle düzenlemeyin:
> `uv run pytest --collect-only -q -m "live or not live" --traceability <dosya>`

| Gereksinim | Açıklama | Öncelik / Hedef | Test sayısı | Doğrulama | Durum |
|---|---|---|---|---|---|
| FR-01 | Sistem, sağlayıcı ayarlarını, prompt şablonlarını, varsayılanları ve … | M | 4 | `TestValidSuite::test_effective_variant_defaults_to_default_model`, `TestValidSuite::test_load_from_file` (+2) | ✅ |
| FR-02 | Sistem, suite dosyasını çalıştırmadan önce bir şemaya göre doğrulamal… | M | 20 | `TestValidate::test_invalid_suite_exit_code_and_message`, `TestJsonSchema::test_invalid_schema_is_rejected_at_load_time` (+18) | ✅ |
| FR-03 | promptguard validate <dosya> komutu, LLM çağırmadan yalnızca doğrulam… | M | 5 | `TestValidate::test_invalid_suite_exit_code_and_message`, `TestValidate::test_missing_file` (+3) | ✅ |
| FR-04 | Suite içindeki varsayılan değerler (defaults), test durumu düzeyinde … | S | 2 | `TestRepeat::test_case_level_overrides_defaults`, `TestValidSuite::test_effective_variant_defaults_to_default_model` | ✅ |
| FR-05 | Test durumları etiketlenebilmeli (tags) ve --tag / --filter ile alt k… | S | 5 | `TestRun::test_tag_and_filter`, `TestSelection::test_by_name_case_insensitive` (+3) | ✅ |
| FR-06 | Prompt'lar değişken içeren şablonlar olarak tanımlanabilmeli; test du… | M | 3 | `TestBasicRun::test_request_contains_rendered_prompt_model_and_options`, `test_renders_variables` (+1) | ✅ |
| FR-07 | Şablonda kullanılan ancak test durumunda tanımlanmamış bir değişken, … | M | 4 | `TestConsistencyChecks::test_missing_template_variable_detected_at_load_time`, `TestConsistencyChecks::test_system_prompt_variables_are_checked` (+2) | ✅ |
| FR-08 | Prompt'lar sistem mesajı ve kullanıcı mesajı olarak ayrı tanımlanabil… | S | 2 | `TestBasicRun::test_request_contains_rendered_prompt_model_and_options`, `TestConsistencyChecks::test_system_prompt_variables_are_checked` | ✅ |
| FR-09 | Prompt şablonu harici bir dosyadan (file: prompts/x.txt) okunabilmeli… | C | 0 | not in v0.1 (Could) | ⏭ ertelendi |
| FR-10 | Sistem, Ollama HTTP API'si üzerinden belirtilen modele istek gönderip… | M | 2 | `test_generate_sends_chat_request_and_parses_reply`, `test_generate` | ✅ |
| FR-11 | Model parametreleri (temperature, seed, top_p, num_predict) suite'ten… | M | 2 | `test_generate_forwards_model_options`, `TestBasicRun::test_request_contains_rendered_prompt_model_and_options` | ✅ |
| FR-12 | Geçici hatalarda (bağlantı hatası, HTTP 5xx, zaman aşımı) üstel bekle… | M | 3 | `test_client_errors_are_not_retried`, `test_gives_up_after_max_retries` (+1) | ✅ |
| FR-13 | Ollama sunucusuna ulaşılamıyorsa veya model yüklü değilse, testler ba… | M | 4 | `TestRun::test_unreachable_provider_exits_three`, `TestCheckModels::test_all_installed` (+2) | ✅ |
| FR-14 | Sağlayıcılar ortak bir arayüzü uygulamalı; yeni bir sağlayıcı mevcut … | M | 2 | `test_adapters_implement_the_ports`, `test_factory_builds_configured_provider` | ✅ |
| FR-15 | Metin kontrolleri: equals, contains, icontains (büyük/küçük harf duya… | M | 31 | `TestContainsFamily::test_contains_is_case_sensitive`, `TestContainsFamily::test_empty_needle_is_rejected` (+29) | ✅ |
| FR-16 | Uzunluk kontrolleri: min_length, max_length (karakter). | M | 8 | `TestLength::test_length_ignores_surrounding_whitespace`, `TestLength::test_max_length_boundaries[4-True]` (+6) | ✅ |
| FR-17 | Yapısal kontroller: is_json (geçerli JSON) ve json_schema (JSON Schem… | M | 19 | `TestExtractJson::test_finds_json[  {"\xe7": "\u0130\u015f"}  -expected5]`, `TestExtractJson::test_finds_json[Sure! Here it is: {"a": {"b": 2}} Hope this helps.-expected4]` (+17) | ✅ |
| FR-18 | Performans kontrolü: latency — yanıt süresi belirtilen milisaniyeyi a… | S | 4 | `TestLatency::test_boundaries[1000.0-True]`, `TestLatency::test_boundaries[1001.0-False]` (+2) | ✅ |
| FR-19 | Anlamsal benzerlik: similar — çıktı ile beklenen metin arasındaki emb… | M | 11 | `test_embed`, `test_embeddings_rank_paraphrase_higher` (+9) | ✅ |
| FR-20 | LLM-as-judge: judge — hakem model, çıktıyı verilen rubriğe göre 1–5 a… | M | 19 | `TestJudge::test_acceptance_low_score_shows_score_and_reason`, `TestJudge::test_missing_judge_is_an_error` (+17) | ✅ |
| FR-21 | Her kontrol not ile tersine çevrilebilmelidir (ör. not: true). | C | 1 | `test_not_inverts_result_and_reason` | ✅ |
| FR-22 | Her kontrol sonucu; geçti/kaldı bilgisini, varsa sayısal skoru ve ins… | M | 1 | `test_result_carries_type_and_reason` | ✅ |
| FR-23 | Yeni kontrol türleri, bir kayıt (registry) mekanizması ile mevcut kod… | S | 4 | `test_all_built_in_types_registered`, `test_name_clash_is_rejected` (+2) | ✅ |
| FR-24 | promptguard run <dosya> komutu tüm test durumlarını çalıştırmalıdır. | M | 12 | `TestRun::test_baseline_detects_regression`, `TestRun::test_failing_suite_exits_one` (+10) | ✅ |
| FR-25 | Tekrarlı çalıştırma: Her test durumu repeat: n kez çalıştırılabilmeli… | M | 7 | `TestRepeat::test_case_level_overrides_defaults`, `TestRepeat::test_pass_rate_against_threshold[000-0.0-0.0-passed]` (+5) | ✅ |
| FR-26 | Matris çalıştırma: Aynı testler birden çok model ve/veya prompt varya… | S | 8 | `test_matrix_runs_every_case_on_every_variant`, `TestVariants::test_duplicate_variants_rejected` (+6) | ✅ |
| FR-27 | Test durumları yapılandırılabilir eşzamanlılıkla (--concurrency, vars… | S | 1 | `test_concurrent_run_keeps_deterministic_order` | ✅ |
| FR-28 | Bir test durumunda oluşan beklenmeyen hata, diğer test durumlarının ç… | M | 4 | `TestErrorIsolation::test_assertion_crash_is_recorded`, `TestErrorIsolation::test_partial_errors_count_as_failed_attempts` (+2) | ✅ |
| FR-29 | Aynı istek (model + prompt + parametreler) için yanıtlar isteğe bağlı… | C | 0 | not in v0.1 (Could) | ⏭ ertelendi |
| FR-30 | Her çalıştırmanın sonuçları, sürüm numaralı bir şemaya sahip JSON dos… | M | 4 | `TestRun::test_writes_all_reports`, `TestPersistence::test_not_a_result_file` (+2) | ✅ |
| FR-31 | promptguard compare <baseline.json> <current.json> komutu, test durum… | M | 15 | `TestCompare::test_improvement_exits_zero`, `TestCompare::test_regression_exits_one` (+13) | ✅ |
| FR-32 | run komutu --baseline ile verildiğinde çalıştırma sonrası otomatik ka… | S | 1 | `TestRun::test_baseline_detects_regression` | ✅ |
| FR-33 | Terminalde renkli bir özet tablo (toplam, geçen, kalan, hata, süre) g… | M | 5 | `TestConsole::test_comparison`, `TestConsole::test_failure_reasons_are_listed` (+3) | ✅ |
| FR-34 | Tek dosyalık, harici bağımlılığı olmayan bir HTML rapor üretilebilmel… | M | 7 | `TestRun::test_writes_all_reports`, `TestHtml::test_comparison_section` (+5) | ✅ |
| FR-35 | CI araçlarının okuyabileceği JUnit XML raporu üretilebilmelidir (--ju… | M | 5 | `TestRun::test_writes_all_reports`, `TestJunit::test_control_characters_are_removed` (+3) | ✅ |
| FR-36 | CLI şu komutları sunmalıdır: run, validate, compare, init, --version,… | M | 4 | `TestGlobalOptions::test_help_lists_all_commands`, `TestGlobalOptions::test_module_entry_point_runs` (+2) | ✅ |
| FR-37 | Çıkış kodları: 0 tüm testler başarılı / regresyon yok; 1 başarısız te… | M | 3 | `TestRun::test_failing_suite_exits_one`, `TestRun::test_passing_suite_exits_zero` (+1) | ✅ |
| FR-38 | promptguard init komutu, çalıştırılabilir örnek bir suite dosyası olu… | S | 3 | `TestInit::test_creates_valid_suite`, `TestInit::test_does_not_overwrite_without_force` (+1) | ✅ |
| NFR-01 | Tüm M öncelikli fonksiyonel gereksinimler en az bir otomatik testle d… | %100 | 0 | this matrix (every Must requirement has a test) | ✅ (araç) |
| NFR-02 | Deterministik kontroller, sabit girdiler için her zaman aynı sonucu ü… | %100 | 2 | `TestProperties::test_evaluation_is_deterministic`, `TestProperties::test_text_always_contains_itself` | ✅ |
| NFR-03 | Araç ek yükü (LLM süresi hariç) test durumu başına düşük olmalıdır. | < 20 ms / durum | 1 | `test_overhead_for_500_cases` | ✅ |
| NFR-04 | Sahte sağlayıcı ile 500 test durumluk bir suite hızlı tamamlanmalıdır. | < 10 s | 1 | `test_overhead_for_500_cases` | ✅ |
| NFR-05 | --concurrency 4 ile çalıştırma, gecikmeli sahte sağlayıcıda seri çalı… | ≥ 2.5× | 1 | `test_concurrency_speeds_up_slow_models` | ✅ |
| NFR-06 | Üretilen JUnit XML, GitHub Actions ve yaygın CI araçlarınca okunabilm… | Şemaya uygun | 4 | `TestJunit::test_control_characters_are_removed`, `TestJunit::test_model_output_in_system_out` (+2) | ✅ |
| NFR-07 | Sonuç JSON şeması sürümlenmeli; eski şema sürümüyle karşılaştırmada a… | — | 1 | `TestPersistence::test_other_schema_version_is_rejected_with_hint` | ✅ |
| NFR-08 | Yeni bir kullanıcı init + run ile ilk testini çalıştırabilmelidir. | ≤ 5 dk | 0 | usability trial with 3 users (see the quality report) | ⏳ planlandı |
| NFR-09 | Tüm hata mesajları sorunu ve olası çözümü belirtmeli; Python yığın iz… | %100 | 2 | `TestRun::test_unexpected_error_is_summarised`, `TestValidate::test_invalid_suite_exit_code_and_message` | ✅ |
| NFR-10 | Tüm CLI komutları ve seçenekleri --help çıktısında açıklanmalıdır. | %100 | 5 | `TestGlobalOptions::test_every_command_has_help[compare]`, `TestGlobalOptions::test_every_command_has_help[init]` (+3) | ✅ |
| NFR-11 | Tek bir test durumundaki hata çalıştırmanın tamamını sonlandırmamalıd… | %100 | 4 | `TestErrorIsolation::test_assertion_crash_is_recorded`, `TestErrorIsolation::test_partial_errors_count_as_failed_attempts` (+2) | ✅ |
| NFR-12 | Geçici sağlayıcı hataları yeniden deneme ile tolere edilmelidir (FR-1… | 3 deneme | 1 | `test_retries_transient_failures_with_exponential_backoff` | ✅ |
| NFR-13 | Kullanıcı Ctrl+C ile kesse bile o ana kadarki sonuçlar kaydedilmelidi… | — | 1 | `test_keyboard_interrupt_returns_partial_results` | ✅ |
| NFR-14 | YAML dosyaları yalnızca güvenli yükleyici (safe_load) ile okunmalı; d… | 0 ihlal | 5 | `test_suite_variables_cannot_inject_templates`, `test_yaml_tags_cannot_execute_code[!!python/name:os.system]` (+3) | ✅ |
| NFR-15 | HTML raporda model çıktıları HTML-kaçışlı (escape) gösterilmelidir; ç… | 0 ihlal | 1 | `test_html_report_escapes_model_output` | ✅ |
| NFR-16 | LLM-as-judge'da test edilen çıktı, hakem prompt'unda sınırlayıcılarla… | Dokümante edilmiş test seti | 4 | `TestJudgePromptIsolation::test_nonce_is_random_per_call`, `TestJudgePromptIsolation::test_output_cannot_forge_the_closing_delimiter` (+2) | ✅ |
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
| NFR-27 | Katmanlar arası bağımlılık kuralı (domain katmanı altyapıya bağımlı o… | 0 ihlal | 28 | `test_module_respects_layer_rules[promptguard.__main__]`, `test_module_respects_layer_rules[promptguard.application.comparator]` (+26) | ✅ |
| NFR-28 | Windows, Linux ve macOS üzerinde çalışmalıdır. | 3 işletim sistemi | 0 | CI matrix: ubuntu / windows / macos | ✅ (araç) |
| NFR-29 | Python 3.11, 3.12 ve 3.13 sürümlerini desteklemelidir. | 3 sürüm | 0 | CI matrix: Python 3.11 / 3.12 / 3.13 | ✅ (araç) |
| NFR-30 | pip install / uv tool install ile tek komutta kurulabilmeli; ayrıca D… | — | 0 | CI `package` job (wheel install + Docker image) | ✅ (araç) |

**Kapsanan gereksinim:** 65 / 68

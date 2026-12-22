-- index: idx_audit_log_created_at
CREATE INDEX idx_audit_log_created_at
    ON audit_log(created_at);

-- index: idx_backtest_runs_strategy
CREATE INDEX idx_backtest_runs_strategy ON backtest_runs(strategy_id,created_at);

-- index: idx_behavioral_evidence_ref_time
CREATE INDEX idx_behavioral_evidence_ref_time ON behavioral_evidence(reference_id,observed_at);

-- index: idx_codal_concept_map_concept
CREATE INDEX idx_codal_concept_map_concept
ON codal_financial_concept_map(concept_id);

-- index: idx_codal_rows_canonical_concept
CREATE INDEX idx_codal_rows_canonical_concept
ON codal_extracted_statement_rows(canonical_concept_id);

-- index: idx_codal_statement_company
CREATE INDEX idx_codal_statement_company
ON codal_extracted_statements(company_id);

-- index: idx_codal_statement_document
CREATE INDEX idx_codal_statement_document
ON codal_extracted_statements(document_id);

-- index: idx_codal_statement_instrument
CREATE INDEX idx_codal_statement_instrument
ON codal_extracted_statements(instrument_id);

-- index: idx_codal_statement_rows_parent
CREATE INDEX idx_codal_statement_rows_parent
ON codal_extracted_statement_rows(statement_id);

-- index: idx_codal_statement_type
CREATE INDEX idx_codal_statement_type
ON codal_extracted_statements(statement_type);

-- index: idx_company_documents_company_id
CREATE INDEX idx_company_documents_company_id ON company_documents(company_id);

-- index: idx_company_documents_identity_status
CREATE INDEX idx_company_documents_identity_status ON company_documents(identity_resolution_status);

-- index: idx_competency_ref_date
CREATE INDEX idx_competency_ref_date ON analyst_competency_evidence(competency_ref,assessed_at);

-- index: idx_data_contract_audits_instrument
CREATE INDEX idx_data_contract_audits_instrument
ON data_contract_audits(instrument_id, audited_at);

-- index: idx_data_contract_audits_source
CREATE INDEX idx_data_contract_audits_source
ON data_contract_audits(source_id, audited_at);

-- index: idx_derivative_quotes_contract_time
CREATE INDEX idx_derivative_quotes_contract_time ON derivative_quotes(contract_code, observed_at);

-- index: idx_documents_symbol_date
CREATE INDEX idx_documents_symbol_date ON company_documents(symbol, published_at);

-- index: idx_financial_artifacts_lookup
CREATE INDEX idx_financial_artifacts_lookup ON financial_research_artifacts(domain,subject_key,created_at);

-- index: idx_identity_alias_lookup
CREATE INDEX idx_identity_alias_lookup
            ON instrument_identity_aliases(namespace, alias_value);

-- index: idx_indicator_outputs_lookup
CREATE INDEX idx_indicator_outputs_lookup
ON indicator_value_outputs(
    instrument_id,
    indicator_id,
    timeframe,
    output_name,
    point_index
);

-- index: idx_indicator_runs_symbol
CREATE INDEX idx_indicator_runs_symbol
ON indicator_calculation_runs(symbol,reference_id,calculated_at);

-- index: idx_indicator_values_lookup
CREATE INDEX idx_indicator_values_lookup
 ON indicator_values(instrument_id,indicator_id,timeframe,point_index);

-- index: idx_industry_observations_entity_period
CREATE INDEX idx_industry_observations_entity_period
ON industry_company_observations(entity_id, period);

-- index: idx_industry_observations_source
CREATE INDEX idx_industry_observations_source
ON industry_company_observations(source_id, created_at);

-- index: idx_industry_runs_subject_time
CREATE INDEX idx_industry_runs_subject_time
ON industry_analysis_runs(subject_entity_id, as_of);

-- index: idx_instruments_active
CREATE INDEX idx_instruments_active ON instruments(active);

-- index: idx_instruments_symbol
CREATE INDEX idx_instruments_symbol ON instruments(symbol);

-- index: idx_macro_obs_retrieved
CREATE INDEX idx_macro_obs_retrieved
ON macro_observations(retrieved_at);

-- index: idx_macro_obs_series_period
CREATE INDEX idx_macro_obs_series_period
ON macro_observations(series_id, period_end);

-- index: idx_macro_release_schedule
CREATE INDEX idx_macro_release_schedule
ON macro_release_calendar(scheduled_at, status);

-- index: idx_macro_release_series
CREATE INDEX idx_macro_release_series
ON macro_release_calendar(series_id, scheduled_at);

-- index: idx_macro_series_category
CREATE INDEX idx_macro_series_category ON macro_series(category, country_code);

-- index: idx_macro_series_source_status
CREATE INDEX idx_macro_series_source_status ON macro_series(source_status);

-- index: idx_macro_transmission_pair
CREATE INDEX idx_macro_transmission_pair
ON macro_transmission_analyses(shock_series_code, target_series_code, created_at);

-- index: idx_market_data_batches_source_started
CREATE INDEX idx_market_data_batches_source_started
ON market_data_batches(source_id, started_at);

-- index: idx_market_data_instrument_time
CREATE INDEX idx_market_data_instrument_time
ON market_data_records(instrument_id,observation_time);

-- index: idx_market_data_quality_open
CREATE INDEX idx_market_data_quality_open
ON market_data_quality_issues(resolved_at, severity);

-- index: idx_market_data_records_dataset_source
CREATE INDEX idx_market_data_records_dataset_source
ON market_data_records(dataset_type, source_id);

-- index: idx_market_data_records_instrument_time
CREATE INDEX idx_market_data_records_instrument_time
ON market_data_records(instrument_id, observation_time);

-- index: idx_market_data_symbol_time
CREATE INDEX idx_market_data_symbol_time
ON market_data_records(symbol,observation_time);

-- index: idx_market_events_subject_time
CREATE INDEX idx_market_events_subject_time ON market_events(subject_key,event_timestamp);

-- index: idx_market_history_instrument_date
CREATE INDEX idx_market_history_instrument_date
ON market_history_records(instrument_id, source_date_raw);

-- index: idx_market_history_source_date
CREATE INDEX idx_market_history_source_date
ON market_history_records(source_id, source_date_raw);

-- index: idx_market_history_symbol_date
CREATE INDEX idx_market_history_symbol_date
ON market_history_records(symbol, source_date_raw);

-- index: idx_market_sentiment_llm_runs_created
CREATE INDEX idx_market_sentiment_llm_runs_created
ON market_sentiment_llm_runs(created_at);

-- index: idx_md_contract_instrument_time
CREATE INDEX idx_md_contract_instrument_time
            ON market_data_contract_records(instrument_id, observed_at);

-- index: idx_md_contract_source_time
CREATE INDEX idx_md_contract_source_time
            ON market_data_contract_records(source_id, observed_at);

-- index: idx_mi_created
CREATE INDEX idx_mi_created
ON market_intelligence_artifacts(created_at);

-- index: idx_mi_domain_subject
CREATE INDEX idx_mi_domain_subject
ON market_intelligence_artifacts(domain,subject_key);

-- index: idx_micro_book_instrument_time
CREATE INDEX idx_micro_book_instrument_time
ON microstructure_order_book_snapshots(instrument_id, observed_at);

-- index: idx_micro_runs_instrument_type_time
CREATE INDEX idx_micro_runs_instrument_type_time
ON microstructure_calculation_runs(instrument_id, calculation_type, created_at);

-- index: idx_micro_trades_instrument_window
CREATE INDEX idx_micro_trades_instrument_window
ON microstructure_trade_batches(instrument_id, window_start, window_end);

-- index: idx_mother_indicator_name
CREATE INDEX idx_mother_indicator_name
ON mother_indicator_references(normalized_name);

-- index: idx_mother_indicator_status
CREATE INDEX idx_mother_indicator_status
ON mother_indicator_references(implementation_status);

-- index: idx_ms_entity_canonical
CREATE INDEX idx_ms_entity_canonical ON market_sentiment_entities(canonical,entity_type);

-- index: idx_ms_items_collected
CREATE INDEX idx_ms_items_collected ON market_sentiment_items(collected_at);

-- index: idx_ms_items_published
CREATE INDEX idx_ms_items_published ON market_sentiment_items(published_at);

-- index: idx_ms_llm_provider_model
CREATE INDEX idx_ms_llm_provider_model ON market_sentiment_llm_execution_runs(provider,model);

-- index: idx_ms_llm_task_time
CREATE INDEX idx_ms_llm_task_time ON market_sentiment_llm_execution_runs(task,started_at DESC);

-- index: idx_ms_obs_item
CREATE INDEX idx_ms_obs_item ON market_sentiment_observations(item_id,created_at);

-- index: idx_ms_quality_source_time
CREATE INDEX idx_ms_quality_source_time
ON market_sentiment_quality_assessments(source_id, assessed_at DESC);

-- index: idx_ms_quality_status_time
CREATE INDEX idx_ms_quality_status_time
ON market_sentiment_quality_assessments(status, assessed_at DESC);

-- index: idx_ms_source_checks_source_time
CREATE INDEX idx_ms_source_checks_source_time
ON market_sentiment_source_checks(source_id, checked_at DESC);

-- index: idx_ms_source_checks_status_time
CREATE INDEX idx_ms_source_checks_status_time
ON market_sentiment_source_checks(status, checked_at DESC);

-- index: idx_ms_sources_type
CREATE INDEX idx_ms_sources_type ON market_sentiment_sources(source_type,enabled);

-- index: idx_observations_instrument_time
CREATE INDEX idx_observations_instrument_time ON market_observations(instrument_id, observed_at);

-- index: idx_portfolio_runs_code_created
CREATE INDEX idx_portfolio_runs_code_created ON portfolio_runs(portfolio_code, created_at);

-- index: idx_qas_subject_created
CREATE INDEX idx_qas_subject_created
ON quant_ai_sentiment_artifacts(domain, subject_key, created_at);

-- index: idx_quality_unresolved
CREATE INDEX idx_quality_unresolved ON data_quality_issues(resolved_at, severity);

-- index: idx_quant_model_runs_model_created
CREATE INDEX idx_quant_model_runs_model_created
ON quantitative_model_runs(model_id, created_at);

-- index: idx_report_schedule_due
CREATE INDEX idx_report_schedule_due ON report_schedules(enabled,next_run_at);

-- index: idx_risk_assessments_subject_time
CREATE INDEX idx_risk_assessments_subject_time ON risk_assessments(subject_id,as_of);

-- index: idx_technical_analysis_lookup
CREATE INDEX idx_technical_analysis_lookup
ON technical_analysis_runs(instrument_id, timeframe, created_at);

-- index: idx_vol_surface_underlying_expiry
CREATE INDEX idx_vol_surface_underlying_expiry ON volatility_surface_points(underlying_code, expiry_date);

-- table: analyst_competency_evidence
CREATE TABLE analyst_competency_evidence (
 evidence_id TEXT PRIMARY KEY, competency_ref TEXT NOT NULL, competency_name TEXT NOT NULL,
 assessment_type TEXT NOT NULL CHECK(assessment_type IN ('KNOWLEDGE','VERIFIED_COMPETENCY')),
 score REAL NOT NULL CHECK(score>=0 AND score<=1), confidence REAL CHECK(confidence IS NULL OR (confidence>=0 AND confidence<=1)),
 evidence_text TEXT NOT NULL, source_id TEXT NOT NULL, assessed_at TEXT NOT NULL,
 assessor TEXT NOT NULL, metadata_json TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL
);

-- table: analytical_reports
CREATE TABLE analytical_reports (
 report_id TEXT PRIMARY KEY, reference_id TEXT NOT NULL, title TEXT NOT NULL,
 report_version INTEGER NOT NULL CHECK(report_version>=1), report_json TEXT NOT NULL,
 provenance_json TEXT NOT NULL, validation_status TEXT NOT NULL,
 created_at TEXT NOT NULL, UNIQUE(reference_id,title,report_version)
);

-- table: app_metadata
CREATE TABLE app_metadata (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

-- table: audit_log
CREATE TABLE audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_type TEXT NOT NULL,
    component TEXT NOT NULL,
    details_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

-- table: backtest_runs
CREATE TABLE backtest_runs (
 run_id TEXT PRIMARY KEY, strategy_id TEXT NOT NULL, data_source_id TEXT NOT NULL,
 data_start TEXT NOT NULL, data_end TEXT NOT NULL, frequency TEXT NOT NULL,
 adjustment_policy TEXT NOT NULL, fee_bps REAL NOT NULL, slippage_bps REAL NOT NULL,
 metrics_json TEXT NOT NULL, validation_json TEXT NOT NULL, created_at TEXT NOT NULL
);

-- table: behavioral_evidence
CREATE TABLE behavioral_evidence (
 evidence_id TEXT PRIMARY KEY, reference_id TEXT NOT NULL, bias_key TEXT NOT NULL,
 score REAL CHECK(score IS NULL OR (score>=0 AND score<=1)), evidence_text TEXT NOT NULL,
 source_id TEXT NOT NULL, observed_at TEXT NOT NULL, confidence REAL CHECK(confidence IS NULL OR (confidence>=0 AND confidence<=1)),
 metadata_json TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL,
 CHECK(length(trim(evidence_text))>0), CHECK(length(trim(source_id))>0)
);

-- table: canonical_financial_concepts
CREATE TABLE canonical_financial_concepts (
    concept_id TEXT PRIMARY KEY,
    canonical_name TEXT NOT NULL,
    statement_type TEXT NOT NULL,
    definition TEXT NOT NULL,
    reference TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

-- table: codal_extracted_statement_rows
CREATE TABLE codal_extracted_statement_rows (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    statement_id INTEGER NOT NULL,
    row_index INTEGER NOT NULL,
    item_label TEXT,
    item_code TEXT,
    values_json TEXT NOT NULL, source_label_normalized TEXT, canonical_concept_id TEXT, canonical_mapping_status TEXT NOT NULL DEFAULT 'unmapped', canonical_mapping_id INTEGER,
    FOREIGN KEY(statement_id) REFERENCES codal_extracted_statements(id)
);

-- table: codal_extracted_statements
CREATE TABLE codal_extracted_statements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id TEXT NOT NULL,
    source_hash TEXT NOT NULL,
    company_id TEXT,
    instrument_id TEXT,
    statement_type TEXT NOT NULL,
    table_index INTEGER NOT NULL,
    table_title TEXT,
    period_label TEXT,
    reporting_date TEXT,
    unit_label TEXT,
    extraction_status TEXT NOT NULL,
    raw_table_json TEXT NOT NULL,
    extracted_at TEXT NOT NULL,
    UNIQUE(document_id, source_hash, table_index)
);

-- table: codal_financial_concept_map
CREATE TABLE codal_financial_concept_map (
    map_id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_label_raw TEXT NOT NULL,
    source_label_normalized TEXT NOT NULL UNIQUE,
    concept_id TEXT NOT NULL,
    source_name TEXT NOT NULL,
    mapping_status TEXT NOT NULL CHECK(mapping_status IN ('candidate','verified','rejected')),
    evidence_reference TEXT NOT NULL,
    reviewed_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY(concept_id) REFERENCES canonical_financial_concepts(concept_id)
);

-- table: company_documents
CREATE TABLE company_documents (
    document_id TEXT PRIMARY KEY,
    instrument_id TEXT,
    symbol TEXT,
    document_type TEXT NOT NULL,
    title TEXT NOT NULL DEFAULT '',
    published_at TEXT,
    url TEXT,
    source_id TEXT NOT NULL,
    fetched_at TEXT NOT NULL,
    raw_json TEXT NOT NULL,
    content_hash TEXT NOT NULL, company_id TEXT, identity_resolution_status TEXT NOT NULL DEFAULT 'unresolved', identity_evidence_json TEXT NOT NULL DEFAULT '{}',
    FOREIGN KEY(instrument_id) REFERENCES instruments(instrument_id),
    FOREIGN KEY(source_id) REFERENCES data_sources(source_id),
    UNIQUE(source_id, content_hash)
);

-- table: company_identity_registry
CREATE TABLE company_identity_registry (
                company_id TEXT PRIMARY KEY,
                canonical_name TEXT,
                national_id TEXT,
                registration_id TEXT,
                country_code TEXT,
                identity_status TEXT NOT NULL
                    CHECK(identity_status IN ('verified','provisional','inactive')),
                evidence_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

-- table: data_contract_audits
CREATE TABLE data_contract_audits (
    audit_id TEXT PRIMARY KEY,
    source_id TEXT,
    instrument_id TEXT,
    observation_type TEXT NOT NULL,
    payload_hash TEXT,
    valid INTEGER NOT NULL CHECK(valid IN (0,1)),
    issues_json TEXT NOT NULL,
    audited_at TEXT NOT NULL,
    FOREIGN KEY(source_id) REFERENCES data_sources(source_id),
    FOREIGN KEY(instrument_id) REFERENCES instruments(instrument_id)
);

-- table: data_quality_issues
CREATE TABLE data_quality_issues (
    issue_id TEXT PRIMARY KEY,
    source_id TEXT,
    entity_type TEXT NOT NULL,
    entity_key TEXT NOT NULL,
    issue_code TEXT NOT NULL,
    severity TEXT NOT NULL,
    details_json TEXT NOT NULL,
    detected_at TEXT NOT NULL,
    resolved_at TEXT,
    FOREIGN KEY(source_id) REFERENCES data_sources(source_id)
);

-- table: data_sources
CREATE TABLE data_sources (
    source_id TEXT PRIMARY KEY,
    display_name TEXT NOT NULL,
    source_type TEXT NOT NULL,
    base_url TEXT NOT NULL,
    trust_level TEXT NOT NULL DEFAULT 'unverified',
    enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN (0,1)),
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

-- table: derivative_contracts
CREATE TABLE derivative_contracts (
    contract_code TEXT PRIMARY KEY,
    underlying_code TEXT NOT NULL,
    instrument_type TEXT NOT NULL,
    option_type TEXT,
    expiry_date TEXT NOT NULL,
    strike REAL,
    multiplier REAL NOT NULL,
    currency TEXT NOT NULL,
    source_id TEXT NOT NULL,
    observed_at TEXT NOT NULL,
    source_status TEXT NOT NULL DEFAULT 'AWAITING_SOURCE'
);

-- table: derivative_quotes
CREATE TABLE derivative_quotes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    contract_code TEXT NOT NULL,
    observed_at TEXT NOT NULL,
    bid REAL, ask REAL, last_price REAL, volume REAL, open_interest REAL,
    source_id TEXT NOT NULL,
    UNIQUE(contract_code, observed_at),
    FOREIGN KEY(contract_code) REFERENCES derivative_contracts(contract_code)
);

-- table: event_reactions
CREATE TABLE event_reactions(reaction_id TEXT PRIMARY KEY,event_id TEXT NOT NULL REFERENCES market_events(event_id),instrument_id TEXT NOT NULL,observation_ref TEXT NOT NULL,measured_at TEXT NOT NULL,prior_price REAL NOT NULL CHECK(prior_price>0),event_price REAL NOT NULL CHECK(event_price>0),absolute_change REAL NOT NULL,return_value REAL NOT NULL,created_at TEXT NOT NULL);

-- table: financial_research_artifacts
CREATE TABLE financial_research_artifacts (
 artifact_id TEXT PRIMARY KEY,
 domain TEXT NOT NULL CHECK(domain IN ('fundamental','valuation','macro','industry')),
 subject_key TEXT NOT NULL,
 period TEXT NOT NULL DEFAULT '',
 data_hash TEXT NOT NULL,
 payload_json TEXT NOT NULL,
 created_at TEXT NOT NULL,
 UNIQUE(domain,subject_key,period,data_hash)
);

-- table: identity_resolution_audit
CREATE TABLE identity_resolution_audit (
                audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
                entity_type TEXT NOT NULL,
                supplied_namespace TEXT,
                supplied_value TEXT,
                resolution_status TEXT NOT NULL,
                resolved_id TEXT,
                candidates_json TEXT NOT NULL,
                details_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

-- table: indicator_calculation_runs
CREATE TABLE indicator_calculation_runs (
 run_id INTEGER PRIMARY KEY AUTOINCREMENT,
 instrument_id TEXT,symbol TEXT,reference_id TEXT NOT NULL,
 calculation_key TEXT NOT NULL,parameters_json TEXT NOT NULL,
 input_hash TEXT NOT NULL,result_json TEXT NOT NULL,
 calculated_at TEXT NOT NULL,quality_status TEXT NOT NULL
);

-- table: indicator_definitions
CREATE TABLE indicator_definitions (
 indicator_id TEXT PRIMARY KEY, name TEXT NOT NULL, category TEXT NOT NULL,
 inputs_json TEXT NOT NULL, parameters_json TEXT NOT NULL, description TEXT NOT NULL,
 version TEXT NOT NULL, updated_at TEXT NOT NULL
);

-- table: indicator_value_outputs
CREATE TABLE indicator_value_outputs (
    output_value_id TEXT PRIMARY KEY,
    indicator_id TEXT NOT NULL,
    instrument_id TEXT NOT NULL,
    timeframe TEXT NOT NULL,
    output_name TEXT NOT NULL,
    point_index INTEGER NOT NULL,
    value REAL NOT NULL,
    parameters_json TEXT NOT NULL,
    calculated_at TEXT NOT NULL,
    FOREIGN KEY(indicator_id)
        REFERENCES indicator_definitions(indicator_id),
    FOREIGN KEY(instrument_id)
        REFERENCES instruments(instrument_id),
    UNIQUE(
        indicator_id,
        instrument_id,
        timeframe,
        output_name,
        point_index,
        parameters_json
    )
);

-- table: indicator_values
CREATE TABLE indicator_values (
 value_id TEXT PRIMARY KEY, indicator_id TEXT NOT NULL, instrument_id TEXT NOT NULL,
 timeframe TEXT NOT NULL, point_index INTEGER NOT NULL, value REAL NOT NULL,
 parameters_json TEXT NOT NULL, calculated_at TEXT NOT NULL,
 FOREIGN KEY(indicator_id) REFERENCES indicator_definitions(indicator_id),
 FOREIGN KEY(instrument_id) REFERENCES instruments(instrument_id),
 UNIQUE(indicator_id,instrument_id,timeframe,point_index,parameters_json)
);

-- table: industry_analysis_runs
CREATE TABLE industry_analysis_runs (
    analysis_id TEXT PRIMARY KEY,
    subject_entity_id TEXT NOT NULL,
    analysis_type TEXT NOT NULL,
    as_of TEXT NOT NULL,
    input_observation_ids_json TEXT NOT NULL,
    parameters_json TEXT NOT NULL,
    result_json TEXT NOT NULL,
    evidence_json TEXT NOT NULL,
    result_hash TEXT NOT NULL,
    created_at TEXT NOT NULL
);

-- table: industry_company_observations
CREATE TABLE industry_company_observations (
    observation_id TEXT PRIMARY KEY,
    entity_id TEXT NOT NULL,
    entity_type TEXT NOT NULL CHECK(entity_type IN ('company','industry','peer')),
    period TEXT NOT NULL,
    source_id TEXT NOT NULL,
    unit TEXT NOT NULL,
    currency TEXT,
    frequency TEXT NOT NULL,
    quality_status TEXT NOT NULL,
    metrics_json TEXT NOT NULL,
    evidence_json TEXT NOT NULL,
    payload_hash TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE(entity_id, entity_type, period, source_id, payload_hash)
);

-- table: ingestion_runs
CREATE TABLE ingestion_runs (
    run_id TEXT PRIMARY KEY,
    source_id TEXT NOT NULL,
    task TEXT NOT NULL,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    status TEXT NOT NULL,
    records_seen INTEGER NOT NULL DEFAULT 0,
    records_saved INTEGER NOT NULL DEFAULT 0,
    duplicates INTEGER NOT NULL DEFAULT 0,
    errors_json TEXT NOT NULL DEFAULT '[]',
    FOREIGN KEY(source_id) REFERENCES data_sources(source_id)
);

-- table: instrument_company_links
CREATE TABLE instrument_company_links (
                link_id INTEGER PRIMARY KEY AUTOINCREMENT,
                instrument_id TEXT NOT NULL,
                company_id TEXT NOT NULL,
                relationship_type TEXT NOT NULL,
                valid_from TEXT,
                valid_to TEXT,
                evidence_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(instrument_id, company_id, relationship_type, valid_from),
                FOREIGN KEY(instrument_id)
                    REFERENCES instrument_identity_registry(instrument_id),
                FOREIGN KEY(company_id)
                    REFERENCES company_identity_registry(company_id)
            );

-- table: instrument_identity_aliases
CREATE TABLE instrument_identity_aliases (
                alias_id INTEGER PRIMARY KEY AUTOINCREMENT,
                instrument_id TEXT NOT NULL,
                namespace TEXT NOT NULL,
                alias_value TEXT NOT NULL,
                evidence_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(namespace, alias_value),
                FOREIGN KEY(instrument_id)
                    REFERENCES instrument_identity_registry(instrument_id)
            );

-- table: instrument_identity_registry
CREATE TABLE instrument_identity_registry (
                instrument_id TEXT PRIMARY KEY,
                instrument_type TEXT,
                canonical_symbol TEXT,
                canonical_name TEXT,
                exchange_code TEXT,
                country_code TEXT,
                currency_code TEXT,
                identity_status TEXT NOT NULL
                    CHECK(identity_status IN ('verified','provisional','inactive')),
                evidence_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

-- table: instruments
CREATE TABLE instruments (
    instrument_id TEXT PRIMARY KEY,
    symbol TEXT NOT NULL,
    name TEXT NOT NULL DEFAULT '',
    isin TEXT,
    market TEXT,
    instrument_type TEXT,
    status TEXT NOT NULL DEFAULT 'unknown',
    active INTEGER,
    source_id TEXT NOT NULL,
    source_updated_at TEXT,
    fetched_at TEXT NOT NULL,
    raw_json TEXT NOT NULL,
    FOREIGN KEY(source_id) REFERENCES data_sources(source_id)
);

-- table: macro_observations
CREATE TABLE macro_observations (
    observation_id TEXT PRIMARY KEY,
    series_id TEXT NOT NULL,
    period_start TEXT NOT NULL,
    period_end TEXT NOT NULL,
    value REAL NOT NULL,
    frequency TEXT NOT NULL,
    unit TEXT NOT NULL,
    currency_code TEXT,
    source_reference TEXT NOT NULL,
    source_published_at TEXT,
    retrieved_at TEXT NOT NULL,
    source_timezone TEXT NOT NULL,
    revision_label TEXT,
    raw_payload_json TEXT NOT NULL,
    data_hash TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY(series_id) REFERENCES macro_series(series_id),
    CHECK(period_start <= period_end),
    UNIQUE(series_id, period_start, period_end, data_hash)
);

-- table: macro_release_calendar
CREATE TABLE macro_release_calendar (
    release_id TEXT PRIMARY KEY,
    series_id TEXT,
    release_code TEXT NOT NULL,
    release_name TEXT NOT NULL,
    scheduled_at TEXT NOT NULL,
    actual_published_at TEXT,
    retrieved_at TEXT NOT NULL,
    source_timezone TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN (
        'scheduled','released','delayed','cancelled','unknown'
    )),
    source_reference TEXT NOT NULL,
    raw_payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY(series_id) REFERENCES macro_series(series_id)
);

-- table: macro_series
CREATE TABLE macro_series (
    series_id TEXT PRIMARY KEY,
    indicator_code TEXT NOT NULL,
    display_name TEXT NOT NULL,
    category TEXT NOT NULL CHECK(category IN (
        'inflation','rates','gdp_growth','liquidity','fx','budget',
        'trade','activity_labor','commodities_bonds'
    )),
    country_code TEXT NOT NULL,
    frequency TEXT NOT NULL CHECK(frequency IN (
        'daily','weekly','monthly','quarterly','annual','irregular'
    )),
    unit TEXT NOT NULL,
    currency_code TEXT,
    seasonal_adjustment TEXT NOT NULL DEFAULT 'not_applicable',
    source_id TEXT,
    source_name TEXT,
    source_url TEXT,
    source_status TEXT NOT NULL DEFAULT 'awaiting_source'
        CHECK(source_status IN ('awaiting_source','connected','verified','disabled')),
    source_timezone TEXT NOT NULL DEFAULT 'UTC',
    publication_lag_days INTEGER,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(indicator_code, country_code, frequency)
);

-- table: macro_transmission_analyses
CREATE TABLE macro_transmission_analyses (
    analysis_id TEXT PRIMARY KEY,
    shock_series_code TEXT NOT NULL,
    target_series_code TEXT NOT NULL,
    capital_flow_series_code TEXT,
    frequency TEXT NOT NULL,
    max_lag INTEGER NOT NULL CHECK(max_lag >= 0),
    sample_count INTEGER NOT NULL CHECK(sample_count >= 2),
    method TEXT NOT NULL,
    result_json TEXT NOT NULL,
    provenance_json TEXT NOT NULL,
    causality_claimed INTEGER NOT NULL DEFAULT 0 CHECK(causality_claimed = 0),
    created_at TEXT NOT NULL
);

-- table: market_data_batches
CREATE TABLE market_data_batches (
 batch_id INTEGER PRIMARY KEY AUTOINCREMENT,
 source_id TEXT NOT NULL,dataset_type TEXT NOT NULL,
 started_at TEXT NOT NULL,completed_at TEXT,
 record_count INTEGER NOT NULL DEFAULT 0,
 inserted_count INTEGER NOT NULL DEFAULT 0,
 duplicate_count INTEGER NOT NULL DEFAULT 0,
 rejected_count INTEGER NOT NULL DEFAULT 0,
 status TEXT NOT NULL,metadata_json TEXT NOT NULL DEFAULT '{}'
);

-- table: market_data_contract_audit_log
CREATE TABLE market_data_contract_audit_log (
                audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_type TEXT NOT NULL,
                source_id TEXT,
                instrument_id TEXT,
                record_hash TEXT,
                status TEXT NOT NULL,
                details_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

-- table: market_data_contract_records
CREATE TABLE market_data_contract_records (
                record_id INTEGER PRIMARY KEY AUTOINCREMENT,
                record_hash TEXT NOT NULL UNIQUE,
                source_id TEXT NOT NULL,
                instrument_id TEXT NOT NULL,
                observed_at TEXT NOT NULL,
                interval_code TEXT,
                open_value REAL,
                high_value REAL,
                low_value REAL,
                close_value REAL,
                volume_value REAL,
                value_value REAL,
                price_unit TEXT,
                volume_unit TEXT,
                adjustment_status TEXT,
                currency TEXT,
                raw_payload TEXT NOT NULL,
                normalized_payload TEXT NOT NULL,
                quality_status TEXT NOT NULL,
                quality_issues TEXT NOT NULL,
                received_at TEXT NOT NULL
            );

-- table: market_data_quality_issues
CREATE TABLE market_data_quality_issues (
 issue_id INTEGER PRIMARY KEY AUTOINCREMENT,
 record_id INTEGER,batch_id INTEGER,instrument_id TEXT,
 issue_code TEXT NOT NULL,severity TEXT NOT NULL,
 field_name TEXT,details_json TEXT NOT NULL DEFAULT '{}',
 detected_at TEXT NOT NULL,resolved_at TEXT
);

-- table: market_data_records
CREATE TABLE market_data_records (
 record_id INTEGER PRIMARY KEY AUTOINCREMENT,
 instrument_id TEXT,symbol TEXT,dataset_type TEXT NOT NULL,
 observation_time TEXT,received_at TEXT NOT NULL,
 source_id TEXT NOT NULL,source_record_id TEXT,
 raw_json TEXT NOT NULL,normalized_json TEXT NOT NULL,
 content_hash TEXT NOT NULL UNIQUE,quality_status TEXT NOT NULL,
 adjustment_status TEXT,unit_metadata_json TEXT NOT NULL DEFAULT '{}',
 batch_id INTEGER REFERENCES market_data_batches(batch_id)
);

-- table: market_data_source_registry
CREATE TABLE market_data_source_registry (
                source_id TEXT PRIMARY KEY,
                source_name TEXT NOT NULL,
                source_type TEXT,
                endpoint TEXT,
                declared_timezone TEXT,
                declared_price_unit TEXT,
                declared_volume_unit TEXT,
                is_active INTEGER,
                metadata_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

-- table: market_data_source_status
CREATE TABLE market_data_source_status (
 source_id TEXT PRIMARY KEY,source_name TEXT NOT NULL,
 source_type TEXT NOT NULL,enabled INTEGER NOT NULL DEFAULT 1,
 last_attempt_at TEXT,last_success_at TEXT,last_status TEXT,
 last_error TEXT,metadata_json TEXT NOT NULL DEFAULT '{}'
);

-- table: market_events
CREATE TABLE market_events(event_id TEXT PRIMARY KEY,subject_key TEXT NOT NULL,event_type TEXT NOT NULL,event_timestamp TEXT NOT NULL,title TEXT NOT NULL,source TEXT NOT NULL,source_quality TEXT NOT NULL,expected_value REAL,actual_value REAL,payload_json TEXT NOT NULL,payload_hash TEXT NOT NULL,created_at TEXT NOT NULL);

-- table: market_history_records
CREATE TABLE market_history_records (
    history_id INTEGER PRIMARY KEY AUTOINCREMENT,
    instrument_id TEXT NOT NULL,
    symbol TEXT NOT NULL,
    source_id TEXT NOT NULL,
    source_record_id TEXT,
    source_date_raw TEXT,
    source_calendar TEXT,
    open_price REAL,
    high_price REAL,
    low_price REAL,
    close_price REAL,
    previous_close REAL,
    volume REAL,
    value REAL,
    trade_count REAL,
    price_unit TEXT,
    volume_unit TEXT,
    currency TEXT,
    adjustment_status TEXT NOT NULL DEFAULT 'unknown',
    raw_json TEXT NOT NULL,
    normalized_json TEXT NOT NULL,
    content_hash TEXT NOT NULL UNIQUE,
    quality_status TEXT NOT NULL,
    batch_id INTEGER NOT NULL,
    fetched_at TEXT NOT NULL, last_price REAL,
    FOREIGN KEY(instrument_id) REFERENCES instruments(instrument_id),
    FOREIGN KEY(source_id) REFERENCES data_sources(source_id),
    FOREIGN KEY(batch_id) REFERENCES market_data_batches(batch_id)
);

-- table: market_intelligence_artifacts
CREATE TABLE market_intelligence_artifacts (
    artifact_id TEXT PRIMARY KEY,
    domain TEXT NOT NULL CHECK (
        domain IN ('microstructure','industry','event')
    ),
    subject_key TEXT NOT NULL,
    artifact_type TEXT NOT NULL,
    data_hash TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE(domain,subject_key,artifact_type,data_hash)
);

-- table: market_observations
CREATE TABLE market_observations (
    observation_id TEXT PRIMARY KEY,
    instrument_id TEXT NOT NULL,
    observation_type TEXT NOT NULL,
    observed_at TEXT,
    fetched_at TEXT NOT NULL,
    source_id TEXT NOT NULL,
    currency_unit TEXT,
    payload_json TEXT NOT NULL,
    payload_hash TEXT NOT NULL,
    FOREIGN KEY(instrument_id) REFERENCES instruments(instrument_id),
    FOREIGN KEY(source_id) REFERENCES data_sources(source_id),
    UNIQUE(instrument_id, observation_type, source_id, payload_hash)
);

-- table: market_sentiment_calibrations
CREATE TABLE market_sentiment_calibrations(calibration_id TEXT PRIMARY KEY,model_name TEXT NOT NULL,sample_count INTEGER NOT NULL,brier_score REAL NOT NULL,ece REAL NOT NULL,metrics_json TEXT NOT NULL,created_at TEXT NOT NULL);

-- table: market_sentiment_entities
CREATE TABLE market_sentiment_entities(mention_id TEXT PRIMARY KEY,item_id TEXT NOT NULL REFERENCES market_sentiment_items(item_id) ON DELETE CASCADE,entity_type TEXT NOT NULL,entity_text TEXT NOT NULL,canonical TEXT NOT NULL,start_offset INTEGER NOT NULL,end_offset INTEGER NOT NULL,created_at TEXT NOT NULL);

-- table: market_sentiment_items
CREATE TABLE market_sentiment_items(item_id TEXT PRIMARY KEY,source_id TEXT NOT NULL REFERENCES market_sentiment_sources(source_id),source_type TEXT NOT NULL,external_id TEXT,title TEXT NOT NULL DEFAULT '',body TEXT NOT NULL DEFAULT '',url TEXT,published_at TEXT,collected_at TEXT NOT NULL,content_hash TEXT NOT NULL,raw_json TEXT NOT NULL,source_credibility REAL NOT NULL CHECK(source_credibility BETWEEN 0 AND 1),created_at TEXT NOT NULL,UNIQUE(source_id,content_hash));

-- table: market_sentiment_llm_execution_runs
CREATE TABLE market_sentiment_llm_execution_runs (
 run_id TEXT PRIMARY KEY,
 provider TEXT NOT NULL,
 model TEXT NOT NULL,
 task TEXT NOT NULL,
 input_hash TEXT NOT NULL,
 output_hash TEXT,
 status TEXT NOT NULL CHECK(status IN ('SUCCEEDED','FAILED')),
 metadata_json TEXT NOT NULL DEFAULT '{}',
 error_code TEXT,
 started_at TEXT NOT NULL,
 finished_at TEXT
);

-- table: market_sentiment_llm_runs
CREATE TABLE market_sentiment_llm_runs (
    run_id TEXT PRIMARY KEY,
    provider TEXT NOT NULL,
    model TEXT NOT NULL,
    prompt_version TEXT NOT NULL,
    request_hash TEXT NOT NULL,
    response_hash TEXT NOT NULL,
    sentiment_label TEXT NOT NULL CHECK (sentiment_label IN ('positive','negative','neutral','mixed')),
    confidence REAL NOT NULL CHECK (confidence >= 0 AND confidence <= 1),
    result_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    data_processing_approved INTEGER NOT NULL CHECK (data_processing_approved = 1)
);

-- table: market_sentiment_observations
CREATE TABLE market_sentiment_observations(observation_id TEXT PRIMARY KEY,item_id TEXT REFERENCES market_sentiment_items(item_id),source_id TEXT REFERENCES market_sentiment_sources(source_id),observation_type TEXT,sentiment_score REAL CHECK(sentiment_score IS NULL OR sentiment_score BETWEEN -1 AND 1),sentiment_label TEXT,confidence REAL CHECK(confidence IS NULL OR confidence BETWEEN 0 AND 1),method TEXT,evidence_json TEXT,payload_hash TEXT,payload_json TEXT,created_at TEXT NOT NULL,UNIQUE(source_id,observation_type,payload_hash));

-- table: market_sentiment_quality_assessments
CREATE TABLE market_sentiment_quality_assessments (
    assessment_id TEXT PRIMARY KEY,
    source_id TEXT NOT NULL REFERENCES market_sentiment_sources(source_id),
    observation_type TEXT NOT NULL CHECK(observation_type IN ('survey','fund_flow','positioning','earnings_call')),
    assessed_at TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('READY_FOR_SOURCE_VALIDATION','AWAITING_METHODOLOGY','REJECTED','UNSUPPORTED_TYPE')),
    accepted INTEGER NOT NULL CHECK(accepted IN (0,1)),
    missing_fields_json TEXT NOT NULL,
    errors_json TEXT NOT NULL,
    payload_hash TEXT NOT NULL
);

-- table: market_sentiment_source_checks
CREATE TABLE market_sentiment_source_checks (
    check_id TEXT PRIMARY KEY,
    source_id TEXT NOT NULL REFERENCES market_sentiment_sources(source_id),
    checked_at TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('OK','HTTP_ERROR','NETWORK_ERROR','PARSE_ERROR','BLOCKED','NOT_CONFIGURED')),
    http_status INTEGER,
    latency_ms INTEGER,
    bytes_received INTEGER,
    records_seen INTEGER NOT NULL DEFAULT 0,
    records_inserted INTEGER NOT NULL DEFAULT 0,
    error_code TEXT,
    error_message TEXT,
    response_content_type TEXT,
    response_hash TEXT
);

-- table: market_sentiment_sources
CREATE TABLE market_sentiment_sources(source_id TEXT PRIMARY KEY,name TEXT NOT NULL,source_type TEXT NOT NULL CHECK(source_type IN ('news','social','survey','fund_flow','positioning','earnings_call')),url TEXT,owner TEXT,credibility_score REAL NOT NULL CHECK(credibility_score BETWEEN 0 AND 1),credibility_json TEXT NOT NULL,enabled INTEGER NOT NULL DEFAULT 1 CHECK(enabled IN (0,1)),limitations_json TEXT NOT NULL DEFAULT '[]',created_at TEXT NOT NULL, terms_url TEXT, access_basis TEXT, credential_env TEXT, retention_policy TEXT, last_rights_reviewed_at TEXT);

-- table: microstructure_calculation_runs
CREATE TABLE microstructure_calculation_runs (
    run_id TEXT PRIMARY KEY,
    instrument_id TEXT NOT NULL,
    calculation_type TEXT NOT NULL,
    input_snapshot_id TEXT,
    input_trade_batch_id TEXT,
    parameters_json TEXT NOT NULL,
    result_json TEXT NOT NULL,
    provenance_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    result_hash TEXT NOT NULL,
    FOREIGN KEY(input_snapshot_id) REFERENCES microstructure_order_book_snapshots(snapshot_id),
    FOREIGN KEY(input_trade_batch_id) REFERENCES microstructure_trade_batches(batch_id)
);

-- table: microstructure_order_book_snapshots
CREATE TABLE microstructure_order_book_snapshots (
    snapshot_id TEXT PRIMARY KEY,
    instrument_id TEXT NOT NULL,
    source_id TEXT NOT NULL,
    observed_at TEXT NOT NULL,
    received_at TEXT NOT NULL,
    bids_json TEXT NOT NULL,
    asks_json TEXT NOT NULL,
    validation_json TEXT NOT NULL,
    provenance_json TEXT NOT NULL,
    data_hash TEXT NOT NULL,
    UNIQUE(instrument_id, source_id, observed_at, data_hash)
);

-- table: microstructure_trade_batches
CREATE TABLE microstructure_trade_batches (
    batch_id TEXT PRIMARY KEY,
    instrument_id TEXT NOT NULL,
    source_id TEXT NOT NULL,
    window_start TEXT NOT NULL,
    window_end TEXT NOT NULL,
    received_at TEXT NOT NULL,
    trades_json TEXT NOT NULL,
    provenance_json TEXT NOT NULL,
    data_hash TEXT NOT NULL,
    UNIQUE(instrument_id, source_id, window_start, window_end, data_hash)
);

-- table: mother_indicator_execution_registry
CREATE TABLE mother_indicator_execution_registry (
        indicator_name TEXT PRIMARY KEY,
        implementation_module TEXT NOT NULL,
        implementation_status TEXT NOT NULL,
        input_contract TEXT NOT NULL,
        output_contract TEXT NOT NULL,
        limitations TEXT NOT NULL,
        updated_at TEXT NOT NULL
    );

-- table: mother_indicator_references
CREATE TABLE mother_indicator_references (
    reference_id TEXT PRIMARY KEY,
    subgroup TEXT NOT NULL,
    ordinal INTEGER NOT NULL,
    exact_name TEXT NOT NULL,
    normalized_name TEXT NOT NULL,
    implementation_key TEXT,
    implementation_status TEXT NOT NULL,
    inputs_json TEXT,
    parameters_json TEXT,
    limitations_json TEXT NOT NULL DEFAULT '[]',
    updated_at TEXT NOT NULL,
    UNIQUE(subgroup, ordinal)
);

-- table: mother_indicator_specs
CREATE TABLE mother_indicator_specs (
 reference_id TEXT PRIMARY KEY,name TEXT NOT NULL,
 category TEXT NOT NULL,input_fields_json TEXT NOT NULL,
 parameters_json TEXT NOT NULL DEFAULT '{}',
 formula_description TEXT NOT NULL,dependency TEXT,
 output_description TEXT NOT NULL,limitations TEXT,
 implementation_key TEXT,implementation_status TEXT NOT NULL DEFAULT 'catalogued',
 updated_at TEXT NOT NULL
);

-- table: paper_trading_fills
CREATE TABLE paper_trading_fills (
 fill_id TEXT PRIMARY KEY, strategy_id TEXT NOT NULL, instrument_id TEXT NOT NULL,
 side TEXT NOT NULL CHECK(side IN ('BUY','SELL')), quantity REAL NOT NULL CHECK(quantity>0),
 price REAL NOT NULL CHECK(price>0), fee REAL NOT NULL DEFAULT 0 CHECK(fee>=0),
 source_id TEXT NOT NULL, executed_at TEXT NOT NULL
);

-- table: portfolio_asset_returns
CREATE TABLE portfolio_asset_returns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    portfolio_code TEXT NOT NULL,
    asset_code TEXT NOT NULL,
    observation_date TEXT NOT NULL,
    total_return REAL NOT NULL,
    source_id TEXT,
    adjusted INTEGER NOT NULL DEFAULT 0,
    UNIQUE(portfolio_code, asset_code, observation_date)
);

-- table: portfolio_runs
CREATE TABLE portfolio_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    portfolio_code TEXT NOT NULL,
    method TEXT NOT NULL,
    benchmark_code TEXT,
    input_snapshot_id TEXT,
    source_status TEXT NOT NULL DEFAULT 'AWAITING_SOURCE',
    parameters_json TEXT NOT NULL DEFAULT '{}',
    weights_json TEXT NOT NULL,
    metrics_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- table: quant_ai_sentiment_artifacts
CREATE TABLE quant_ai_sentiment_artifacts (
    artifact_id TEXT PRIMARY KEY,
    domain TEXT NOT NULL CHECK(domain IN ('quant','ai','sentiment')),
    subject_key TEXT NOT NULL,
    artifact_type TEXT NOT NULL,
    data_hash TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE(domain, subject_key, artifact_type, data_hash)
);

-- table: quantitative_model_runs
CREATE TABLE quantitative_model_runs (
    run_id INTEGER PRIMARY KEY AUTOINCREMENT,
    model_id TEXT NOT NULL,
    model_name TEXT NOT NULL,
    input_reference TEXT,
    result_json TEXT NOT NULL CHECK(json_valid(result_json)),
    status TEXT NOT NULL CHECK(status IN ('completed','partial','failed','awaiting_source')),
    created_at TEXT NOT NULL
);

-- table: report_schedules
CREATE TABLE report_schedules (
 schedule_id TEXT PRIMARY KEY, reference_id TEXT NOT NULL, cadence TEXT NOT NULL CHECK(cadence IN ('DAILY','WEEKLY','MONTHLY','QUARTERLY','YEARLY')),
 enabled INTEGER NOT NULL DEFAULT 1 CHECK(enabled IN (0,1)), timezone TEXT NOT NULL,
 next_run_at TEXT, last_run_at TEXT, created_at TEXT NOT NULL
);

-- table: risk_assessments
CREATE TABLE risk_assessments(assessment_id TEXT PRIMARY KEY,subject_id TEXT NOT NULL,risk_type TEXT NOT NULL,as_of TEXT NOT NULL,inputs_json TEXT NOT NULL,result_json TEXT NOT NULL,evidence_refs_json TEXT NOT NULL,created_at TEXT NOT NULL);

-- table: schema_migrations
CREATE TABLE schema_migrations (
                    version TEXT PRIMARY KEY,
                    checksum TEXT NOT NULL,
                    applied_at TEXT NOT NULL
                );

-- table: source_checkpoints
CREATE TABLE source_checkpoints (
    source_id TEXT NOT NULL,
    task TEXT NOT NULL,
    checkpoint TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY(source_id, task),
    FOREIGN KEY(source_id) REFERENCES data_sources(source_id)
);

-- table: sqlite_sequence
CREATE TABLE sqlite_sequence(name,seq);

-- table: technical_analysis_runs
CREATE TABLE technical_analysis_runs (
    analysis_id TEXT PRIMARY KEY,
    instrument_id TEXT NOT NULL,
    timeframe TEXT NOT NULL,
    analysis_type TEXT NOT NULL,
    data_hash TEXT NOT NULL,
    result_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY(instrument_id) REFERENCES instruments(instrument_id),
    UNIQUE(instrument_id, timeframe, analysis_type, data_hash)
);

-- table: volatility_surface_points
CREATE TABLE volatility_surface_points (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    underlying_code TEXT NOT NULL,
    expiry_date TEXT NOT NULL,
    strike REAL NOT NULL,
    implied_volatility REAL NOT NULL,
    option_type TEXT NOT NULL,
    source_id TEXT NOT NULL,
    observed_at TEXT NOT NULL,
    UNIQUE(underlying_code, expiry_date, strike, option_type, observed_at)
);


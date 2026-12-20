from medradar.radar.scholar_terms import expand_query, detect_identifier, fts_groups

def test_pfa_and_farawave_expand():
    e = expand_query("脉冲电场消融")
    assert "pulsed field ablation" in e["expanded_terms"] and "pfa" in e["expanded_terms"]
    assert e["language"] == "zh"
    f = expand_query("FARAWAVE 31mm")
    assert any(t == "FARAWAVE" for t in f["expanded_terms"]) and "31mm" in f["expanded_terms"]
    assert len(f["groups"]) == 2

def test_compound_concepts_and_abbrev_guard():
    e = expand_query("血氧运动伪影")
    assert set(e["concepts"]) >= {"oximetry", "motion_artifact"}
    e2 = expand_query("PPG motion artifact")
    assert "oximetry" in e2["concepts"] and "motion_artifact" in e2["concepts"]
    # US/RF/CT/AI must not be blindly expanded
    for q in ("US", "RF", "CT", "AI"):
        assert expand_query(q)["expanded_terms"] == [q]
    assert "pfa" in expand_query("PFA")["expanded_terms"]

def test_identifiers_and_fts():
    assert detect_identifier("PMID 40412875") == {"type": "pmid", "value": "40412875"}
    assert detect_identifier("PMC13713206") == {"type": "pmcid", "value": "PMC13713206"}
    assert detect_identifier("10.1000/xyz.123")["type"] == "doi"
    e = expand_query("脉冲电场消融 电极")
    expr = fts_groups(e)
    assert "pulsed field ablation" in expr and "electrode" in expr and " AND " in expr

def test_dimension_variants():
    e = expand_query("FARAWAVE 31mm")
    assert any("31 mm" == t for t in e["expanded_terms"])
    assert any("31-mm" == t for t in e["expanded_terms"])

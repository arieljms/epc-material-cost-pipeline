import pytest

from ingestion import comtrade, eia, fred


def test_fred_api_json_keeps_raw_values(load_fixture):
    rows = fred.parse_api_json("WPU1017", load_fixture("fred_observations.json"))
    assert [r["observation_date"] for r in rows] == ["2015-01-01", "2015-02-01", "2015-03-01"]
    # '.' is FRED's missing marker; raw layer keeps it, dbt staging drops it.
    assert rows[1]["value"] == "."
    assert all(r["series_id"] == "WPU1017" for r in rows)


def test_fredgraph_csv(load_fixture):
    rows = fred.parse_fredgraph_csv("WPU1017", load_fixture("fredgraph.csv"))
    assert len(rows) == 3
    assert rows[0] == {"series_id": "WPU1017", "observation_date": "2015-01-01", "value": "100.0"}


def test_fredgraph_csv_rejects_wrong_series(load_fixture):
    with pytest.raises(ValueError):
        fred.parse_fredgraph_csv("WPU101706", load_fixture("fredgraph.csv"))


def test_eia_page(load_fixture):
    rows, total = eia.parse_page(load_fixture("eia_spot_prices_page.json"))
    assert total == 3
    assert {r["series_id"] for r in rows} <= {"RBRTE", "RWTC"}
    assert rows[0]["period"] == "2015-01"
    assert rows[0]["payload"]["series"] == rows[0]["series_id"]


def test_comtrade_flows(load_fixture):
    rows = comtrade.parse_flows(load_fixture("comtrade_preview.json"))
    assert len(rows) == 3
    assert all(r["reporter_code"] == 360 and r["cmd_code"] == "7304" for r in rows)
    assert all(set(comtrade.KEY) <= set(r) for r in rows)


def test_comtrade_empty_year_is_not_an_error():
    assert comtrade.parse_flows({"count": 0, "data": [], "error": ""}) == []


def test_comtrade_error_raises():
    with pytest.raises(RuntimeError):
        comtrade.parse_flows({"error": "Maximum number of periods for preview is 1"})

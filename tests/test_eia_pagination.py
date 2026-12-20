"""EIA caps responses at 5,000 rows; check the extractor walks every page."""
from ingestion import eia

CFG = {"route": "petroleum/pri/spt", "frequency": "monthly", "start": "2015-01", "series": ["RBRTE"]}


class FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self._payload


class FakeSession:
    """Serves 7 rows total in pages of the requested length."""
    def __init__(self, total=7):
        self.total = total
        self.offsets = []

    def get(self, url, params, timeout):
        p = dict(params)
        offset, length = int(p["offset"]), int(p["length"])
        self.offsets.append(offset)
        data = [
            {"series": "RBRTE", "period": f"2015-{i + 1:02d}", "value": 50 + i, "units": "$/BBL"}
            for i in range(offset, min(offset + length, self.total))
        ]
        return FakeResponse({"response": {"total": str(self.total), "data": data}})


def test_walks_all_pages(monkeypatch):
    session = FakeSession(total=7)
    monkeypatch.setattr(eia, "make_session", lambda: session)
    rows = eia.extract(CFG, page_size=3)
    assert len(rows) == 7
    assert session.offsets == [0, 3, 6]
    assert len({r["period"] for r in rows}) == 7
    assert all(r["value"] == str(int(r["value"])) for r in rows)

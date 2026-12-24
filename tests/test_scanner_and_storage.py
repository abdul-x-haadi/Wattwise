import io
import json
from types import SimpleNamespace

import pytest
from PIL import Image

from wattwise.services import bill_scanner as b
from wattwise.services import storage


def photo(size=(400, 800), exif=None):
    out = io.BytesIO()
    Image.new("RGB", size, "white").save(out, "JPEG", **({"exif": exif} if exif else {}))
    return out.getvalue()


class FakeClient:
    def __init__(self, *replies):
        self.replies, self.calls = list(replies), []
        self.interactions = self

    def create(self, **kw):
        self.calls.append(kw)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return SimpleNamespace(output_text=reply)


class ApiError(Exception):
    def __init__(self, status_code):
        super().__init__("boom secret-key")
        self.status_code = status_code


GOOD = json.dumps({"is_electricity_bill": True, "units_consumed": 236, "charges": [{"label": "GST", "amount": 10}]})


def test_image_is_cropped_and_stripped():
    exif = Image.Exif()
    exif[0x010E] = "private"
    img = Image.open(io.BytesIO(b.prepare_image(photo(exif=exif), 0.25, 0.75)))
    assert img.size == (400, 400) and not dict(img.getexif())


def test_bad_image():
    with pytest.raises(b.ScanError):
        b.prepare_image(b"not an image")


def test_scan_reads_fields_and_does_not_store():
    client = FakeClient(GOOD)
    data = b.scan(photo(), "k", client=client)
    assert data.units_consumed == 236 and data.amount_payable is None
    assert client.calls[0]["store"] is False


def test_scan_falls_back_when_model_is_missing():
    client = FakeClient(ApiError(404), GOOD)
    b.scan(photo(), "k", client=client)
    assert [c["model"] for c in client.calls] == [b.DEFAULT_MODEL, b.FALLBACK_MODEL]


@pytest.mark.parametrize("reply", [ApiError(401), ApiError(429), ApiError(503), OSError("x"), "not json", json.dumps({"is_electricity_bill": False})])
def test_scan_errors_are_friendly(reply):
    with pytest.raises(b.ScanError) as e:
        b.scan(photo(), "k", client=FakeClient(reply))
    assert "secret-key" not in str(e.value)


def test_no_personal_fields_in_schema():
    names = " ".join(b.BillData.model_fields)
    assert not any(x in names for x in ("name", "address", "account", "cnic", "phone", "meter"))


def test_profile_round_trip():
    p = storage.default_profile()
    assert storage.normalise(json.loads(storage.dumps(p))) == p


def test_profile_is_cleaned():
    p = storage.default_profile()
    p["home"]["load_kw"] = "lots"
    p["limit"]["threshold"] = -5
    p["schedule"] = {"mode": "official", "feeder": "NOWHERE|FAKE", "custom": ["junk"]}
    p["tasks"].append({"name": "broken"})
    q = storage.normalise(p)
    assert q["home"]["load_kw"] == 2 and q["limit"]["threshold"] == 10
    assert q["schedule"] == {"mode": "none", "feeder": None, "custom": []} and len(q["tasks"]) == 3


@pytest.mark.parametrize("raw", [[], {}, {"version": 1, "appliances": [{"name": "x"}]}, {"version": 1, "appliances": [{"name": "x", "watts": "NaNa"}]}])
def test_bad_profiles_rejected(raw):
    with pytest.raises(ValueError):
        storage.normalise(raw)


def test_local_save(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "LOCAL_PROFILE", tmp_path / "p" / "profile.json")
    assert storage.load_local() is None
    storage.save_local(storage.default_profile())
    assert storage.load_local() == storage.default_profile()

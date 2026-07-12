from app.security import license_key, safe_filename, valid_txid
from app.services import PLANS
def test_plan_prices_are_configured():
    assert PLANS["1d"][0] == 3500 and PLANS["permanent"][1] is None
def test_license_key_is_random_and_structured():
    assert license_key().startswith("MVN-") and license_key() != license_key()
def test_input_safety():
    assert safe_filename("../../test file.exe") == "test_file.exe"
    assert valid_txid("abcDEF12_-") and not valid_txid("bad id")

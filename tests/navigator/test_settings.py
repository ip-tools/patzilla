import pytest

from patzilla.navigator.settings import SOFTWARE_CHANGES_URL, get_software_release_url


@pytest.mark.parametrize(
    "version",
    [
        "0.170.0.post281+gf76af7ee.d20261207",
        "0.170.0.post281",
        "0.170.0.dev1",
    ],
)
def test_software_release_url_development_version(version):
    assert get_software_release_url(version) == SOFTWARE_CHANGES_URL


def test_software_release_url_release_version():
    assert get_software_release_url("0.170.0") == "https://github.com/ip-tools/patzilla/releases/tag/0.170.0"

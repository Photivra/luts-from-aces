"""Unit tests of tools/check_upstream.py. PyPI is never contacted: main() takes a fake."""

import pytest

from tools import check_upstream


def document(*versions: str, yanked: tuple[str, ...] = (), empty: tuple[str, ...] = ()) -> dict:
    return {
        "releases": {
            version: [] if version in empty else [{"yanked": version in yanked}]
            for version in versions
        }
    }


def repository(tmp_path, pin: str = "opencolorio==2.6.0\nnumpy==2.5.5\n"):
    (tmp_path / "requirements.in").write_text(pin, encoding="utf-8")
    return tmp_path


def test_pinned_version():
    assert check_upstream.pinned_version("numpy==1.0\nopencolorio==2.6.0\n") == "2.6.0"
    with pytest.raises(check_upstream.UpstreamError, match="does not pin opencolorio"):
        check_upstream.pinned_version("opencolorio>=2.6\n")


def test_newest_release_compares_numbers_and_skips_what_is_not_final():
    listed = document("2.9.0", "2.10.1", "2.10.0", "3.0.0rc1", "3.0.0", "4.0.0", yanked=("3.0.0",), empty=("4.0.0",))
    assert check_upstream.newest_release(listed) == "2.10.1"


@pytest.mark.parametrize("listed", [{}, document("3.0.0b1"), document("3.0.0", yanked=("3.0.0",))])
def test_newest_release_refuses_a_document_without_one(listed):
    with pytest.raises(check_upstream.UpstreamError, match="no final release"):
        check_upstream.newest_release(listed)


def test_main_up_to_date(tmp_path, capsys):
    assert check_upstream.main(repository(tmp_path), lambda: document("2.5.0", "2.6.0")) == 0
    assert capsys.readouterr().out == "OpenColorIO 2.6.0 is the newest release\n"


def test_main_newer_release(tmp_path, capsys):
    assert check_upstream.main(repository(tmp_path), lambda: document("2.6.0", "2.6.1")) == 10
    assert capsys.readouterr().out == "OpenColorIO 2.6.1 is newer than the pinned 2.6.0\n"


def test_main_reports_what_stops_the_check(tmp_path, capsys):
    def offline():
        raise OSError("no network")

    assert check_upstream.main(repository(tmp_path), offline) == 1
    assert capsys.readouterr().err == "check_upstream: no network\n"
    assert check_upstream.main(repository(tmp_path, "numpy==1\n"), lambda: document("2.6.0")) == 1
    assert "does not pin opencolorio" in capsys.readouterr().err


def test_main_uses_the_repository_by_default(capsys):
    assert check_upstream.main(fetch_document=lambda: document("2.6.0")) == 0
    assert "2.6.0 is the newest release" in capsys.readouterr().out

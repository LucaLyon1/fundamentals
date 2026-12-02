import pytest

from app.retry import with_retry


class Transient(Exception):
    pass


def flaky(failures: int, exc: type[Exception] = Transient):
    calls = {"n": 0}

    def call():
        calls["n"] += 1
        if calls["n"] <= failures:
            raise exc("échec")
        return "ok"
    return call, calls


def test_custom_error_is_retried():
    call, calls = flaky(2)
    sleeps = []
    assert with_retry(call, 3, 1.0, sleeps.append, errors=(Transient,)) == "ok"
    assert calls["n"] == 3
    assert len(sleeps) == 2


def test_error_outside_errors_is_not_retried():
    call, calls = flaky(1, ValueError)
    with pytest.raises(ValueError):
        with_retry(call, 3, 1.0, lambda _: None, errors=(Transient,))
    assert calls["n"] == 1


def test_default_errors_ignore_custom_error():
    call, calls = flaky(1)
    with pytest.raises(Transient):
        with_retry(call, 3, 1.0, lambda _: None)
    assert calls["n"] == 1

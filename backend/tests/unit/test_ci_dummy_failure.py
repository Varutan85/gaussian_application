"""T-007 の CI 動作確認用のダミー（マージしない）。わざと lint・型・テストを失敗させる。"""
import os


def add(a: int, b: int) -> int:
    return str(a + b)


def test_dummy_failure():
    assert add(1, 2) == 4

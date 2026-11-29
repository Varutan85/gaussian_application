"""T-007 の CI 動作確認用のダミー（マージしない）。わざとテストを失敗させる。"""


def test_dummy_failure() -> None:
    assert 1 + 1 == 3

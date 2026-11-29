"""pytest 全体の設定（担当：環境構築AI）。

テストの共通フィクスチャはここではなく `tests/conftest.py`（QA）に置く。
"""

import pytest

# pytest はテストが1件も集まらないと終了コード 5 を返す。
# 骨組みの段階（T-005）では「0件でも成功」とするため、5 を 0 に読み替える。
# 最初のテストが入ったら（T-101 以降）、この読み替えは削除してよい。
_NO_TESTS_COLLECTED = 5


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    if exitstatus == _NO_TESTS_COLLECTED:
        session.exitstatus = 0

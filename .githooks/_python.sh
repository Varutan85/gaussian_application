# フック共通：Python を探して rules.py を実行する（Windows の Git Bash でも動くように）。
# 見つからなければ判定を飛ばして警告だけ出す（CI で同じ判定が走るため）。
run_rules() {
  dir=$(git rev-parse --show-toplevel)/.githooks/checks
  for py in python3 python "py -3"; do
    if $py -c "import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)" >/dev/null 2>&1; then
      PYTHONIOENCODING=utf-8 $py "$dir/rules.py" "$@"
      return $?
    fi
  done
  echo "[githooks] Python 3.9 以上が見つからないため判定を飛ばしました（CI で判定されます）" >&2
  return 0
}

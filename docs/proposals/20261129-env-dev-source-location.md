# 改善提案：開発中のコードの置き場所（Windows の D: か、WSL の Ubuntu の中か）

- 日付：2026-11-29
- 提案者：env（T-004 の実施セッション。人間の依頼で記録）
- 宛先：人間（判定）→ 環境構築AI（T-006 で実測・反映）
- 優先度：中（T-006 の途中までに必要。T-001 には影響しない）
- **判定：2026-11-29 Varutan85 が承認**（T-006 で案 A と案 B を実測してから決める。§「暫定判断」のとおり T-006 では bind mount 元を A／B どちらでも動く形にする）。結論が出たら `PROJECT.md` §4.2 の改訂案を PM が作る。記録：`PROJECT.md` §10（Issue #19）
- Issue：#9

## 論点

1. `PROJECT.md` §4.2 は、**コードを `D:\共有\claude_dev\gaussian_application`（Windows 側、日本語を含むパス）に置く**と定めている。モデル・画像・生成データは Docker ボリュームに置き、コードのフォルダに bind mount しない。
2. 一方、T-006（`tasks.md`）の開発用 compose は、**backend のソースを bind mount** し、Vite の dev server も動かす計画になっている。
3. コンテナは WSL2 の VM の中（Docker Desktop の `docker-desktop`）で動く（`docs/setup/00-wsl-docker-overview.md`）。Windows 側のフォルダを bind mount すると、Windows と VM の境界をまたいでファイルを読み書きすることになり、一般に次の問題が起きやすい。
   - **読み書きが遅い**（`npm install`、`node_modules` の走査、pytest の収集などで顕著）。
   - **ファイルを保存しても変更通知がコンテナに届かない**。そのため Vite の HMR や uvicorn の `--reload` が効かない、または遅れる。
   - Docker・WSL の公式ドキュメントでも、bind mount するソースは Linux 側のファイルシステムに置くことが推奨されている（T-006 で一次情報を再確認すること）。
4. 一方で、コードを Ubuntu の中に移すと、Windows から見る場所が `\\wsl.localhost\Ubuntu\home\<user>\...` に変わる。エクスプローラー、VS Code（WSL 拡張）、Claude デスクトップアプリのフォルダ接続など、人間と AI の作業の仕方に影響する。

## 選択肢

| 案 | 内容 | 利点 | 欠点・リスク |
|---|---|---|---|
| A | 現状維持。コードは `D:\共有\...`、開発用 compose で bind mount する。変更検知はポーリングで補う（Vite の `server.watch.usePolling`、uvicorn／WatchFiles のポーリング） | 置き場所・作業の仕方が変わらない。`PROJECT.md` の変更が不要 | I/O が遅い。ポーリングは CPU を食い、反映も遅れる。日本語を含むパスで動かないツールがあるかもしれない |
| B | **開発用のクローンを Ubuntu の中に置く**（例：`~/dev/gaussian_application`）。compose はそこから bind mount する。`D:\共有\...` のクローンは使わない（または参照用） | I/O が速く、変更通知が届く。日本語パス問題もなくなる。CI（ubuntu）と同じ条件で作業できる | 作業場所が変わる（VS Code は WSL 拡張で開く）。Claude デスクトップアプリから `\\wsl.localhost\...` のフォルダを接続できるか**未確認**。`PROJECT.md` §4.2 の変更が必要 |
| C | 開発中も bind mount せず、変更のたびにイメージを作り直す | 置き場所の問題が起きない | 反映が遅く、開発の回し方として非現実的 |

## 提案（推奨案と理由）

- **T-006 で A と B を実測してから決める**ことを提案する。測る項目は次の3つ。
  1. backend のコード変更から、uvicorn の再読み込みまでの時間
  2. frontend の HMR の反映時間
  3. `npm install`／`pytest` の所要時間
- 見込みとしては **B を推奨**する（確信度：中）。開発用の構成は bind mount を前提にしているので、公式に推奨される配置に合わせたほうが、後の工程（工程5の実装・テスト）で何度も効いてくる。
- 判断を変える条件：
  - Claude デスクトップアプリ（または今後使う AI の実行環境）から Ubuntu の中のフォルダを扱えない場合は、A（ポーリング）にする。
  - A の実測で十分に速い場合（目安：変更の反映が 2 秒以内）も、A にする。

## 暫定判断（返事を待つ間の扱い）

- T-001（TripoSplat スパイク）は、この論点と関係なく進めてよい。スパイクはコードを頻繁に書き換えず、重み・データは Docker ボリュームに置くため。
- T-005（骨組み）も、置き場所に依存しない内容（パスを決め打ちしない）で進める。
- T-006 では、bind mount 元のパスを環境変数（または compose の相対パス）にして、A と B のどちらでも動くようにしておく。

## 影響範囲

- `PROJECT.md` §4.2（B を採用した場合。人間の承認が必要）
- `tasks.md` T-006（実測項目の追加）
- `docs/setup/`（B を採用した場合：Ubuntu の中へのクローン手順、VS Code の WSL 拡張、git の設定）
- `.claude/bootstrap/README.md` §C（PC の作業フォルダの扱い。汎用文書なので、固有の値を書かずに「ソースの置き場所は実行環境に合わせて決める」程度の追記を検討）

# プロジェクト初期構築手順（工程0：ブートストラップ）

> 種別：**汎用**。プロジェクト固有の値は書かない（`CLAUDE.md` §8）。値は `<…>` のプレースホルダーで示す。
> 対象：人間（初回のみ）。AI は手順の確認と、`PROJECT.md` の雛形の記入を手伝う。
> 所要時間の目安：アカウント単位の設定（A）が初回のみ 30〜45分、プロジェクト単位の準備（B）が 20〜30分。
> 画面の名称と挙動は 2026-11-15 に公式ドキュメントで確認した（末尾の「参考」）。変わっていたら本書を直す。

---

## 0. この手順の位置づけ（何をここでやり、何をやらないか）

このプロジェクトの開発プロセス（`CLAUDE.md` §3 の工程1〜9）を**始める前に、人間が一度だけ整える土台**です。ここを済ませておけば、各セッションで同じ説明や環境調査を繰り返さずに済み、PC 以外（ブラウザ・スマホ）からも作業を進められます。

```mermaid
flowchart LR
  A["A. アカウント単位の設定<br/>（初回のみ）"] --> B["B. プロジェクト単位の準備<br/>（プロジェクトごと）"]
  B --> P1["工程1 要件・ルール策定<br/>（PROJECT.md を完成させる）"]
  P1 --> P2["工程2〜3 設計"]
  P2 --> P4["工程4 実行環境・CI 基盤<br/>（環境構築AI）"]
  P4 --> P5["工程5〜7 実装・レビュー"]
  P5 --> P8["工程8 CD<br/>（環境構築AI）"]
```

| 範囲 | どこで扱うか | 例 |
|---|---|---|
| **Claude の設定、GitHub の最小準備、汎用ファイルの配置、作業場所のルール** | **本書（工程0）** | GitHub 連携、ネットワーク許可、空リポジトリ、`CLAUDE.md`・`.claude/` のコピー |
| プロジェクト固有の実行環境（言語ランタイム、コンテナ、GPU、OS 機能） | 工程4（環境構築AI が `docs/setup/` に手順書を書く） | WSL・Docker の導入、`.wslconfig` |
| リポジトリの骨組み、lint・型・テストのツール設定 | 工程4 | `pyproject.toml`、`package.json` |
| **CI** と、CI を前提にしたブランチ保護（必須チェック・承認） | 工程4（CI 構築タスク） | GitHub Actions、`main` の保護ルール、Issue テンプレート |
| **CD**、デプロイ・運用手順 | 工程8 | 本番相当の構成、バックアップ手順 |

- 本書は**どのプロジェクトでも同じ**内容だけを扱う。CI/CD は使う言語・ツール・デプロイ先で中身が変わるため、工程4・8でプロジェクトごとに作る。
- 本書で作るブランチ設定は「マージ方式」だけ。必須チェック付きの保護は CI ができてから工程4で設定する（チェック対象が無いと設定できないため）。
- **GitHub の無料プランでは、Private リポジトリにブランチ保護（ルールセットを含む）を設定できない。** 保護が必要なら、GitHub Pro 以上にするか、リポジトリを公開する。どちらもしない場合は、「`main` に直接 push しない」「マージは PR からマージコミットで行う」を運用ルールとして守り、`PROJECT.md` §4 にその旨を書く（B-1）。

---

## A. アカウント単位の設定（初回のみ。2つ目以降のプロジェクトでは飛ばす）

### A-1. GitHub アカウント
- 実行する場所：ブラウザ（github.com）
- 操作：
  1. アカウントを用意し、2段階認証を有効にする。
  2. 設定 > Emails で「Keep my email addresses private」を ON にし、表示される noreply アドレス（`<ID>+<ユーザー名>@users.noreply.github.com`）を控える。コミットの作者にはこれを使う。
- 確認：設定 > Emails に noreply アドレスが表示されている。

### A-2. PC の git
- 実行する場所：PC のターミナル（PowerShell／Terminal）
- 操作：
  ```bash
  git config --global user.name "<GitHubのユーザー名>"
  git config --global user.email "<A-1 の noreply アドレス>"
  ```
- 確認：`git config --global user.email` が noreply アドレスを返す。
- 任意：GitHub CLI（`gh`）を入れて `gh auth login`。Issue・PR の操作を PC から AI に頼みやすくなる。

### A-3. Claude に GitHub をつなぐ（2種類あり、役割が違う）

| つなぎ方 | できること | できないこと | 設定する場所 |
|---|---|---|---|
| **GitHub 連携（コネクタ）** | プロジェクトやチャットにリポジトリの**ファイルを読み込む**（読み取り専用） | push、Issue・PR・履歴の参照、自動の最新化（手動で「Sync now」） | Claude の **カスタマイズ > コネクタ > GitHub Integration > 接続** |
| **Claude GitHub App（クラウドセッション用）** | クラウド上で clone・編集・コミットして**ブランチを push** する。PC が無くても作業できる | — | **claude.ai/code** を開くと表示される案内から App をインストールし、対象リポジトリへのアクセスを許可する |

- 個人リポジトリなら、App のアクセス範囲は「選んだリポジトリのみ」にして、プロジェクトを作るたびに追加するのが安全。
- 確認：claude.ai/code でリポジトリの一覧に対象が出る。

### A-4. ネットワークの許可（PC 上でのシェル作業の範囲を決める）
- 実行する場所：Claude の **設定 > Capabilities**（Team／Enterprise プランでは管理者が **Organization settings > Capabilities** で設定）
- 項目と、PC 上のシェル（デスクトップアプリでフォルダをつないだ作業）でできること：

| Allow network egress／Domain allowlist | パッケージの導入 | GitHub から clone・fetch・pull | GitHub へ push |
|---|---|---|---|
| オフ | ✗ | ✗ | ✗ |
| None（＋ Additional allowed domains） | ✗（追加したドメインのみ可） | ✗ | ✗ |
| **Package managers only** | ✓ | ✓ | **✗（push は常にブロック）** |
| All domains | ✓ | ✓ | ✓ |

- **推奨は「Package managers only」**。PC 上ではコードの取得と依存の導入ができ、push は次のどちらかで行う：
  - PC 上で人間が自分のターミナルから `git push` する。
  - クラウドセッション（A-3 の App）に push を頼む。PC でコミットした内容をクラウドに渡して push してもらえる。
- 「All domains」にすると PC 上から直接 push できるが、どのサイトにも通信できるようになる。便利さと安全性を比べて決める。
- 確認：設定を変えたら**新しいチャットで**試す（実行中のチャットには反映されないことがある）。PC 上で `git ls-remote https://github.com/<owner>/<repo>` が通れば取得系は OK。

### A-5. Claude デスクトップアプリ
- PC 上のフォルダで作業する（実機・GPU を使う作業、手元のファイルの編集）ためにインストールしておく。
- 確認：アプリでチャットを開き、作業フォルダを追加できる。

---

## B. プロジェクト単位の準備（プロジェクトごと）

### B-1. GitHub に空のリポジトリを作る
- 実行する場所：ブラウザ（github.com/new）
- 操作：名前 `<repo>`、公開範囲は **Private**（`PROJECT.md` §4 で変える場合を除く）。README・.gitignore・ライセンスは**付けない**（B-3 で入れる）。
- 続けて、リポジトリの Settings > General > **Pull Requests** で：
  - 「Allow merge commits」だけを ON、「Allow squash merging」「Allow rebase merging」を OFF（`CLAUDE.md` §7.2）。
  - 「Automatically delete head branches」を ON（マージ後のブランチを自動で消す）。
- A-3 の Claude GitHub App のアクセス対象にこのリポジトリを追加する（「選んだリポジトリのみ」の場合）。
- ブランチ保護を使えるか確認する：無料プランの Private リポジトリでは使えない（§0）。使えない場合は `PROJECT.md` §4 に「`main` の保護は運用ルールで行う」と書く。
- 確認：`git ls-remote https://github.com/<owner>/<repo>` がエラーなく終わる（空なので何も表示されない）。

### B-2. PC の作業フォルダ
- 実行する場所：PC のターミナル
- 操作：
  ```bash
  git clone https://github.com/<owner>/<repo>.git "<作業フォルダの親>/<repo>"
  ```
- 作業フォルダの場所の注意（実行環境の詳細は工程4で決める）：
  - コンテナや別 OS（WSL 等）から使う予定があるなら、日本語・空白を含むパスはなるべく避ける。避けられない場合は `PROJECT.md` §4 に明記する。
  - 大きなデータ・モデル・生成物はリポジトリの外に置く前提で考える（`.gitignore` で除外）。

### B-3. 汎用ファイルを入れて最初のコミット
- 前のプロジェクト（または汎用テンプレートのリポジトリ）から、次をそのままコピーする：
  - `CLAUDE.md`
  - `.claude/`（`agents/`、`skills/`、`README.md`、`bootstrap/`）
- 作るもの：
  - `PROJECT.md`：`.claude/bootstrap/PROJECT.template.md` をコピーし、わかる範囲で §1（目的）と §4（技術スタックの候補）を埋める。残りは工程1で PM と完成させる。
  - `.gitignore`：最低限 `.env`、`*.local.*`、OS・エディタのゴミ（`.DS_Store`、`Thumbs.db`、`.vscode/`）。言語別の項目は工程4で足す。
- コミットと push：
  ```bash
  git add -A
  git commit -m "init: initial commit"
  git push -u origin main
  ```
  - `main` に直接 push するのはこの最初のコミットだけ。以降は作業ブランチ → PR → マージコミット（`CLAUDE.md` §7）。
- 確認：GitHub のリポジトリ画面に `CLAUDE.md`・`PROJECT.md`・`.claude/` が見える。

### B-4. Claude のプロジェクトを作る
- 実行する場所：claude.ai（またはデスクトップアプリ）のプロジェクト画面
- 操作：
  1. プロジェクトを作り、説明に「目的（1〜3行）」と「プロセスの目的」を書く。
  2. ナレッジの「＋」> **GitHub** で B-1 のリポジトリを追加する。ブランチは `main`、対象は `CLAUDE.md`・`PROJECT.md`・`design.md`・`tasks.md`・`docs/`・`.claude/README.md` を目安に選ぶ。ソースコード全体は入れない（大きくなるとコンテキストを圧迫する）。
- ルール：
  - **リポジトリにあるファイルを、プロジェクトのドキュメントとして手で複製しない。** 正本は GitHub だけにする（二重管理になり、古い版を読む原因になる）。
  - 同期は自動ではない。PR をマージしたら「Sync now」を押す。
  - 同期対象は `main`。作業ブランチの内容はマージするまでプロジェクトから見えない。長く使うブランチを作らず、こまめにマージする。
- 確認：プロジェクトのナレッジに選んだファイルが表示される。

### B-5. 動作確認（両方の作業場所から）
| 確認 | 期待される結果 |
|---|---|
| クラウドセッション（claude.ai/code）でリポジトリを開き、「`CLAUDE.md` を読んで工程と担当範囲を要約して」と頼む | 要約が返る（clone できている） |
| 同じクラウドセッションで、試しのブランチを作って push してもらう（確認後に GitHub 上で削除） | GitHub にブランチが現れる |
| デスクトップアプリで作業フォルダをつなぎ、`git status` と `git fetch` を実行してもらう | どちらもエラーにならない（A-4 が「Package managers only」以上の場合） |

---

## C. 作業場所のルール（PC とクラウドの使い分け）

どこで作業しても、**GitHub を唯一の正本にする**。PC の作業フォルダとクラウドの作業環境は、どちらも GitHub の写しにすぎない。

```mermaid
flowchart LR
  GH[("GitHub<br/>正本")]
  PC["PC の作業フォルダ<br/>（実機・GPU・手元ファイル）"]
  CL["クラウドセッション<br/>（ブラウザ・スマホから。終われば消える）"]
  PROJ["Claude のプロジェクト<br/>（main の読み取り専用の写し）"]
  GH -- "開始時に pull" --> PC
  PC -- "終了時に push<br/>（人間、またはクラウド経由）" --> GH
  GH -- "開始時に clone" --> CL
  CL -- "終了時に push" --> GH
  GH -- "マージ後に Sync now" --> PROJ
```

| 作業 | 場所 |
|---|---|
| 文書（設計・提案・タスク・ペルソナ定義）の編集、PR の作成、レビュー | **どこでもよい**（PC が無くてもクラウドで進められる） |
| 実機・GPU を使う作業（技術スパイク、GPU テスト、実機計測）、PC 上のコンテナの起動 | **PC のみ** |
| 手元にしかないファイル（写真・計測ログ等）を扱う作業 | PC（必要ならリポジトリか共有場所に置いてからクラウドで） |

- **始めるとき**：PC では `git pull`、クラウドは GitHub から最新を clone する（自動）。
- **終わるとき**：必ずコミットして push する。クラウドの作業環境はセッションが終わると消えるので、push していない変更は残らない。PC でも、未 push の変更は外から見えない。
- **同じファイルを2か所で同時に触らない。** PC に未コミットの変更を残したまま外で同じ文書を編集すると競合する。
- 引き継ぎ（`session-handoff` スキル）に「push 済みか」「どのブランチか」を必ず書く。

---

## D. 完了チェックリスト

| # | 項目 | 単位 | 済 |
|---|---|---|---|
| 1 | GitHub：2段階認証、noreply アドレス | アカウント | [ ] |
| 2 | PC の git：user.name／user.email | アカウント | [ ] |
| 3 | Claude：GitHub 連携（コネクタ）を接続 | アカウント | [ ] |
| 4 | Claude：Claude GitHub App をインストール | アカウント | [ ] |
| 5 | Claude：ネットワーク許可（推奨 Package managers only） | アカウント | [ ] |
| 6 | Claude デスクトップアプリ | アカウント | [ ] |
| 7 | 空の Private リポジトリ、マージ方式（マージコミットのみ）、App のアクセス対象に追加、ブランチ保護の可否を `PROJECT.md` §4 に記録 | プロジェクト | [ ] |
| 8 | PC に clone | プロジェクト | [ ] |
| 9 | `CLAUDE.md`・`.claude/`・`PROJECT.md`（雛形）・`.gitignore` を初回コミット | プロジェクト | [ ] |
| 10 | Claude のプロジェクト作成、GitHub 同期（`main`）、手動の複製を置かない | プロジェクト | [ ] |
| 11 | B-5 の動作確認（クラウドで push、PC で fetch） | プロジェクト | [ ] |

すべて済んだら、新しいセッションでマネージャーAI（`.claude/agents/project-manager.md`）を起動し、工程1（`PROJECT.md` の完成）に進む。

---

## うまくいかないとき

| 症状 | 原因 | 対処 |
|---|---|---|
| PC 上の `git fetch`／`git clone` が 403 で失敗する | A-4 のネットワーク許可がオフ、または None | 「Package managers only」以上にして、新しいチャットで試す |
| PC 上の `git push` が「only git clone, git fetch and plain downloads…」で失敗する | 「Package managers only」では push は仕様でブロックされる | 人間が自分のターミナルで push する／クラウドセッションに push を頼む／「All domains」にする |
| クラウドセッションでリポジトリが一覧に出ない | Claude GitHub App のアクセス対象に入っていない | GitHub の Settings > Applications > Installed GitHub Apps > Claude > Configure で対象リポジトリを追加 |
| プロジェクトから見える内容が古い | 同期は手動。または作業ブランチが未マージ | PR をマージしてから「Sync now」 |
| ブランチ保護の設定で「Upgrade to GitHub Pro or make this repository public」と出る | 無料プランの Private リポジトリでは使えない | GitHub Pro にする／公開する／運用ルールで守る（§0） |
| PC 上のシェルで SSH の URL（`git@github.com:`）が使えない | PC 上のシェルは HTTPS のみ対応 | `https://github.com/` の URL を使う |

## 元に戻す方法
- Claude GitHub App：GitHub の Settings > Applications > Installed GitHub Apps から削除、またはアクセス対象を外す。
- GitHub 連携（コネクタ）：Claude の カスタマイズ > コネクタ から切断。
- ネットワーク許可：設定 > Capabilities で戻す。

## 参考（2026-11-15 確認）
- Network access for shell commands（PC 上のシェルが届く範囲、push の制限）：https://claude.com/docs/cowork/guide/network-access.md
- GitHub integration（プロジェクトへの同期、Sync now）：https://claude.com/docs/connectors/github
- Claude Code on the web（クラウドセッション、Claude GitHub App）：https://code.claude.com/docs/en/web-quickstart

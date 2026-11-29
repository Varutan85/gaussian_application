# 03. GitHub リポジトリ設定と CI の使い方

> 対象タスク：T-007（tasks.md）、Issue #15
> 作成：2026-11-29（環境構築AI）／改訂：2026-11-29（人間がリポジトリを**公開**に変更。ルールセットを使う 3B を現行の手順にし、fork からの PR とシークレット漏えい防止の設定を追加）
> 所要時間の目安：10〜15分（すべてブラウザの GitHub 画面。再起動なし）
> 必要な権限：リポジトリの **Admin**（オーナーの人間のみ。AI は設定を変えない）
> 書き方の型：スキル `manual-setup-guide`（`CLAUDE.md` §2.5「事前確認 → バックアップ → 実施 → 事後確認」）
> 画面の名称は 2026-11-29 時点の GitHub のもの。変わっていたら本書を直す（末尾の「参考」）。

---

## 0. まとめ（先に読む）

- CI は `.github/workflows/ci.yml`。PR を作る・PR に push する・`main` に push すると自動で走る。
- 見るべきチェックは **`ci-ok` の1つだけ**（backend・frontend の全ジョブの結果をまとめたもの）。
- **このリポジトリは 2026-11-29 に公開（Public）にした。** 無料プランでも公開リポジトリならルールセットが使えるので、§3B で `main` を守る（CI の `ci-ok` が緑でないとマージできない、force push・削除の禁止、マージコミットのみ）。
  - 公開前（Private＋無料プラン）は、ブランチ保護・ルールセットの API が `Upgrade to GitHub Pro or make this repository public to enable this feature.`（HTTP 403）を返し、使えなかった。非公開に戻した場合は §3A（運用ルール）に戻る。
  - ルールセットがあっても、**マージするのは人間だけ**で、マージ前に §4 のチェックリストを確認する（`CLAUDE.md` 7.6 原案、`docs/proposals/20261129-env-t007-git-flow-and-branch-protection.md`）。
- 公開リポジトリなので、**誰でも中身と履歴を読める・fork できる**。秘密情報・個人情報を入れないこと（手順 2b で GitHub の自動検出も有効にする）。公開直前の精査結果は §6。

```mermaid
flowchart LR
  I["Issue 起票<br/>（作業する AI）"] --> B["ブランチ作成<br/>type/番号-概要"]
  B --> P["PR 作成<br/>（作業する AI）"]
  P --> C{"CI: ci-ok"}
  C -- 失敗 --> F["AI が修正して push"]
  F --> C
  C -- 成功 --> R["人間がレビュー<br/>（§4 チェックリスト）"]
  R -- 差し戻し --> F
  R -- OK --> M["人間がマージ<br/>（マージコミットのみ）"]
```

## 1. チェックリスト

| # | 項目 | 事前確認の結果 | 実施／スキップ | 事後確認 | 実施日 |
|---|---|---|---|---|---|
| 1 | マージ方式（マージコミットのみ） | AI が API で確認：Squash 無効・Rebase 無効・マージコミット有効（2026-11-29） | スキップ見込み（目的の状態） | | |
| 2 | Actions の権限（GitHub 製の Action のみ、トークンは読み取り、fork からの PR は承認制） | （API は AI の環境から読めないため画面で確認） | | | |
| 2b | シークレットの漏えい防止（Secret Protection・Push protection） | AI が API で確認：どちらも disabled（2026-11-29） | 実施 | | |
| 3 | `main` の保護（3B：ルールセット） | AI が API で確認：公開済み、ルールセットは0件（2026-11-29） | 3B | | |
| 4 | マージ前チェックリストの運用開始 | — | — | — | |
| 5 | CI の動作確認（ダミー PR） | — | AI が実施（§5） | | |

**実施後に AI に伝えてほしいもの**：各手順の事後確認の結果（「OK」または画面に表示された値）。スクリーンショットでもよい。

---

## 手順 1. マージ方式を「マージコミットのみ」にする

- 実行する場所：ブラウザ > GitHub > リポジトリ > **Settings > General** > 「Pull Requests」欄
- 根拠：`CLAUDE.md` §7.2（Squash 禁止・Rebase も使わない）

#### 1-1. 事前確認
「Pull Requests」欄のチェックボックスを見る（変更はしない）。

| 結果 | 状態 | 次にやること |
|---|---|---|
| 「Allow merge commits」だけにチェック、「Allow squash merging」「Allow rebase merging」はチェックなし | 目的の状態 | **1-2・1-3 をスキップ**し、1-4 だけ行う |
| Squash または Rebase にチェックがある | 未設定 | 1-2 へ |
| 「Allow merge commits」にチェックがない | 想定外 | **中止**し、画面を AI に見せて相談 |

> 2026-11-29 に AI が API（`GET /repos/{owner}/{repo}`）で確認した値：`allow_merge_commit: true`、`allow_squash_merge: false`、`allow_rebase_merge: false`、`delete_branch_on_merge: true`。目的の状態なので、通常はスキップでよい。

#### 1-2. バックアップ
- 対象：変更前のチェック状態。**画面のスクリーンショットを1枚撮る**（リポジトリの外に保存。保存先は `PROJECT.md` §4.2）。
- 戻し方：スクリーンショットのとおりにチェックを戻す。
- 台帳：設定値の控えだけなので `docs/setup/backup-log.md` への記録は任意。

#### 1-3. 実施
1. 「Allow merge commits」にチェック。
2. 「Allow squash merging」「Allow rebase merging」のチェックを外す。
3. （推奨）「Automatically delete head branches」にチェック（マージ後のブランチを自動で消す）。
4. 変更は即時保存される（保存ボタンはない）。

#### 1-4. 事後確認
- 同じ画面で、1-1 の「目的の状態」になっている。
- 任意の PR を開き、マージボタン右の ▼ に「Create a merge commit」しか出ない。

| 症状 | 原因 | 対処 |
|---|---|---|
| ▼ に Squash／Rebase が残る | ページが古い | 再読み込みする |

---

## 手順 2. GitHub Actions の権限を最小にする

- 実行する場所：ブラウザ > リポジトリ > **Settings > Actions > General**
- 根拠：`CLAUDE.md` §5.2（公開する口・権限は必要最小限）。`ci.yml` は GitHub 製の Action（`actions/checkout`・`actions/setup-python`・`actions/setup-node`）しか使わず、リポジトリへの書き込みも不要。

#### 2-1. 事前確認
次の2か所を見る（変更しない）。

| 場所 | 目的の値 |
|---|---|
| 「Actions permissions」 | 「Allow 〈オーナー名〉, and select non-〈オーナー名〉, actions and reusable workflows」で、「Allow actions created by GitHub」にチェック |
| 「Require actions to be pinned to a full-length commit SHA」 | チェック（2026-11-29 人間が有効化。`ci.yml` の Action はコミットの SHA で固定済み） |
| 「Workflow permissions」 | 「Read repository contents and packages permissions」 |
| 「Approval for running fork pull request workflows from contributors」 | 「Require approval for all external contributors」 |

| 結果 | 次にやること |
|---|---|
| 両方とも目的の値 | **2-2・2-3 をスキップ**し、2-4 へ |
| 「Allow all actions and reusable workflows」や「Read and write permissions」になっている | 2-2 へ |
| 「Disable actions」になっている | 2-2 へ（このままでは CI が動かない） |

#### 2-2. バックアップ
- 対象：変更前の選択。**スクリーンショットを1枚撮る**。
- 戻し方：スクリーンショットのとおりに選び直して「Save」。

#### 2-3. 実施
1. 「Actions permissions」で「Allow 〈オーナー名〉, and select non-〈オーナー名〉, actions and reusable workflows」を選び、「Allow actions created by GitHub」にチェック。下の入力欄は空のまま。「Require actions to be pinned to a full-length commit SHA」にチェック（Action の差し替え攻撃を防ぐ。チェックすると、ワークフローの `uses:` をタグではなく40桁の SHA で書く必要がある）。「Save」。
   - 似た名前の「Allow 〈オーナー名〉 actions and reusable workflows」（3つ目）は**選ばない**。自分のリポジトリの Action しか使えず、GitHub 製の `actions/checkout` 等がブロックされて CI が失敗する。
2. 「Workflow permissions」で「Read repository contents and packages permissions」を選び、「Allow GitHub Actions to create and approve pull requests」は**チェックなし**。「Save」。
3. 「Approval for running fork pull request workflows from contributors」で「Require approval for all external contributors」を選び、「Save」。公開リポジトリでは他人が fork から PR を出せるため、知らない人のコードが CI で勝手に走らないようにする（このリポジトリの CI は読み取り権限だけだが、実行時間の消費や不審なコードの実行を避ける）。

#### 2-4. 事後確認
- 2-1 の目的の値になっている。
- PR #16（または最新の PR）の「Checks」タブで CI が走る（手順 5）。

| 症状 | 原因 | 対処（切り戻し） |
|---|---|---|
| CI が `must be pinned to a full-length commit SHA` で失敗 | `uses:` がタグ（`@v6` 等）のまま | `ci.yml` の先頭コメントの方法で SHA に置き換える |
| CI が `... is not allowed to be used` で失敗 | 使っている Action が許可されていない | 2-3 の1で「Allow actions created by GitHub」にチェックがあるか確認。直らなければ 2-2 の状態に戻して AI に相談 |

---

## 手順 2b. シークレットの漏えい防止を有効にする

- 実行する場所：ブラウザ > リポジトリ > **Settings > Advanced Security**（「Security」欄）
- 根拠：公開リポジトリでは、トークン等をうっかり push すると誰でも読める。GitHub の Secret Protection（シークレットの検出）と Push protection（push 時に止める）は、公開リポジトリなら無料で使える。

#### 2b-1. 事前確認
「Secret Protection」と、その下の「Push protection」の状態を見る（変更しない）。

| 結果 | 次にやること |
|---|---|
| 両方とも有効（ボタンが「Disable」） | **2b-2・2b-3 をスキップ**し、2b-4 へ |
| 「Enable」ボタンが出ている（2026-11-29 に AI が API で確認した状態：どちらも disabled） | 2b-3 へ |

#### 2b-2. バックアップ
- 不要（検出機能を有効にするだけで、既存の設定・データは変わらない）。戻し方は 2b-4 の表。

#### 2b-3. 実施
1. 「Secret Protection」の右の「Enable」を押し、確認画面で「Enable Secret Protection」。
2. 下に出る「Push protection」の「Enable」を押す。
3. （任意）同じ画面の「Private vulnerability reporting」を Enable にすると、外部の人が脆弱性を非公開で報告できる。
4. （任意）「Dependabot alerts」を Enable にすると、依存ライブラリの既知の脆弱性を知らせてくれる。

#### 2b-4. 事後確認
- 同じ画面で「Secret Protection」「Push protection」のボタンが「Disable」になっている。
- 「Security」タブ > 「Secret scanning」にアラートが無い（あれば中身を AI に見せて相談。履歴に残った秘密情報は、消すだけでなく**無効化（再発行）**が必要）。

| 症状 | 原因 | 対処（切り戻し） |
|---|---|---|
| push が「Push cannot contain secrets」で拒否される | 秘密情報らしき文字列を含んでいる | コミットから取り除く。誤検出なら画面の案内に従って理由を付けて許可する |
| 検出が邪魔で作業できない | — | Push protection の「Disable」（理由を Issue に残す） |

---

## 手順 3. `main` を守る

`main` に入る変更は「PR 経由」「CI 成功」「人間が確認してマージ」「force push 禁止・削除禁止」としたい（`CLAUDE.md` §7.1・§7.2、7.6 原案）。プランによって方法が変わる。

#### 3-0. 事前確認（どちらの方法か決める）
- 実行する場所：ブラウザ > リポジトリ > **Settings > Rules > Rulesets**（または Settings > Branches）
- 「New ruleset」を押したときに **「Upgrade to GitHub Pro or make this repository public」** と出るか見る（押しても何も作られない）。

| 結果 | 次にやること |
|---|---|
| ルールセットの作成画面が開く（公開リポジトリ。**2026-11-29 の公開後の状態**） | **3B**（ルールセットを設定） |
| Upgrade の案内が出る（Private＋無料プラン。公開前の状態） | **3A**（運用ルールで守る） |

### 3A. 運用ルールで守る（Private＋無料プランの場合。公開前のこのリポジトリ）

- バックアップ：不要（GitHub の設定を変えないため）。
- 実施：GitHub の設定変更はない。次を守る。
  1. **人間は `main` に直接 push しない。** 変更は必ず PR から入れる。
  2. **AI はマージしない**（`git-commit-pr` スキル §5）。force push もしない。
  3. マージ前に §4 のチェックリストを確認する。
- 限界（知っておくこと）：GitHub は CI が赤い PR のマージも、`main` への直接 push も止めない。うっかり押さないよう、§4 の確認を習慣にする。

### 3B. ルールセットで守る（現在のこのリポジトリ：公開。GitHub Pro 以上でも同じ）

> **注意：承認（Approvals）の数。** この体制では、AI が人間の GitHub アカウントの権限で PR を作るため、**PR の作成者＝人間本人**になる。GitHub は作成者が自分の PR を承認することを認めないので、「承認1件必須」にすると**すべての PR がマージできなくなる**。人間が1人の間は **Required approvals を 0** にし、「人間の承認」は §4 の確認（マージする行為そのもの）で代える。AI 用に別の GitHub アカウント（またはGitHub App）を用意した場合だけ、1 にしてよい。

#### 3B-1. 事前確認
- Settings > Rules > Rulesets に、`main` を対象にした既存のルールセットがあるか見る。

| 結果 | 次にやること |
|---|---|
| 何もない | 3B-3 へ（バックアップ不要） |
| すでにある | **中止**し、内容を AI に見せて相談（重複・矛盾を避けるため） |

#### 3B-2. バックアップ
- 不要（新規作成のため）。戻し方は 3B-4 の表を参照。

#### 3B-3. 実施
Settings > Rules > Rulesets > **New ruleset > New branch ruleset**

| 項目 | 設定値 |
|---|---|
| Ruleset Name | `main-protection` |
| Enforcement status | **Active** |
| Bypass list | **空のまま**（オーナーも迂回しない） |
| Target branches | 「Add target」>「Include default branch」 |
| Restrict deletions | チェック |
| Require a pull request before merging | チェック。Required approvals：**0**（上の注意を参照）。「Require conversation resolution before merging」にチェック。「Allowed merge methods」は **Merge** だけ |
| Require status checks to pass | **チェック（忘れやすい。これが無いと CI が赤でもマージできてしまう）**。「Add checks」で **`ci-ok`** を追加し、提供元は「GitHub Actions」を選ぶ（一覧に出ないときは、先に PR で CI を1回走らせる。PR #16 で走らせ済み）。「Require branches to be up to date before merging」は任意（チェックすると、`main` が進むたびにブランチの更新が必要になる） |
| Block force pushes | チェック |

「Create」を押す。

#### 3B-4. 事後確認
- 手順 5 のダミー PR で、CI が赤のとき、マージボタンが押せない（「Required status check "ci-ok" is failing」などと表示される）。
- `main` へ直接 push しようとすると拒否される（試すのは任意）。

| 症状 | 原因 | 対処（切り戻し） |
|---|---|---|
| すべての PR がマージできない（承認待ちのまま） | Required approvals が 1 以上 | 0 にする（上の注意） |
| `ci-ok` が「Expected — Waiting for status to be reported」のまま | チェック名の打ち間違い、または CI が走っていない | 名前を `ci-ok` に直す。手順 2 を確認 |
| 急ぎで保護を外したい | — | ルールセットの Enforcement status を **Disabled** にする（削除はしない）。理由を Issue に残す |

---

## 4. マージ前チェックリスト（人間が毎回確認する）

PR をマージする前に、次をすべて確認する。1つでも満たさなければマージしない。

- [ ] PR のタイトルに Issue 番号があり、本文に `Closes #<番号>` がある（`CLAUDE.md` §7.5）
- [ ] **CI の `ci-ok` が緑（✓）**（PR 画面下部、または「Checks」タブ）。ブートストラップ期間（T-007 のマージ前）に作られた PR で CI が無いものは、本文の「CI未整備のため手動確認：…」を読む
- [ ] GPU など CI で動かないテストがある変更では、PR 本文にローカルでの実行結果がある（`CLAUDE.md` §5.3）
- [ ] 変更が担当範囲（`PROJECT.md` §7）の中に収まっている
- [ ] 未解決のレビューコメント（Conversation）がない
- [ ] マージボタンが「**Create a merge commit**」になっている（Squash／Rebase ではない）

CI が赤のとき：PR の「Checks」タブ > 失敗したジョブ > 赤いステップを開くと原因が出る。AI のセッションに「PR #<番号> の CI が落ちている」と伝えれば、AI が直して push する。

---

## 5. CI の動作確認（ダミー PR。AI が実施）

- 目的：CI が PR で走ること、失敗が PR 上で分かることを確認する（T-007 の DoD）。
- 方法：
  1. T-007 のブランチ（`ci/15-t007-ci`）の PR #16 で、CI が成功（`ci-ok` が緑）することを確認する。
  2. そこから派生させた使い捨てのブランチで、わざと lint・型・テストを失敗させる変更を1コミット入れ、下書き PR を作る。`ci-ok` が赤になることを確認したら、PR を閉じてブランチを消す（`main` には何も入らない）。
  3. 3B のルールセットを設定した後、同じ方法でもう一度ダミー PR を作り、マージがブロックされること（API の `mergeable_state` が `blocked`、画面のマージボタンが押せない）を確認する。
- 結果：§6 に記録する。

---

## 6. 実施結果

| 日付 | 確認内容 | 結果 |
|---|---|---|
| 2026-11-29 | API でリポジトリ設定を確認（AI） | Private。Squash 無効・Rebase 無効・マージコミット有効・マージ後のブランチ自動削除 有効。ブランチ保護・ルールセットは 403（無料プランの Private のため使えない） |
| 2026-11-29 | リポジトリを公開に変更（人間） | API で `visibility: public` を確認。ルールセットは0件（403 ではなく空の一覧が返る＝使える状態） |
| 2026-11-29 | 公開範囲の精査（AI） | 全ブランチ・全履歴（66コミット、ファイルの全版 114 件）、Issue・PR の本文とコメント（18件）、コミットメッセージを検査。**トークン・鍵・パスワード・個人のメールアドレス・LAN の IP・PC のユーザー名を含むパス・画像や生成物は無し**。メールは GitHub の noreply と Anthropic の共通アドレスのみ。公開される情報として、開発 PC の構成（CPU・GPU・メモリ・OS のバージョン）と作業フォルダのパス（`PROJECT.md` §4）がある。T-001 のブランチに Python のキャッシュ（`docker/backend/spike/triposplat/__pycache__/bench.cpython-313.pyc`）が入っている（中身はクラウド作業環境のパスのみで個人情報ではない。T-001 の PR で削除を推奨） |
| 2026-11-29 | Secret Protection・Push protection（AI が API で確認） | どちらも disabled → 手順 2b で有効化を依頼 |
| 2026-11-29 | 手順 2（人間）＋ Action の SHA 固定 | 人間が「GitHub 製の Action のみ」「SHA 固定必須」「外部の fork からの PR は承認制」「トークンは読み取り」を設定。`ci.yml` を SHA 固定に直し、CI が success（PR #16） |
| 2026-11-29 | 手順 2b（AI が API で確認） | `secret_scanning: enabled`、`secret_scanning_push_protection: enabled` |
| 2026-11-29 | 手順 3B（AI が API で確認） | ルールセット `rule1`：enforcement `active`、対象 `~DEFAULT_BRANCH`、bypass なし。ルール：deletion、non_fast_forward、pull_request（承認 0、会話の解決必須、merge のみ）、required_status_checks（`ci-ok`、GitHub Actions） |
| 2026-11-29 | ダミー PR #18（ルールセット設定後、AI） | backend の pytest と `ci-ok` が failure。PR は `mergeable_state: blocked`（CI が緑の PR #16 は `clean`）。API でのマージ試行は HTTP 405 `Required status check "ci-ok" is failing` で拒否。**CI が失敗している PR はマージできないことを確認**（T-007 DoD）。PR は閉じた |
| 2026-11-29 | 本 PR #16 の CI（AI） | run 46263068673：backend（ruff check／ruff format／mypy／pytest）・frontend（lint／typecheck／Vitest／build）・`ci-ok` がすべて success |
| 2026-11-29 | ダミー PR #17（§5、AI） | 修正前 run 46262869736：backend は ruff、frontend は Typecheck で停止し、後続のチェックが未実行 → 「インストールに成功していれば全チェックを走らせる」に `ci.yml` を修正。修正後 run 46263071957：backend の4チェック、frontend の Typecheck／Vitest／Build、`ci-ok` が failure（frontend の lint はダミーの誤りを検出対象にしていないため success）。PR の `mergeable` は `true`（`mergeable_state: unstable`）のままで、GitHub はマージを止めないことを確認（§3A）。PR は閉じた（マージしていない） |

---

## 7. 全体を元に戻す方法

| 対象 | 戻し方 |
|---|---|
| マージ方式（手順 1） | 1-2 のスクリーンショットのとおりにチェックを戻す |
| Actions の権限（手順 2） | 2-2 のスクリーンショットのとおりに選び直して Save |
| ルールセット（3B） | Enforcement status を Disabled にする。不要になったら削除 |
| CI そのもの | `.github/workflows/ci.yml` を消す PR を作る（または Settings > Actions > General で一時的に無効化） |

---

## 参考（2026-11-29 確認）

- GitHub Docs「About protected branches」「About rulesets」（Private リポジトリでの利用には GitHub Pro／Team 以上が必要）
- GitHub Docs「Managing GitHub Actions settings for a repository」
- GitHub Docs「Configuring pull request merges」
- REST API：`GET /repos/{owner}/{repo}/branches/{branch}/protection`、`GET /repos/{owner}/{repo}/rulesets`（このリポジトリでは HTTP 403）

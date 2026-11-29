# 03. GitHub リポジトリ設定と CI の使い方

> 対象タスク：T-007（tasks.md）、Issue #15
> 作成：2026-11-29（環境構築AI）
> 所要時間の目安：10〜15分（すべてブラウザの GitHub 画面。再起動なし）
> 必要な権限：リポジトリの **Admin**（オーナーの人間のみ。AI は設定を変えない）
> 書き方の型：スキル `manual-setup-guide`（`CLAUDE.md` §2.5「事前確認 → バックアップ → 実施 → 事後確認」）
> 画面の名称は 2026-11-29 時点の GitHub のもの。変わっていたら本書を直す（末尾の「参考」）。

---

## 0. まとめ（先に読む）

- CI は `.github/workflows/ci.yml`。PR を作る・PR に push する・`main` に push すると自動で走る。
- 見るべきチェックは **`ci-ok` の1つだけ**（backend・frontend の全ジョブの結果をまとめたもの）。
- **このリポジトリ（Private＋無料プラン）では、ブランチ保護もルールセットも使えない。** GitHub の API が `Upgrade to GitHub Pro or make this repository public to enable this feature.`（HTTP 403）を返すことを 2026-11-29 に確認した。
  - そのため「CI が失敗している PR はマージできない」を **GitHub に強制させることはできない**。赤い PR でもマージボタンは押せてしまう。
  - 代わりに、**マージするのは人間だけ**とし、マージ前に §4 のチェックリストを人間が確認する（運用ルール。`CLAUDE.md` 7.6 原案、`docs/proposals/20261129-env-t007-git-flow-and-branch-protection.md`）。
  - 将来 GitHub Pro にする／公開する場合は §3B でルールセットを設定する。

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
| 2 | Actions の権限（GitHub 製の Action のみ、トークンは読み取り） | | | | |
| 3 | ブランチ保護（3A：運用ルール／3B：ルールセット） | AI が API で確認：403（使えない）（2026-11-29） | 3A | | |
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
| 「Workflow permissions」 | 「Read repository contents and packages permissions」 |

| 結果 | 次にやること |
|---|---|
| 両方とも目的の値 | **2-2・2-3 をスキップ**し、2-4 へ |
| 「Allow all actions and reusable workflows」や「Read and write permissions」になっている | 2-2 へ |
| 「Disable actions」になっている | 2-2 へ（このままでは CI が動かない） |

#### 2-2. バックアップ
- 対象：変更前の選択。**スクリーンショットを1枚撮る**。
- 戻し方：スクリーンショットのとおりに選び直して「Save」。

#### 2-3. 実施
1. 「Actions permissions」で「Allow 〈オーナー名〉, and select non-〈オーナー名〉, actions and reusable workflows」を選び、「Allow actions created by GitHub」にチェック。下の入力欄は空のまま。「Save」。
2. 「Workflow permissions」で「Read repository contents and packages permissions」を選び、「Allow GitHub Actions to create and approve pull requests」は**チェックなし**。「Save」。

#### 2-4. 事後確認
- 2-1 の目的の値になっている。
- PR #16（または最新の PR）の「Checks」タブで CI が走る（手順 5）。

| 症状 | 原因 | 対処（切り戻し） |
|---|---|---|
| CI が `... is not allowed to be used` で失敗 | 使っている Action が許可されていない | 2-3 の1で「Allow actions created by GitHub」にチェックがあるか確認。直らなければ 2-2 の状態に戻して AI に相談 |

---

## 手順 3. `main` を守る

`main` に入る変更は「PR 経由」「CI 成功」「人間が確認してマージ」「force push 禁止・削除禁止」としたい（`CLAUDE.md` §7.1・§7.2、7.6 原案）。プランによって方法が変わる。

#### 3-0. 事前確認（どちらの方法か決める）
- 実行する場所：ブラウザ > リポジトリ > **Settings > Rules > Rulesets**（または Settings > Branches）
- 「New ruleset」を押したときに **「Upgrade to GitHub Pro or make this repository public」** と出るか見る（押しても何も作られない）。

| 結果 | 次にやること |
|---|---|
| Upgrade の案内が出る（Private＋無料プラン。**2026-11-29 時点の状態**） | **3A**（運用ルールで守る） |
| ルールセットの作成画面が開く（Pro 以上、または公開リポジトリ） | **3B**（ルールセットを設定） |

### 3A. 運用ルールで守る（現在のこのリポジトリ）

- バックアップ：不要（GitHub の設定を変えないため）。
- 実施：GitHub の設定変更はない。次を守る。
  1. **人間は `main` に直接 push しない。** 変更は必ず PR から入れる。
  2. **AI はマージしない**（`git-commit-pr` スキル §5）。force push もしない。
  3. マージ前に §4 のチェックリストを確認する。
- 事後確認：§4 を初めて使った PR（T-007 の PR #16）で、チェックリストを確認してからマージした。
- 限界（知っておくこと）：GitHub は CI が赤い PR のマージも、`main` への直接 push も止めない。うっかり押さないよう、§4 の確認を習慣にする。

### 3B. ルールセットで守る（GitHub Pro にした場合、または公開した場合）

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
| Require status checks to pass | チェック。「Add checks」で **`ci-ok`** を追加（一覧に出ないときは、先に PR で CI を1回走らせる）。「Require branches to be up to date before merging」は任意（チェックすると、`main` が進むたびにブランチの更新が必要になる） |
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
- 結果：§6 に記録する。

---

## 6. 実施結果

| 日付 | 確認内容 | 結果 |
|---|---|---|
| 2026-11-29 | API でリポジトリ設定を確認（AI） | Private。Squash 無効・Rebase 無効・マージコミット有効・マージ後のブランチ自動削除 有効。ブランチ保護・ルールセットは 403（無料プランの Private のため使えない） |
| | 手順 1・2 の事後確認（人間） | （未記入） |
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

# 01. Windows 開発環境セットアップ手順書（WSL2 + Docker Desktop + GPU）

> 対象タスク：T-004（tasks.md）／対象マシン：`PROJECT.md` §4.1 の開発PC
> 作成：2026-11-15／改訂：2026-11-23（`CLAUDE.md` §2.5 に合わせ、全手順を「事前確認 → バックアップ → 実施 → 事後確認」に再構成。Issue #3）
> 所要時間の目安：60〜90分（再起動1〜2回）。手順によって**管理者権限**が必要（各手順に明記）。
> 書き方の型：スキル `manual-setup-guide`

---

## 0. チェックリスト

各手順の「事前確認」の結果で **実施／スキップ** を決め、最後に「事後確認」の結果を記入する。

| # | 項目 | 事前確認の結果 | 実施／スキップ | 事後確認 | 実施日 |
|---|---|---|---|---|---|
| 1 | Windows のバージョン | Windows 11 25H2（26200.9974） | 確認のみ | OK | 2026-11-23 |
| 2 | CPU 仮想化 | 有効 | 確認のみ | OK | 2026-11-23 |
| 3 | NVIDIA ドライバ（Windows 用） | 610.88／CUDA 13.3、RTX 4060 Ti 8188MiB | スキップ（導入済み） | OK | 2026-11-23 |
| 4 | WSL2 本体 | | | | |
| 5 | Ubuntu（WSL2） | | | | |
| 6 | `.wslconfig`（メモリ10GB・スワップ8GB） | | | | |
| 7 | Docker Desktop（WSL2 バックエンド） | | | | |
| 8 | コンテナから GPU が使える | | 確認のみ | | |
| 9 | Docker のデータ置き場 | | | | |
| 10 | git の名前・メール | | | | |
| 11 | 結果の報告（§12 のテンプレート） | — | — | — | |

**先に知っておくこと**
- **NVIDIA Container Toolkit を別途インストールする必要はない。** Docker Desktop（WSL2 バックエンド）がそのまま GPU を使える。`PROJECT.md` §4 の表の記載は T-004 の完了時に見直す。
- **WSL の中（Ubuntu）に NVIDIA の Linux ドライバを入れてはいけない。** Windows 側のドライバが WSL に自動で渡されており、Linux ドライバを入れるとそれが上書きされて壊れる。
- バックアップの保存先は `%UserProfile%\env-backup\YYYYMMDD-<対象>\`、記録は `docs/setup/backup-log.md`。保存期間は最長1か月（`PROJECT.md` §4.2）。

**実施記録（手順1〜3、2026-11-23）**
- 待機時の VRAM 使用量は 1,301MiB（Edge・VS Code・Claude・NVIDIA Overlay 等が起動中）。変換エンジンが使えるのは約 6.8GB。T-001 の計測では、これらを閉じた状態と開いた状態の両方を測る。

---

## 1. Windows のバージョン（確認のみ）

- 実行する場所：`Win + R` → `winver`
- **事前確認＝事後確認**：Windows 11（23H2 以降が望ましい）または Windows 10 22H2 なら OK。それより古い場合は**中止して相談**（WSL2 の GPU 対応に関わる）。
- バックアップ・実施：なし（変更しない）

## 2. CPU 仮想化（確認のみ。無効なら BIOS 変更）

- 実行する場所：タスクマネージャー（`Ctrl + Shift + Esc`）> パフォーマンス > CPU の右下「仮想化」
- **事前確認**：「有効」なら OK（変更なし）。「無効」なら以下へ。
- **バックアップ**：BIOS の変更前の画面をスマホで撮影しておく（戻すときに使う）。
- **実施**：PC を再起動して BIOS/UEFI に入り、**Intel VT-x（Intel Virtualization Technology）** を Enabled にする（名称はマザーボードで異なる）。
- **事後確認**：Windows 起動後、同じ画面で「仮想化：有効」。

## 3. NVIDIA ドライバ（Windows 用）

- 実行する場所：PowerShell（管理者不要）
- **事前確認**：
  ```powershell
  nvidia-smi
  ```
  | 結果 | 状態 | 次にやること |
  |---|---|---|
  | GPU 名（RTX 4060 Ti）とドライバのバージョンが出る | 導入済み | **スキップ**。表示されたバージョンを控える |
  | `nvidia-smi` が見つからない／エラー | 未導入または破損 | 下の実施へ |
- **バックアップ**：不要（ドライバの更新は Windows のデバイスマネージャーから以前のバージョンに戻せる）。大きく更新する場合は復元ポイントを作ってもよい（§13）。
- **実施**：NVIDIA App または https://www.nvidia.com/Download/index.aspx から RTX 4060 Ti 用の最新ドライバを入れる。
- **事後確認**：もう一度 `nvidia-smi`。GPU 名・VRAM（約 8188MiB）・ドライバのバージョンが出る。

## 4. WSL2 本体

- 実行する場所：PowerShell（**事前確認は管理者不要、実施は管理者**）
- **事前確認**：
  ```powershell
  wsl --status
  wsl --version
  wsl -l -v
  ```
  | 結果 | 状態 | 次にやること |
  |---|---|---|
  | 「インストールされていません」と出る／`wsl` が認識されない | 未導入 | 4-バックアップ → 4-実施A |
  | `wsl --version` でバージョンが出る | 本体は導入済み | 4-実施B（更新だけ） |
  | `wsl --version` が「無効なオプション」等で失敗するが `wsl --status` は動く | 古い（Windows 組み込み版）WSL | 4-実施B（更新） |
  | `wsl -l -v` に **Ubuntu 以外**のディストリビューションがある、または VERSION が **1** のものがある | 既存の環境あり | **中止して相談**（バックアップの要否を判断する） |
- **バックアップ**：
  - 未導入の場合：不要（新規のため）。ただし Windows の機能を有効にするので、**復元ポイントの作成を推奨**（§13）。
  - 既存のディストリビューションがある場合（相談後）：
    ```powershell
    mkdir $env:USERPROFILE\env-backup\YYYYMMDD-wsl
    wsl --export <ディストリビューション名> $env:USERPROFILE\env-backup\YYYYMMDD-wsl\<ディストリビューション名>.tar
    ```
    戻し方：`wsl --import <名前> <インストール先フォルダ> <tarファイル>`。取得したら台帳に記録。
- **実施A（未導入のとき）**：PowerShell を**管理者として実行**して
  ```powershell
  wsl --install --no-distribution
  ```
  → **PC を再起動**（再起動後は 4-事後確認から再開）。
- **実施B（導入済みのとき）**：
  ```powershell
  wsl --update
  ```
- **事後確認**：
  ```powershell
  wsl --version
  ```
  期待：`WSL バージョン: 2.x.x` とカーネルのバージョンが出る。

## 5. Ubuntu（WSL2）

- 実行する場所：PowerShell（管理者不要）
- **事前確認**：
  ```powershell
  wsl -l -v
  ```
  | 結果 | 状態 | 次にやること |
  |---|---|---|
  | 一覧に `Ubuntu`（または `Ubuntu-24.04` 等）があり VERSION が 2 | 導入済み | **スキップ**。5-事後確認だけ行う |
  | 一覧が空／「ディストリビューションがありません」 | 未導入 | 5-実施へ |
  | Ubuntu があり VERSION が 1 | WSL1 のまま | **中止して相談**（変換前に §4 の方法でバックアップを取る） |
- **バックアップ**：未導入なら不要（新規のため）。
- **実施**：
  ```powershell
  wsl --install -d Ubuntu
  ```
  初回起動で Linux 用のユーザー名とパスワードを決める（Windows のものと別でよい。パスワードは控える）。
- **事後確認**：
  ```powershell
  wsl -l -v
  ```
  期待：`Ubuntu  Running（または Stopped）  2`。さらに Ubuntu の中で：
  ```bash
  lsb_release -d
  nvidia-smi
  ```
  期待：Ubuntu のバージョンが出る。`nvidia-smi` で GPU が見える（Windows のドライバが渡されている）。**ここで `apt install nvidia-driver-*` 等は絶対に実行しない。**

## 6. `.wslconfig`（メモリ10GB・スワップ8GB）

- 実行する場所：PowerShell（管理者不要）とエクスプローラー
- **事前確認**：
  ```powershell
  Test-Path $env:USERPROFILE\.wslconfig
  Get-Content $env:USERPROFILE\.wslconfig   # True の場合だけ
  ```
  Ubuntu の中で今の割り当ても控える：
  ```bash
  free -h
  ```
  | 結果 | 状態 | 次にやること |
  |---|---|---|
  | `False` | ファイルなし | 6-実施へ（バックアップ不要） |
  | `True` で中身が `memory=10GB` と `swap=8GB` だけ | 設定済み | **スキップ**。6-事後確認だけ行う |
  | `True` で上記以外の設定がある | 既存の設定あり | 6-バックアップ → 既存の行を残すか相談してから 6-実施 |
- **バックアップ**（ファイルがある場合）：
  ```powershell
  mkdir $env:USERPROFILE\env-backup\YYYYMMDD-wslconfig
  Copy-Item $env:USERPROFILE\.wslconfig $env:USERPROFILE\env-backup\YYYYMMDD-wslconfig\.wslconfig
  ```
  戻し方：バックアップを `%UserProfile%\.wslconfig` に上書きコピー → `wsl --shutdown`。台帳に記録。
- **実施**：`%UserProfile%\.wslconfig` を作成（または編集）して次の内容にする（拡張子 `.txt` が付かないよう注意。メモ帳なら「ファイルの種類：すべてのファイル」で保存）。
  ```ini
  [wsl2]
  memory=10GB
  swap=8GB
  ```
  ネットワーク設定（`networkingMode` 等）は**まだ書かない**（T-003 で検証してから決める）。反映：
  ```powershell
  wsl --shutdown
  ```
- **事後確認**：Ubuntu を開いて
  ```bash
  free -h
  ```
  期待：`Mem: total` が 9.7〜10Gi 程度、`Swap: total` が 8.0Gi。

## 7. Docker Desktop（WSL2 バックエンド）

- 実行する場所：PowerShell（管理者不要）、インストーラー（管理者）
- **事前確認**：
  ```powershell
  docker version
  wsl -l -v
  ```
  あわせて「設定 > アプリ > インストールされているアプリ」で Docker を検索する。
  | 結果 | 状態 | 次にやること |
  |---|---|---|
  | `docker` が認識されない、アプリ一覧にもない | 未導入 | 7-実施へ |
  | Docker Desktop があり `Client` と `Server` の両方が出る | 導入済み | 7-実施の「設定の確認」だけ行う |
  | `Client` だけ出て `Server` がエラー | Docker Desktop が起動していない | Docker Desktop を起動してやり直す |
  | Docker Desktop 以外の Docker（Ubuntu 内に直接入れた Docker Engine 等）がある | 別の構成あり | **中止して相談** |
- **バックアップ**：未導入なら不要（新規のため）。導入済みで設定を変える場合は、変更前の設定画面のスクリーンショットを `env-backup\YYYYMMDD-docker\` に保存。
- **実施**：
  1. https://www.docker.com/products/docker-desktop/ から Windows（AMD64）版をインストール。「**Use WSL 2 instead of Hyper-V**」にチェック。サインアウト／再起動を求められたら従う（再起動後は手順4の続きから再開）。
  2. Docker Desktop を起動し、利用規約に同意（サインインは任意）。
  3. 設定の確認（歯車）：
     - General：**Use the WSL 2 based engine** が ON
     - Resources > WSL integration：**Ubuntu** を ON
- **事後確認**（PowerShell と Ubuntu の両方で）：
  ```bash
  docker version
  docker run --rm hello-world
  ```
  期待：`Client` と `Server` の両方が出る。`Hello from Docker!` が出る。

## 8. コンテナから GPU が使えるか（確認のみ）

- 実行する場所：PowerShell または Ubuntu
- **事前確認**：手順3・7 の事後確認が OK であること。
- バックアップ：不要（確認用のイメージを取得するだけ。不要になれば `docker image rm` で消せる）。
- **実施（確認）**：
  ```bash
  docker run --rm --gpus all nvidia/cuda:12.6.3-base-ubuntu24.04 nvidia-smi
  docker run --rm -it --gpus=all nvcr.io/nvidia/k8s/cuda-sample:nbody nbody -gpu -benchmark
  ```
  イメージのタグが見つからない場合は、Docker Hub の `nvidia/cuda` で `-base-ubuntu24.04` の付いた新しいタグに読み替える。
- **事後確認**：1つ目で GPU 名と VRAM が出る。2つ目の最後に `= xxxx.xxx single-precision GFLOP/s …` の行が出る（数値を控える）。

## 9. Docker のデータ置き場

- 実行する場所：Docker Desktop の設定画面、PowerShell
- **事前確認**：
  - Docker Desktop > Settings > Resources > Advanced > **Disk image location** の現在の値を控える。
  - 空き容量：`Get-PSDrive C`（`Free` 列）
  - 中身：`docker system df`
  | 結果 | 状態 | 次にやること |
  |---|---|---|
  | C: の空きが 100GB 以上 | 十分 | **スキップ**（既定のまま） |
  | C: の空きが 100GB 未満 | 不足の恐れ | 9-バックアップ → 9-実施 |
- **バックアップ**：`docker system df` でイメージ・ボリュームが空（この時点では通常は空）なら不要。ボリュームにデータがある場合は**中止して相談**。
- **実施**：Disk image location を、容量の大きいドライブの**英数字だけのフォルダ**（例：`E:\DockerData`）に変更 → Apply & restart。日本語を含むパスは避ける（`PROJECT.md` §4.2）。
- **事後確認**：設定画面に新しい場所が表示され、`docker system df` がエラーなく表を出す。`docker run --rm hello-world` が動く。

## 10. git の名前・メール

- 実行する場所：使う場所すべて（Windows の PowerShell、Ubuntu）
- **事前確認**：
  ```bash
  git config --global --list
  ```
  | 結果 | 状態 | 次にやること |
  |---|---|---|
  | `user.name` と `user.email` が下の値で設定済み | 設定済み | **スキップ** |
  | 何も出ない／`user.*` がない | 未設定 | 10-実施へ（バックアップ不要） |
  | 別の名前・メールが設定されている | 別の用途の設定あり | 10-バックアップ → 上書きしてよいか相談 |
- **バックアップ**（既存の設定がある場合）：上のコマンドの出力を `env-backup\YYYYMMDD-gitconfig\` にテキストで保存。戻し方：保存した値で `git config --global user.name …` を再設定。
- **実施**：
  ```bash
  git config --global user.name "Varutan85"
  git config --global user.email "190919004+Varutan85@users.noreply.github.com"
  ```
  （GitHub の公開用 noreply アドレス。このリポジトリの既存のコミットと同じもの）
- **事後確認**：`git config --global user.name` と `git config --global user.email` が上の値を返す。

---

## 11. よくある失敗と対処

| 症状 | 原因 | 対処 |
|---|---|---|
| `wsl --install` で「仮想マシン プラットフォームを有効にしてください」／`0x80370102` | 仮想化が無効 | 手順2 |
| Docker Desktop が「WSL 2 installation is incomplete」 | WSL が古い | PowerShell（管理者）で `wsl --update` → 再起動 |
| `could not select device driver "" with capabilities: [[gpu]]` | Windows の NVIDIA ドライバが古い／Docker Desktop が WSL2 エンジンでない | 手順3・7 を確認し、`wsl --shutdown` 後に Docker Desktop を再起動 |
| コンテナ内の `nvidia-smi` で `Failed to initialize NVML` | Ubuntu 内に Linux ドライバを入れた可能性 | Ubuntu で `dpkg -l | grep nvidia` の結果を貼って相談 |
| `free -h` の値が変わらない | `.wslconfig` の場所・名前の誤り（`.txt` が付いている等）、`wsl --shutdown` 忘れ | 手順6をやり直す |
| PC 全体が重い・Docker が落ちる | RAM 16GB に対し WSL 10GB が大きい | 変換中は Windows 側のアプリを閉じる。続く場合は相談（`.wslconfig` を調整） |
| C: が一杯になった | Docker の仮想ディスクの増加 | 手順9。`docker system prune` で不要なイメージを削除（ボリュームは消えない） |

## 12. 報告テンプレート（次のセッションに貼る）

```
## T-004 セットアップ結果（YYYY-MM-DD）
- 手順4 WSL 事前確認の結果（wsl --status / --version / -l -v の出力）：
- 実施した手順／スキップした手順：
- wsl --version の WSL バージョン：      / カーネル：
- Ubuntu のバージョン（lsb_release -d）：
- free -h：Mem total =     、Swap total =
- docker version：Client =     、Server =
- コンテナ内 nvidia-smi：OK / NG（NG ならエラー全文）
- nbody：      GFLOP/s
- Docker Disk image location：      （C: の空き：     GB）
- git config：設定済み / 未
- 取ったバックアップ（台帳に記録したもの）：
- 詰まった点・メモ：
```

## 13. 復元ポイントの作成（任意。手順4・7の前に推奨）

- 実行する場所：PowerShell（管理者）
- **事前確認**：「システムのプロパティ > システムの保護」で C: の保護が「有効」か確認する。「無効」なら作成できない（作成のために有効にするかは任意）。
- **実施**：
  ```powershell
  Checkpoint-Computer -Description "before-wsl-docker" -RestorePointType MODIFY_SETTINGS
  ```
- **事後確認**：
  ```powershell
  Get-ComputerRestorePoint | Select-Object -Last 1
  ```
  期待：`before-wsl-docker` が表示される。台帳に記録（Windows が自動で世代管理するため手動削除は不要）。

## 14. 全体を元に戻す方法

| 対象 | 戻し方 |
|---|---|
| Docker Desktop | 設定 > アプリ > Docker Desktop > アンインストール |
| Ubuntu | `wsl --unregister Ubuntu`（**中のデータは全て消える**。必要なら先に `wsl --export`） |
| WSL 本体 | 設定 > アプリ > Windows Subsystem for Linux をアンインストール |
| `.wslconfig` | バックアップから戻す、または削除 → `wsl --shutdown` |
| まとめて戻す | §13 の復元ポイントから「システムの復元」 |

---

## 参考（一次情報、2026-11-15 確認）

- Docker Desktop GPU support：https://docs.docker.com/desktop/features/gpu/
- NVIDIA CUDA on WSL User Guide：https://docs.nvidia.com/cuda/wsl-user-guide/
- Microsoft WSL のインストール：https://learn.microsoft.com/windows/wsl/install
- Microsoft WSL の設定（.wslconfig）：https://learn.microsoft.com/windows/wsl/wsl-config

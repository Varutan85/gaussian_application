# 01. Windows 開発環境セットアップ手順書（WSL2 + Docker Desktop + GPU）

> 対象タスク：T-004（tasks.md）／対象マシン：`PROJECT.md` §4.1 の開発PC（RTX 4060 Ti 8GB、RAM 16GB）
> 作成：2026-11-15（設計セッションで人間の依頼により前倒し作成。環境構築AIが T-004 で確認・更新する）
> しくみ（WSL2 と Docker Desktop の関係・起動の流れ）は `00-wsl-docker-overview.md` を参照。
> 所要時間の目安：60〜90分（再起動2回を含む）。**管理者権限が必要**。

---

## 0. チェックリスト（終わったら [x] にする）

| # | 項目 | 確認方法（期待される結果） | 結果 |
|---|---|---|---|
| 1 | Windows のバージョン確認 | `winver` → Windows 11（23H2 以降が望ましい）または Windows 10 22H2 | [x] |
| 2 | CPU 仮想化が有効 | タスクマネージャー > パフォーマンス > CPU > 「仮想化：有効」 | [x] |
| 3 | NVIDIA ドライバ（Windows 用）を最新化 | PowerShell で `nvidia-smi` → GPU 名とドライバのバージョン（`Driver Version`、新しいドライバでは `KMD Version`）が出る | [x] |
| 4 | WSL2 をインストール・更新 | `wsl --version` → WSL バージョン（2.x 以降。3.x でも可）が出る | [x] |
| 5 | Ubuntu を導入 | `wsl -l -v` → Ubuntu の VERSION が 2 | [x] |
| 6 | `.wslconfig` を作成（メモリ10GB・スワップ8GB） | Ubuntu で `free -h` → total が約 9.7〜10GB、Swap 8GB | [x] |
| 7 | Docker Desktop をインストール（WSL2 バックエンド） | `docker version` → Client と Server の両方が出る | [x] |
| 8 | コンテナから GPU が見える | `docker run --rm --gpus all nvidia/cuda:12.6.3-base-ubuntu24.04 nvidia-smi` → GPU 名が出る | [x] |
| 9 | GPU ベンチマークが動く | §8 の nbody コマンド → `GFLOP/s` の行が出る | [x] |
| 10 | Docker のデータ置き場と空き容量を確認 | §9（C: が狭ければ移動） | [x] |
| 11 | git の名前・メールを設定 | `git config --global user.name` が空でない | [x] |
| 12 | 結果を報告 | §11 のテンプレートを埋めて次のセッションに貼る | [x] |

> **NVIDIA Container Toolkit を別途インストールする必要はありません。** Docker Desktop（WSL2 バックエンド）は GPU をそのまま使えます。また、**WSL の中（Ubuntu）に NVIDIA の Linux ドライバを入れてはいけません**（Windows 側のドライバが WSL に自動で渡されるため。入れると壊れます）。

---

## 1. Windows のバージョンと仮想化の確認

1. `Win + R` → `winver` → バージョンを控える。
2. タスクマネージャー（`Ctrl + Shift + Esc`）> パフォーマンス > CPU の右下「仮想化」が **有効** か確認。
   - 「無効」の場合：PC を再起動して BIOS/UEFI に入り、Intel の場合は **Intel VT-x（Intel Virtualization Technology）** を Enabled にする（マザーボードにより名称が異なる）。

## 2. NVIDIA ドライバ（Windows 用）

1. NVIDIA App または https://www.nvidia.com/Download/index.aspx から **RTX 4060 Ti 用の最新ドライバ**（Game Ready か Studio、どちらでも可）を入れる。
2. PowerShell で確認：
   ```powershell
   nvidia-smi
   ```
   期待：`NVIDIA GeForce RTX 4060 Ti`、`8188MiB` 前後、ドライバのバージョンと CUDA のバージョンが表示される。
   - ドライバによって表示名が異なる：古い表記は `Driver Version`／`CUDA Version`、新しい表記（2026年11月時点の 610 系など）は `KMD Version`／`CUDA UMD Version`。どちらでもよい。
   → **ドライバのバージョンと CUDA のバージョンを控える**（§11 で報告）。

## 3. WSL2 のインストール

**PowerShell を「管理者として実行」**して：

```powershell
wsl --install
```

- 終わったら **PC を再起動**。
- 再起動後、Ubuntu の初期設定画面が出たら Linux 用のユーザー名とパスワードを決める（Windows のものと別でよい。パスワードは控える）。
- 画面が出なかった場合：`wsl --install -d Ubuntu`

更新と確認（PowerShell）：

```powershell
wsl --update
wsl --version
wsl -l -v
```

期待：`WSL バージョン: 2.x.x` 以降（2026年11月時点では 3.x）、一覧に `Ubuntu  Running/Stopped  2`。
- 注意：`wsl --version` の「WSL バージョン」は WSL 本体（アプリ）のバージョン。ディストリビューションが WSL2 で動いているかは `wsl -l -v` の VERSION 列（2 であること）で確認する。
VERSION が 1 なら：`wsl --set-version Ubuntu 2`

## 4. `.wslconfig`（メモリ割り当て）

RAM 16GB のうち 10GB を WSL（＝Docker）に割り当て、スワップを 8GB にする（`PROJECT.md` §4.1）。

1. エクスプローラーのアドレス欄に `%UserProfile%` と入力して開く（例：`C:\Users\<あなたの名前>`）。
2. `.wslconfig` という名前のファイルを作る（拡張子 `.txt` が付かないよう注意。メモ帳なら「ファイルの種類：すべてのファイル」で保存）。
3. 中身：
   ```ini
   [wsl2]
   memory=10GB
   swap=8GB
   ```
   - ネットワーク設定（`networkingMode` 等）は**まだ書かない**。スマホからの LAN 接続は T-003 で検証してから決める。
4. 反映（PowerShell）：
   ```powershell
   wsl --shutdown
   ```
   その後 Ubuntu を開いて：
   ```bash
   free -h
   ```
   期待：`Mem: total` が 9.7〜10Gi 程度、`Swap: total` が 8.0Gi。

## 5. Docker Desktop のインストール

1. https://www.docker.com/products/docker-desktop/ から Windows（AMD64）版をダウンロードしてインストール。
   - インストーラーに「**Use WSL 2 instead of Hyper-V**」が表示されたらチェックする。
   - 表示されなくても問題ない：Windows 11／10 **Home** には Hyper-V がないため、この選択肢は出ず、自動で WSL 2 が使われる（2026-11-29、Windows 11 Home 25H2 で確認）。手順 4 の設定で WSL 2 になっていることを確認すればよい。
2. インストール後、Windows からサインアウト／再起動を求められたら従う。
3. Docker Desktop を起動 → 利用規約に同意（サインインは任意）。
4. Docker Desktop の画面で **Settings（設定）** を開いて確認する（左メニューの「Settings」、または右上の歯車）。
   - 2026年11月時点の新しい設定画面では、項目が1ページにまとまっている。右上の検索欄に語句を入れると探しやすい。旧画面に戻したいときは上部の「Go to classic Settings」。
   - **Choose Virtual Machine Manager (VMM)** が **WSL 2**（旧画面では General の「Use the WSL 2 based engine」が ON）。Home では選択肢がなく WSL 2 固定の場合もある。
   - **WSL integration**：「**Enable integration with my default WSL distro**」を **ON**（Ubuntu の中から `docker` コマンドを使うため。既定のディストリビューションが Ubuntu であることは `wsl -l -v` の `*` で確認できる）。Ubuntu の個別スイッチが表示される場合はそれも ON。
   - **Start Docker Desktop when you sign in to your computer**（検索欄に「sign in」）は **OFF を推奨**。Docker Desktop が常駐していると WSL も止まらず、`.wslconfig` の上限（10GB）までメモリを使い続けることがあり、普段の PC 利用が重くなるため。開発・デモのときだけ起動する。
     - 補足：Docker Desktop を終了（タスクトレイのクジラを右クリック →「Quit Docker Desktop」）すれば、WSL はしばらくして自動で止まり、メモリは Windows に戻る。すぐ戻したいときは PowerShell で `wsl --shutdown`。
     - 設定に項目が見つからない場合：タスクマネージャー →「スタートアップ アプリ」→「Docker Desktop」を右クリック →「無効化」。
   - 「Apply」ボタンが出たら押す（新しい画面では自動保存の場合もある）。
   - VM resources（メモリ・CPU）は WSL 2 の場合 Docker 側では設定しない（§4 の `.wslconfig` で管理）。
5. 確認（PowerShell と Ubuntu の両方で）：
   ```bash
   docker version
   docker run --rm hello-world
   ```
   期待：`Client` と `Server` の両方のバージョンが出る。`Hello from Docker!` が出る。

## 6. コンテナから GPU が見えるか

```bash
docker run --rm --gpus all nvidia/cuda:12.6.3-base-ubuntu24.04 nvidia-smi
```

期待：§2 と同じく GPU 名と VRAM が出る（初回はイメージのダウンロードで数分かかる）。
- タグが見つからないと言われた場合は、Docker Hub の `nvidia/cuda` で `-base-ubuntu24.04` の付いた新しいタグに読み替える。

## 7. （任意）Ubuntu 内の確認

```bash
nvidia-smi
```

Ubuntu の中でも GPU が見えれば OK（Windows のドライバが渡されている）。**ここで `apt install nvidia-driver-*` などは絶対に実行しない。**

## 8. GPU ベンチマーク（Docker 公式の確認方法）

```bash
docker run --rm -it --gpus=all nvcr.io/nvidia/k8s/cuda-sample:nbody nbody -gpu -benchmark
```

期待：最後に `= xxxx.xxx single-precision GFLOP/s at 20 flops per interaction` のような行が出る。数値を控える（§11）。
- 途中に `MapSMtoCores for SM 8.9 is undefined` や `"Ampere"` と表示されるのは、サンプルが古く RTX 40 系（Ada、SM 8.9）を知らないだけで、問題ない（RTX 4060 Ti で約 11,000 GFLOP/s）。

## 9. Docker のデータ置き場と空き容量

- Docker のイメージ・ボリューム（今後のモデル重み 数GB〜十数GB、生成データ）は Docker Desktop の仮想ディスクに入る。既定は **C: ドライブ**。
- C: の空きが **100GB 未満**なら移動を推奨：Docker Desktop > Settings > Resources > Advanced > **Disk image location** を、容量の大きいドライブの**英数字だけのフォルダ**（例：`E:\DockerData`）に変更 → Apply & restart。
  - 日本語を含むパス（`D:\共有\…`）は避ける（`PROJECT.md` §4.2）。
- 確認：`docker system df`（エラーなく表が出れば OK）。

## 10. git の名前・メールを設定

現在このPCの git には名前・メールが未設定（コミット時に毎回指定が必要な状態）。Ubuntu と Windows の両方で使うなら両方で：

```bash
git config --global user.name "Varutan85"
git config --global user.email "190919004+Varutan85@users.noreply.github.com"
```

（GitHub の公開用 noreply アドレス。初回コミットと同じもの）

任意：GitHub CLI（`gh`）を入れておくと、T-007 以降の Issue・PR 作成を AI に任せやすい。
- Windows：`winget install --id GitHub.cli` → `gh auth login`

---

## よくある失敗と対処

| 症状 | 原因と対処 |
|---|---|
| `wsl --install` で「仮想マシン プラットフォームを有効にしてください」 | §1 の仮想化が無効。BIOS で VT-x を有効化 |
| `WslRegisterDistribution failed with error: 0x80370102` | 同上（仮想化無効） |
| Ubuntu で `docker` が `permission denied while trying to connect to the docker API at unix:///var/run/docker.sock` | WSL integration を ON にする前から開いていた Ubuntu を使っている。Ubuntu を `exit` で閉じて開き直す。直らなければ `groups` に `docker` があるか確認し、なければ `sudo usermod -aG docker $USER` の後に開き直す。**`sudo chmod 666 /var/run/docker.sock` は使わない**（誰でも Docker＝実質 root を操作できるようになる） |
| Ubuntu で `docker` が `dial unix /var/run/docker.sock: connect: no such file or directory` | Docker Desktop と Ubuntu の連携が切れている（`wsl --terminate`／`wsl --shutdown` の後など）。Docker Desktop を終了（タスクトレイのクジラ →「Quit Docker Desktop」）→ 起動し直し、「Engine running」になってから Ubuntu を開き直す |
| `docker run` で `error getting credentials - err: exec: "docker-credential-desktop.exe": executable file not found in $PATH` | Docker Desktop を入れる前から開いていた PowerShell／ターミナルから `wsl` を起動したため、Docker のフォルダが PATH に入っていない。**PowerShell のウィンドウを閉じて開き直して**から `wsl` で入り直す |
| Docker Desktop が「WSL 2 installation is incomplete」 | PowerShell（管理者）で `wsl --update` → PC 再起動 |
| `docker: Error response from daemon: could not select device driver "" with capabilities: [[gpu]]` | Windows の NVIDIA ドライバが古い／Docker Desktop が WSL2 エンジンでない。§2 と §5-4 を確認し、`wsl --shutdown` 後に Docker Desktop を再起動 |
| コンテナ内 `nvidia-smi` で `Failed to initialize NVML` | Ubuntu 内に Linux ドライバを入れてしまった可能性。`dpkg -l | grep nvidia` の結果を相談時に貼る |
| `free -h` の値が変わらない | `.wslconfig` の場所・名前の誤り（`.txt` が付いている等）。`wsl --shutdown` を忘れている |
| PC 全体が重い・Docker が落ちる | RAM 16GB に対し WSL 10GB は大きめ。変換中は Windows 側のアプリを閉じる。改善しなければ相談（`.wslconfig` を調整） |
| C: が一杯になった | §9 で Disk image location を移動。`docker system prune` で不要イメージ削除（ボリュームは消えない） |

---

## 11. 報告テンプレート（次のセッションに貼る）

```
## T-004 セットアップ結果（YYYY-MM-DD）
- Windows：（winver の表示 例：Windows 11 24H2 26100.xxxx）
- 仮想化：有効 / 無効
- NVIDIA ドライバ（Driver／KMD Version）：     / CUDA（CUDA／CUDA UMD Version）：
- wsl --version の WSL バージョン：      / カーネル：
- Ubuntu のバージョン（lsb_release -d）：
- free -h：Mem total =     、Swap total =
- docker version：Client =     、Server =
- コンテナ内 nvidia-smi：OK / NG（NG ならエラー全文）
- nbody：      GFLOP/s
- Docker Disk image location：      （C: の空き：     GB）
- git config user.name 設定：済 / 未
- 詰まった点・メモ：
```

## 12. 実施記録

> 手順に沿って実施した結果を、日付ごとに追記する（§11 のテンプレートに沿う）。

### T-004 セットアップ結果（2026-11-29、完了）
- Windows：Windows 11 Home 25H2（OS ビルド 26200.9974）
- 仮想化：有効（i7-14700F、20コア／28論理プロセッサ）
- NVIDIA ドライバ（KMD Version）：610.88 / CUDA（CUDA UMD Version）：13.3
  - GPU：NVIDIA GeForce RTX 4060 Ti、8188MiB、待機時の使用量 1658MiB（Chrome・VS Code・Claude 等を起動した状態）
- wsl --version の WSL バージョン：3.0.5.0 / カーネル：6.18.58.1-1
  - WSLg 1.0.79、Direct3D 1.611.1-81528511、DXCore 10.0.26100.1-240331-1435.ge-release
- Ubuntu のバージョン（lsb_release -d）：Ubuntu 26.04.1 LTS（`wsl -l -v` → `Ubuntu  Running  2`、既定のディストリビューション）
- free -h：Mem total = 9.7Gi、Swap total = 8.0Gi（`.wslconfig`：memory=10GB、swap=8GB）
- docker version：Client = 29.9.3、Server = Docker Desktop 4.100.1（Engine 29.9.3、containerd v2.4.2）。`docker run --rm hello-world` OK
- コンテナ内 nvidia-smi：OK（`nvidia/cuda:12.6.3-base-ubuntu24.04`。NVIDIA-SMI 610.57.01／KMD 610.88／CUDA UMD 13.3、RTX 4060 Ti、使用量 1751MiB / 8188MiB）
- nbody：11474.835 GFLOP/s（34816 bodies、10 iterations 21.127 ms）
- Docker Disk image location：既定（C: ドライブ）のまま（C: の空き：329GB。100GB 以上のため移動不要）。`docker system df` OK（イメージ 3件、809.7MB）
- git config user.name 設定：済（Windows・Ubuntu の両方、Varutan85）
- 詰まった点・メモ：
  - WSL 本体は導入済みだった（WSL 3.0.5.0）が、ディストリビューション（Ubuntu）は未導入だったため `wsl --install -d Ubuntu` で導入した。
  - nvidia-smi・wsl --version の表示が手順書の想定と異なったため、期待される出力を修正した（#7）。
  - Docker Desktop：Windows 11 Home のためインストーラーに「Use WSL 2 instead of Hyper-V」は出なかった（自動で WSL 2）。設定画面が新デザインで、手順書の項目名と違っていた（§5 を修正）。
  - Ubuntu から docker を使えるまでに3回エラーが出た（いずれも「よくある失敗」に追記）：
    1. `permission denied ... docker.sock`：WSL integration を ON にする前から開いていた Ubuntu だった。
    2. `wsl --terminate Ubuntu` 後に `no such file or directory ... docker.sock`：Docker Desktop との連携が切れた。Docker Desktop の再起動で解消。
    3. `docker-credential-desktop.exe: executable file not found in $PATH`：Docker Desktop を入れる前から開いていた PowerShell から `wsl` を起動していた。PowerShell を開き直して解消。

---

## 参考（一次情報）

- Docker Desktop GPU support：https://docs.docker.com/desktop/features/gpu/
- NVIDIA CUDA on WSL User Guide：https://docs.nvidia.com/cuda/wsl-user-guide/
- Microsoft WSL の設定（.wslconfig）：https://learn.microsoft.com/windows/wsl/wsl-config

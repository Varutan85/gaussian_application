# 00. WSL2 と Docker Desktop の関係（しくみの説明）

> 対象：このプロジェクトの開発PC（Windows 11 Home、`PROJECT.md` §4.1）
> 作成：2026-11-29（T-004 の実施後、人間の依頼で作成）
> 位置づけ：手順書 `01-windows-wsl2-docker.md` の前提知識。手順ではなく「何がどこで動いているか」の説明。

---

## 1. ひとことで

- **WSL2** は、Windows の中に**軽い仮想マシン（Linux の VM）を1台**動かすしくみ。その VM の上で、Ubuntu などの Linux（ディストリビューション）を動かす。
- **Docker Desktop** は、その同じ VM の中に**自分専用の Linux（`docker-desktop`）**を作り、そこで Docker 本体（Docker Engine）を動かす。
- **Ubuntu の中に Docker 本体は入っていない。** Ubuntu から打つ `docker` コマンドは、隣の `docker-desktop` で動いている Docker 本体に「この命令を実行して」と頼んでいるだけ。この橋渡しが設定画面の **WSL integration**。
- コンテナ（TripoSplat などを動かす箱）も、Ubuntu の中ではなく `docker-desktop` 側で動く。

## 2. 全体の構成

```mermaid
flowchart TB
  subgraph WIN["Windows 11"]
    DDAPP["Docker Desktop アプリ<br/>（画面・設定・クジラのアイコン）"]
    PS["PowerShell<br/>docker コマンド"]
    DRV["NVIDIA ドライバ（Windows 用）"]
    subgraph VM["WSL2 の軽量 VM（1台。Linux カーネルは共通）"]
      subgraph UB["Ubuntu 26.04（自分で入れた Linux）"]
        CLI["docker コマンド<br/>（Docker Desktop が差し込んだもの）"]
        SRC["/mnt/d/共有/... のコード<br/>（Windows のフォルダが見えている）"]
      end
      subgraph DD["docker-desktop（Docker Desktop 専用の Linux）"]
        ENG["Docker Engine（Docker 本体）"]
        CT["コンテナ<br/>（例：TripoSplat の backend）"]
        VOL["イメージ・ボリューム<br/>（モデル重み・生成データ）"]
      end
    end
  end
  DDAPP -- "起動・管理" --> DD
  CLI -- "命令を送る（/var/run/docker.sock）" --> ENG
  PS -- "命令を送る" --> ENG
  ENG -- "作る・動かす" --> CT
  CT -- "読み書き" --> VOL
  DRV -- "GPU を VM に渡す" --> CT
```

| もの | どこにある | 何をする |
|---|---|---|
| WSL2 の VM | Windows の中（1台だけ） | Linux を動かす土台。Ubuntu も `docker-desktop` もこの上で動く |
| Ubuntu | WSL2 の VM の中 | 人間・AI が作業する Linux。`docker` コマンドを打つ場所 |
| `docker-desktop` | WSL2 の VM の中 | Docker Desktop が自動で作る専用の Linux。触らなくてよい |
| Docker Engine | `docker-desktop` の中 | コンテナを作って動かす本体 |
| Docker Desktop アプリ | Windows | `docker-desktop` と Docker Engine の起動・停止、設定画面 |
| NVIDIA ドライバ | Windows | Windows 用のドライバが WSL2 の VM に GPU を渡す（だから **Ubuntu に Linux 用ドライバを入れてはいけない**） |

- `wsl -l -v` を打つと `Ubuntu` に加えて `docker-desktop` も表示されることがある（Docker Desktop が動いているとき）。これが上の「専用の Linux」。
- Ubuntu と `docker-desktop` は同じ VM の中にいるので、メモリの上限（`.wslconfig` の 10GB）は**両方の合計**にかかる。

## 3. 起動の流れ

```mermaid
sequenceDiagram
  actor H as 人間
  participant APP as Docker Desktop アプリ（Windows）
  participant VM as WSL2 の VM
  participant DD as docker-desktop
  participant UB as Ubuntu
  H->>APP: スタートメニューから起動
  APP->>VM: VM を起動（止まっていれば）
  APP->>DD: docker-desktop を起動
  DD->>DD: Docker Engine が起動
  APP-->>H: 「Engine running」（緑）
  H->>UB: PowerShell で wsl（または Ubuntu を開く）
  UB->>VM: 同じ VM の中で Ubuntu が起動
  APP->>UB: WSL integration：docker コマンドと接続口を差し込む
  H->>UB: docker run ...
  UB->>DD: 命令を送る
  DD->>DD: コンテナを作って動かす（GPU も使える）
  DD-->>UB: 結果を返す
```

1. **PC を起動しただけでは何も動かない**（Docker Desktop の自動起動を OFF にしているため）。
2. **Docker Desktop を起動**すると、WSL2 の VM と `docker-desktop` が立ち上がり、Docker Engine が動き出す。左下が「Engine running」になったら準備完了。
3. **Ubuntu を開く**（PowerShell で `wsl`）。Ubuntu は同じ VM の中で起動し、Docker Desktop が `docker` コマンドと接続口（`/var/run/docker.sock`）を差し込む。
4. Ubuntu で `docker run ...` を打つと、命令が `docker-desktop` の Docker Engine に届き、そこでコンテナが動く。
   - 順番は逆でもよい（Ubuntu を先に開いても、Docker Desktop が起動した時点で差し込まれる）。ただし差し込みに失敗したら、Docker Desktop の再起動 → Ubuntu の開き直しで直る。

## 4. 終了の流れ（メモリを Windows に返す）

1. タスクトレイのクジラを右クリック →「**Quit Docker Desktop**」。`docker-desktop` と Docker Engine が止まる（動いていたコンテナも止まる）。
2. Ubuntu の画面を `exit` で閉じる。
3. Linux が1つも動いていない状態がしばらく続くと、**WSL2 の VM ごと自動で止まり**、メモリが Windows に戻る。
   - すぐに戻したいときは PowerShell で `wsl --shutdown`（Ubuntu も `docker-desktop` も全部止まる）。

## 5. ファイルの置き場所

| もの | 置き場所（Windows から見た場所） | 備考 |
|---|---|---|
| コード | `D:\共有\claude_dev\gaussian_application`（Ubuntu からは `/mnt/d/共有/claude_dev/gaussian_application`） | Windows のフォルダを VM から覗いている。**読み書きが遅い**ので、大きなデータは置かない（`PROJECT.md` §4.2） |
| Ubuntu の中身（ホームフォルダ等） | C: の仮想ディスク（`ext4.vhdx`） | Ubuntu 専用 |
| Docker のイメージ・ボリューム（モデル重み・生成データ） | C: の仮想ディスク（Docker Desktop の `Disk image location`） | `docker-desktop` 専用。速い。`docker system df` で使用量を確認 |

## 6. T-004 で出たエラーを、この図で読み解く

| エラー | 図で言うと |
|---|---|
| `permission denied ... docker.sock` | Ubuntu に接続口は差し込まれたが、差し込む前から開いていた Ubuntu の画面には使う権限が反映されていなかった |
| `no such file or directory ... docker.sock` | `wsl --terminate Ubuntu` で Ubuntu を止めたため、差し込みが外れた。Docker Desktop を再起動して差し込み直した |
| `docker-credential-desktop.exe ... not found in $PATH` | Ubuntu の `docker` は、ログイン情報の扱いだけ Windows 側の Docker Desktop の部品に頼っている。古い PowerShell から起動した Ubuntu は、その部品の場所（PATH）を知らなかった |

# 依存ライセンス台帳

- 方針：商用利用が可能なライセンスのみ採用する（`PROJECT.md` §5）。書式と判定の目安は `.claude/skills/license-ledger/SKILL.md`。
- **追記のみ**。依存を追加した本人が記録する。他人の行は書き換えず、古くなった行は注意事項に「廃止：日付・理由」を追記する。
- 「開発ツール」は配布物（ビルド後の frontend、backend のイメージ）に含まれないもの。方針の対象外だが、確認のため記録しておく。
- 初版の全体（TripoSplat・モデル重み・ビューア等）は T-008 でまとめる。

## Python（backend）

| 名称 | バージョン／リビジョン | 種別 | ライセンス | 用途 | 注意事項 | 確認元 | 記録者・日付 |
|---|---|---|---|---|---|---|---|
| ruff | 0.17.6 | Python | MIT | lint・整形（開発ツール） | なし | PyPI メタデータ（License-Expression） | Env 2026-11-29 |
| mypy | 2.4.1 | Python | MIT | 型チェック（開発ツール） | 推移的依存（mypy_extensions、typing_extensions、librt、pathspec、ast_serialize）は MIT／PSF／MPL-2.0 等。開発ツールのため対象外 | PyPI メタデータ | Env 2026-11-29 |
| pytest | 9.2.0 | Python | MIT | テスト（開発ツール） | なし | PyPI メタデータ | Env 2026-11-29 |

## npm（frontend）

| 名称 | バージョン／リビジョン | 種別 | ライセンス | 用途 | 注意事項 | 確認元 | 記録者・日付 |
|---|---|---|---|---|---|---|---|
| react | 19.3.1 | npm | MIT | UI（配布物に含まれる） | なし | npm メタデータ | Env 2026-11-29 |
| react-dom | 19.3.1 | npm | MIT | UI（配布物に含まれる） | なし | npm メタデータ | Env 2026-11-29 |
| vite | 8.4.0 | npm | MIT | ビルド・開発サーバー（開発ツール） | 推移的依存 lightningcss は **MPL-2.0**、caniuse-lite は **CC-BY-4.0**。どちらもビルド時のみで、ビルド後の成果物には含まれない | npm メタデータ、`node_modules` の package.json 走査 | Env 2026-11-29 |
| @vitejs/plugin-react | 6.3.0 | npm | MIT | Vite の React 対応（開発ツール） | なし | npm メタデータ | Env 2026-11-29 |
| typescript | 6.0.3 | npm | Apache-2.0 | 型チェック（開発ツール） | 7.x は typescript-eslint 8.74 が未対応（peer：`<6.1.0`）のため 6.0 に固定 | npm メタデータ | Env 2026-11-29 |
| eslint | 10.16.0 | npm | MIT | lint（開発ツール） | なし | npm メタデータ | Env 2026-11-29 |
| @eslint/js | 10.0.1 | npm | MIT | ESLint 推奨ルール（開発ツール） | なし | npm メタデータ | Env 2026-11-29 |
| typescript-eslint | 8.74.0 | npm | MIT | TS 用 lint（開発ツール） | なし | npm メタデータ | Env 2026-11-29 |
| eslint-plugin-react-hooks | 7.1.1 | npm | MIT | React Hooks の lint（開発ツール） | なし | npm メタデータ | Env 2026-11-29 |
| eslint-plugin-react-refresh | 0.5.8 | npm | MIT | HMR 向け lint（開発ツール） | なし | npm メタデータ | Env 2026-11-29 |
| eslint-config-prettier | 10.1.9 | npm | MIT | ESLint と Prettier の衝突回避（開発ツール） | なし | npm メタデータ | Env 2026-11-29 |
| globals | 17.14.0 | npm | MIT | ESLint のグローバル定義（開発ツール） | なし | npm メタデータ | Env 2026-11-29 |
| prettier | 3.10.1 | npm | MIT | 整形（開発ツール） | なし | npm メタデータ | Env 2026-11-29 |
| vitest | 5.1.2 | npm | MIT | ユニットテスト（開発ツール） | なし | npm メタデータ | Env 2026-11-29 |
| jsdom | 31.0.1 | npm | MIT | Vitest の DOM 環境（開発ツール） | なし | npm メタデータ | Env 2026-11-29 |
| @types/react | 19.3.3 | npm | MIT | 型定義（開発ツール） | なし | npm メタデータ | Env 2026-11-29 |
| @types/react-dom | 19.3.0 | npm | MIT | 型定義（開発ツール） | なし | npm メタデータ | Env 2026-11-29 |
| @types/node | 22.20.7 | npm | MIT | `vite.config.ts` の型定義（開発ツール） | Node 22 系（`engines`）に合わせて 22 系に固定 | npm メタデータ | Env 2026-11-29 |

- 推移的依存（npm、2026-11-29 時点 208 件）の内訳：MIT 162、Apache-2.0 17、ISC 11、BSD-2-Clause 8、BSD-3-Clause 3、BlueOak-1.0.0 3、MPL-2.0 3（lightningcss 系）、CC-BY-4.0 1（caniuse-lite）。後の2つは上記 vite の注意事項のとおり。

## GitHub Actions（CI）

| 名称 | バージョン／リビジョン | 種別 | ライセンス | 用途 | 注意事項 | 確認元 | 記録者・日付 |
|---|---|---|---|---|---|---|---|
| actions/checkout | v6 | GitHub Action | MIT | CI でリポジトリを取得（開発ツール） | GitHub 製。配布物に含まれない。2026-11-29 追記：v6.1.0（`d23441a`）に SHA 固定 | リポジトリの LICENSE | Env 2026-11-29 |
| actions/setup-python | v6 | GitHub Action | MIT | CI で Python 3.12 を用意（開発ツール） | GitHub 製。配布物に含まれない。2026-11-29 追記：v6.3.0（`ece7cb0`）に SHA 固定 | リポジトリの LICENSE | Env 2026-11-29 |
| actions/setup-node | v6 | GitHub Action | MIT | CI で Node 22 を用意（開発ツール） | GitHub 製。配布物に含まれない。2026-11-29 追記：v6.5.0（`2499707`）に SHA 固定 | リポジトリの LICENSE | Env 2026-11-29 |

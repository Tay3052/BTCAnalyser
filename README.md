# Bitcoin Legacy Vanity Address Generator

指定した文字列で始まるBitcoin Legacyアドレス（P2PKH、1始まり）を生成するツールです。

## 機能

- 指定した文字列で始まるBitcoin Legacyアドレスを生成
- 秘密鍵（WIF形式）の出力
- 試行回数と経過時間の表示
- 結果の安全な保存（ファイルパーミッション600）

## インストール

### 必要な環境

- Python 3.10以上

### 依存パッケージのインストール

```bash
pip install -r requirements.txt
```

## 使い方

### CPU版（基本版）

```bash
python vanity_generator.py --pattern "1Tree"
```

### マルチプロセス版（CPU全コア活用）🚀

CPUの全コアを活用して高速化します。

```bash
# マルチプロセス版の基本的な使い方
python vanity_generator_mp.py --pattern "1Tree"

# ワーカー数を指定
python vanity_generator_mp.py --pattern "1Tree" --workers 8

# 大文字小文字を区別しない
python vanity_generator_mp.py --pattern "1tree" --case-insensitive
```

### GPU版（最速版）⚡

**注意**: GPU版を使用するには、NVIDIA GPUとCUDA対応のPyTorchが必要です。

```bash
# GPU版の基本的な使い方
python vanity_generator_gpu.py --pattern "1Tree"

# バッチサイズを大きくして高速化
python vanity_generator_gpu.py --pattern "1Tree" --batch-size 50000

# 大文字小文字を区別しない
python vanity_generator_gpu.py --pattern "1tree" --case-insensitive
```

### オプション

**CPU版:**
- `--pattern`: 検索パターン（必須）- アドレスの先頭に一致させる文字列
- `--case-insensitive`: 大文字小文字を区別しない

**マルチプロセス版:**
- `--pattern`: 検索パターン（必須）
- `--case-insensitive`: 大文字小文字を区別しない
- `--workers`: ワーカー数（デフォルト: CPUコア数）

**GPU版:**
- `--pattern`: 検索パターン（必須）
- `--case-insensitive`: 大文字小文字を区別しない
- `--batch-size`: バッチサイズ（デフォルト: 10000、大きいほど高速）
- `--workers`: ワーカー数（デフォルト: CPUコア数）

### 使用例

```bash
# CPU版 - 基本的な使い方
python vanity_generator.py --pattern "1Tree"

# CPU版 - 大文字小文字を区別しない
python vanity_generator.py --pattern "1tree" --case-insensitive

# マルチプロセス版 - CPU全コア活用
python vanity_generator_mp.py --pattern "1Tree" --workers 8

# GPU版 - 高速探索
python vanity_generator_gpu.py --pattern "1Tree" --batch-size 50000

# GPU版 - 最大パフォーマンス
python vanity_generator_gpu.py --pattern "1Tree" --batch-size 100000 --workers 8
```

## 出力例

```
[*] 目標パターン: 1Tree
[*] 期待試行回数: 約11,316,496回
[*] 探索開始...

[*] 試行回数: 10,000 (0.5秒経過, 約20,000回/秒)
[*] 試行回数: 100,000 (5.0秒経過, 約20,000回/秒)
[*] 試行回数: 1,234,567 (62.0秒経過, 約19,900回/秒)

[✓] 見つかりました！
アドレス: 1TreeXyZ1a2b3c4d5e6f7g8h9i0j
秘密鍵 (WIF): L1aB2cD3eF4gH5iJ6kL7mN8oP9qR0sT1uV2wX3yZ4...
試行回数: 1,234,567回
経過時間: 62.30秒

結果を results/1Tree_20260112_143022.txt に保存しました。
```

## パフォーマンス

### パフォーマンス比較

| 指定文字数 | 期待試行回数 | CPU版 | マルチプロセス版 | GPU版 |
|----------|-------------|------|--------------|------|
| 4文字 | 約195,000回 | 数秒 | 瞬時 | 瞬時 |
| 5文字 | 約1,130万回 | 数分 | 数秒 | 数秒 |
| 6文字 | 約6.5億回 | 数時間 | 数分 | 数分 |
| 7文字 | 約380億回 | 数日 | 数時間 | 数時間 |
| 8文字 | 約2.2兆回 | 数週間 | 数日 | 数日 |

**パフォーマンス目安:**
- **CPU版**: 1秒あたり約10万回程度の試行
- **マルチプロセス版**: CPUコア数分の並列化（例: 8コアで約80万回/秒）
- **GPU版**: 数百〜数千倍の高速化が期待できます（GPU性能により異なります）

**推奨:**
- 短いパターン（4-5文字）: マルチプロセス版で十分
- 長いパターン（6文字以上）: GPU版が最速

## セキュリティ警告

⚠️ **重要な注意事項**

1. **秘密鍵の管理**
   - 生成された秘密鍵は絶対に他人と共有しないでください
   - 秘密鍵を失うと、そのアドレスの資金にアクセスできなくなります
   - 複数の安全な場所にバックアップを保存してください

2. **テスト推奨**
   - 本番使用前に必ずテストネットで検証してください
   - 少量の資金でテストしてから本番使用してください

3. **ファイルの保護**
   - 生成された結果ファイル（`results/`ディレクトリ内）は適切に保護してください
   - 不要になった秘密鍵は安全に削除してください

4. **乱数生成**
   - このツールはOSの暗号学的乱数生成器（`secrets`モジュール）を使用しています
   - 予測可能な乱数生成器は使用していません

## ファイル構成

```
btc-vanity-generator/
├── README.md                 # このファイル
├── requirements.txt          # Pythonパッケージ依存関係
├── vanity_generator.py       # メインスクリプト（CPU版）
├── vanity_generator_mp.py    # メインスクリプト（マルチプロセス版）🚀
├── vanity_generator_gpu.py   # メインスクリプト（GPU版）⚡
├── btc_utils.py             # Bitcoin関連ユーティリティ（CPU版）
├── btc_utils_gpu.py         # Bitcoin関連ユーティリティ（GPU版）
├── config.py                # 設定ファイル
├── results/                 # 生成結果の保存先
└── tests/                   # テストコード
    └── test_generator.py
```

## 技術仕様

### アドレス形式

- **Bitcoin Legacy Address（P2PKH）**
- プレフィックス: `1`
- 文字セット: Base58（0, O, I, l を除く）
- アドレス長: 26〜35文字

### 生成フロー

1. 秘密鍵生成（256bit乱数）
2. 公開鍵導出（secp256k1楕円曲線）
3. 公開鍵ハッシュ（SHA256 → RIPEMD160）
4. Base58Checkエンコード（バージョンバイト0x00 + チェックサム）
5. パターンマッチング
6. マッチしたら保存、しなければ1に戻る

## ライセンス

このツールは教育目的で提供されています。使用は自己責任でお願いします。

## 参考資料

- [Bitcoin Wiki - Technical background of version 1 Bitcoin addresses](https://en.bitcoin.it/wiki/Technical_background_of_version_1_Bitcoin_addresses)
- [Base58Check encoding](https://en.bitcoin.it/wiki/Base58Check_encoding)
- [secp256k1 楕円曲線](https://en.bitcoin.it/wiki/Secp256k1)

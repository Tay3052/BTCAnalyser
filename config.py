"""
設定ファイル
"""
import os

# 結果保存ディレクトリ
RESULTS_DIR = os.path.join(os.path.dirname(__file__), 'results')

# 進捗表示の間隔（試行回数）
PROGRESS_INTERVAL = 100000000000

# ファイルパーミッション（600 = 所有者のみ読み書き可能）
FILE_PERMISSIONS = 0o600

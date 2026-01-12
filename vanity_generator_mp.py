#!/usr/bin/env python3
"""
Bitcoin Legacy Vanity Address Generator - マルチプロセス版
指定した文字列で始まるBitcoinアドレスを生成します（CPU全コア活用版）
"""
import argparse
import os
import sys
import time
from datetime import datetime
from multiprocessing import Pool, Manager, Value
from btc_utils import generate_private_key, private_key_to_address, private_key_to_wif
import config


def estimate_difficulty(pattern_length: int) -> int:
    """パターン長から期待試行回数を推定"""
    base58_chars = 58
    return int(base58_chars ** pattern_length)


def format_number(num: int) -> str:
    """数値をカンマ区切りでフォーマット"""
    return f"{num:,}"


def save_result(pattern: str, address: str, private_key: bytes, wif: str, 
                attempts: int, elapsed_time: float):
    """生成結果をファイルに保存"""
    os.makedirs(config.RESULTS_DIR, exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{pattern}_{timestamp}.txt"
    filepath = os.path.join(config.RESULTS_DIR, filename)
    
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write("=" * 60 + "\n")
        f.write("Bitcoin Vanity Address Generator - 生成結果 (マルチプロセス版)\n")
        f.write("=" * 60 + "\n\n")
        f.write(f"検索パターン: {pattern}\n")
        f.write(f"生成アドレス: {address}\n")
        f.write(f"試行回数: {format_number(attempts)}回\n")
        f.write(f"経過時間: {elapsed_time:.2f}秒\n")
        f.write(f"生成日時: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        f.write("-" * 60 + "\n")
        f.write("秘密鍵情報（絶対に他人と共有しないでください！）\n")
        f.write("-" * 60 + "\n")
        f.write(f"秘密鍵 (HEX): {private_key.hex()}\n")
        f.write(f"秘密鍵 (WIF): {wif}\n")
        f.write("\n")
        f.write("警告: この秘密鍵を安全に保管してください。\n")
        f.write("      本番使用前に必ずテストネットで検証してください。\n")
        f.write("=" * 60 + "\n")
    
    try:
        os.chmod(filepath, config.FILE_PERMISSIONS)
    except Exception as e:
        print(f"[!] 警告: ファイルパーミッションの設定に失敗しました: {e}")
    
    return filepath


def worker_process(args):
    """
    ワーカープロセス関数
    """
    pattern, pattern_lower, case_insensitive, counter, found_flag, result_dict = args
    
    while not found_flag.value:
        # 秘密鍵生成
        private_key = generate_private_key()
        
        # アドレス生成
        address = private_key_to_address(private_key, compressed=False)
        
        # カウンターをインクリメント
        with counter.get_lock():
            counter.value += 1
            attempts = counter.value
        
        # パターンマッチング
        match = False
        if case_insensitive:
            if address.lower().startswith(pattern_lower):
                match = True
        else:
            if address.startswith(pattern):
                match = True
        
        # マッチした場合
        if match:
            found_flag.value = True
            wif = private_key_to_wif(private_key, compressed=False)
            result_dict['address'] = address
            result_dict['private_key'] = private_key
            result_dict['wif'] = wif
            result_dict['attempts'] = attempts
            return (address, private_key, wif, attempts)
    
    return None


def generate_vanity_address_mp(pattern: str, case_insensitive: bool = False, num_workers: int = None):
    """
    マルチプロセス版バニティアドレス生成
    
    Args:
        pattern: 検索パターン
        case_insensitive: 大文字小文字を区別しないか
        num_workers: ワーカー数（Noneの場合はCPUコア数）
    
    Returns:
        tuple: (アドレス, 秘密鍵, WIF, 試行回数, 経過時間)
    """
    import multiprocessing as mp
    
    if num_workers is None:
        num_workers = mp.cpu_count()
    
    # パターンの正規化
    if case_insensitive:
        pattern_lower = pattern.lower()
    else:
        pattern_lower = None
    
    # 難易度の警告表示
    pattern_length = len(pattern)
    expected_attempts = estimate_difficulty(pattern_length)
    
    print(f"[*] 目標パターン: {pattern}")
    print(f"[*] 期待試行回数: 約{format_number(expected_attempts)}回")
    print(f"[*] ワーカー数: {num_workers}プロセス")
    if pattern_length >= 7:
        print(f"[!] 警告: {pattern_length}文字のパターンは非常に時間がかかる可能性があります。")
    print(f"[*] 探索開始（マルチプロセス）...\n")
    
    start_time = time.time()
    
    # 共有変数
    manager = Manager()
    counter = manager.Value('i', 0)
    found_flag = manager.Value('b', False)
    result_dict = manager.dict()
    
    # ワーカー引数
    worker_args = (pattern, pattern_lower, case_insensitive, counter, found_flag, result_dict)
    
    # 進捗表示用のスレッド
    def progress_monitor():
        last_count = 0
        while not found_flag.value:
            time.sleep(1)  # 1秒ごとにチェック
            current_count = counter.value
            if current_count > last_count:
                elapsed = time.time() - start_time
                rate = current_count / elapsed if elapsed > 0 else 0
                print(f"[*] 試行回数: {format_number(current_count)} "
                      f"({elapsed:.1f}秒経過, "
                      f"約{format_number(int(rate))}回/秒)")
                last_count = current_count
    
    import threading
    progress_thread = threading.Thread(target=progress_monitor, daemon=True)
    progress_thread.start()
    
    try:
        # マルチプロセスプール
        with Pool(processes=num_workers) as pool:
            # ワーカーを起動
            results = pool.map(worker_process, [worker_args] * num_workers)
            
            # 結果を取得
            for result in results:
                if result is not None:
                    address, private_key, wif, attempts = result
                    elapsed_time = time.time() - start_time
                    
                    print(f"\n[✓] 見つかりました！")
                    print(f"アドレス: {address}")
                    print(f"秘密鍵 (WIF): {wif}")
                    print(f"試行回数: {format_number(attempts)}回")
                    print(f"経過時間: {elapsed_time:.2f}秒")
                    
                    return address, private_key, wif, attempts, elapsed_time
            
            # フォールバック（共有変数から取得）
            if found_flag.value and 'address' in result_dict:
                address = result_dict['address']
                private_key = result_dict['private_key']
                wif = result_dict['wif']
                attempts = result_dict['attempts']
                elapsed_time = time.time() - start_time
                
                print(f"\n[✓] 見つかりました！")
                print(f"アドレス: {address}")
                print(f"秘密鍵 (WIF): {wif}")
                print(f"試行回数: {format_number(attempts)}回")
                print(f"経過時間: {elapsed_time:.2f}秒")
                
                return address, private_key, wif, attempts, elapsed_time
    
    except KeyboardInterrupt:
        elapsed_time = time.time() - start_time
        attempts = counter.value
        print(f"\n[!] 中断されました。")
        print(f"試行回数: {format_number(attempts)}回")
        print(f"経過時間: {elapsed_time:.2f}秒")
        sys.exit(0)


def main():
    """メイン関数"""
    parser = argparse.ArgumentParser(
        description='Bitcoin Legacy Vanity Address Generator (マルチプロセス版)',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用例:
  python vanity_generator_mp.py --pattern "1Tree"
  python vanity_generator_mp.py --pattern "1tree" --case-insensitive --workers 8
        """
    )
    
    parser.add_argument(
        '--pattern',
        type=str,
        required=True,
        help='検索パターン（アドレスの先頭に一致させる文字列）'
    )
    
    parser.add_argument(
        '--case-insensitive',
        action='store_true',
        help='大文字小文字を区別しない'
    )
    
    parser.add_argument(
        '--workers',
        type=int,
        default=None,
        help='ワーカー数（デフォルト: CPUコア数）'
    )
    
    args = parser.parse_args()
    
    # パターンの検証
    pattern = args.pattern
    if not pattern:
        print("[!] エラー: パターンが指定されていません。")
        sys.exit(1)
    
    base58_chars = set('123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz')
    if not all(c in base58_chars for c in pattern):
        print("[!] エラー: パターンにBase58に含まれない文字が含まれています。")
        print("[!] Base58文字セット: 0, O, I, l を除く英数字")
        sys.exit(1)
    
    # バニティアドレス生成
    address, private_key, wif, attempts, elapsed_time = generate_vanity_address_mp(
        pattern,
        case_insensitive=args.case_insensitive,
        num_workers=args.workers
    )
    
    # 結果を保存
    filepath = save_result(pattern, address, private_key, wif, attempts, elapsed_time)
    print(f"\n結果を {filepath} に保存しました。")


if __name__ == '__main__':
    main()

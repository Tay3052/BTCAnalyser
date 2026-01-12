#!/usr/bin/env python3
"""
Bitcoin Legacy Vanity Address Generator - GPU版
指定した文字列で始まるBitcoinアドレスを生成します（GPU加速版）
"""
import argparse
import os
import sys
import time
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
import multiprocessing as mp
from btc_utils_gpu import (
    check_gpu_available,
    get_gpu_info,
    diagnose_gpu,
    generate_private_keys_batch,
    private_key_to_address_batch_gpu,
    private_key_to_wif
)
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
        f.write("Bitcoin Vanity Address Generator - 生成結果 (GPU版)\n")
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


def process_batch_worker(args):
    """
    バッチ処理ワーカー（マルチプロセス用）
    """
    batch_size, pattern, pattern_lower, case_insensitive, device = args
    
    # 秘密鍵バッチ生成
    private_keys = generate_private_keys_batch(batch_size, device=device)
    
    # アドレス生成
    addresses = private_key_to_address_batch_gpu(private_keys, compressed=False, device=device)
    
    # パターンマッチング
    for i, address in enumerate(addresses):
        match = False
        if case_insensitive:
            if address.lower().startswith(pattern_lower):
                match = True
        else:
            if address.startswith(pattern):
                match = True
        
        if match:
            private_key_bytes = bytes(private_keys[i].cpu().numpy().tolist())
            return (address, private_key_bytes, i)
    
    return None


def generate_vanity_address_gpu(pattern: str, case_insensitive: bool = False, 
                                batch_size: int = 10000, num_workers: int = None):
    """
    GPU版バニティアドレス生成
    
    Args:
        pattern: 検索パターン
        case_insensitive: 大文字小文字を区別しないか
        batch_size: バッチサイズ
        num_workers: ワーカー数（Noneの場合はCPUコア数）
    
    Returns:
        tuple: (アドレス, 秘密鍵, WIF, 試行回数, 経過時間)
    """
    # GPUチェック
    if not check_gpu_available():
        print("[!] エラー: GPUが利用できません。")
        print("\n[診断情報]")
        diag = diagnose_gpu()
        print(f"  PyTorchバージョン: {diag['torch_version']}")
        print(f"  CUDA利用可能: {diag['cuda_available']}")
        if diag['cuda_version']:
            print(f"  CUDAバージョン: {diag['cuda_version']}")
        if diag['error_message']:
            print(f"  問題: {diag['error_message']}")
        print("\n[解決方法]")
        print("  1. PyTorchのCUDA版をインストールしてください:")
        print("     pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu118")
        print("     (CUDA 11.8の場合。お使いのCUDAバージョンに合わせて調整してください)")
        print("  2. または、マルチプロセス版を使用してください:")
        print("     python vanity_generator_mp.py --pattern <パターン>")
        sys.exit(1)
    
    gpu_info = get_gpu_info()
    print(f"[*] GPU検出: {gpu_info['device_name']}")
    print(f"[*] GPUメモリ: {gpu_info['memory_total']:.1f} GB")
    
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
    print(f"[*] バッチサイズ: {format_number(batch_size)}")
    if pattern_length >= 7:
        print(f"[!] 警告: {pattern_length}文字のパターンは非常に時間がかかる可能性があります。")
    print(f"[*] 探索開始（GPU加速）...\n")
    
    attempts = 0
    start_time = time.time()
    device = 'cuda'
    
    # ワーカー数の決定
    if num_workers is None:
        num_workers = mp.cpu_count()
    
    try:
        with ThreadPoolExecutor(max_workers=num_workers) as executor:
            futures = []
            
            while True:
                # バッチ処理を並列実行
                batch_args = [
                    (batch_size, pattern, pattern_lower, case_insensitive, device)
                    for _ in range(num_workers)
                ]
                
                # 新しいバッチを送信
                for args in batch_args:
                    future = executor.submit(process_batch_worker, args)
                    futures.append(future)
                
                # 完了したバッチをチェック
                for future in as_completed(futures):
                    attempts += batch_size
                    result = future.result()
                    
                    # 進捗表示
                    if attempts % (batch_size * 10) == 0:
                        elapsed = time.time() - start_time
                        rate = attempts / elapsed if elapsed > 0 else 0
                        print(f"[*] 試行回数: {format_number(attempts)} "
                              f"({elapsed:.1f}秒経過, "
                              f"約{format_number(int(rate))}回/秒)")
                    
                    # マッチした場合
                    if result is not None:
                        address, private_key_bytes, batch_index = result
                        elapsed_time = time.time() - start_time
                        wif = private_key_to_wif(private_key_bytes, compressed=False)
                        
                        print(f"\n[✓] 見つかりました！")
                        print(f"アドレス: {address}")
                        print(f"秘密鍵 (WIF): {wif}")
                        print(f"試行回数: {format_number(attempts)}回")
                        print(f"経過時間: {elapsed_time:.2f}秒")
                        
                        # 残りのタスクをキャンセル
                        for f in futures:
                            f.cancel()
                        
                        return address, private_key_bytes, wif, attempts, elapsed_time
                
                # 完了したタスクをクリア
                futures = [f for f in futures if not f.done()]
                
    except KeyboardInterrupt:
        elapsed_time = time.time() - start_time
        print(f"\n[!] 中断されました。")
        print(f"試行回数: {format_number(attempts)}回")
        print(f"経過時間: {elapsed_time:.2f}秒")
        sys.exit(0)


def main():
    """メイン関数"""
    parser = argparse.ArgumentParser(
        description='Bitcoin Legacy Vanity Address Generator (GPU版)',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用例:
  python vanity_generator_gpu.py --pattern "1Tree"
  python vanity_generator_gpu.py --pattern "1tree" --case-insensitive --batch-size 50000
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
        '--batch-size',
        type=int,
        default=10000,
        help='バッチサイズ（デフォルト: 10000）'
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
    address, private_key, wif, attempts, elapsed_time = generate_vanity_address_gpu(
        pattern,
        case_insensitive=args.case_insensitive,
        batch_size=args.batch_size,
        num_workers=args.workers
    )
    
    # 結果を保存
    filepath = save_result(pattern, address, private_key, wif, attempts, elapsed_time)
    print(f"\n結果を {filepath} に保存しました。")


if __name__ == '__main__':
    main()

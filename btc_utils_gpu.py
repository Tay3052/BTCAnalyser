"""
Bitcoin Legacy Address (P2PKH) 生成ユーティリティ - GPU版
PyTorchを使用してGPUで並列処理を行います
"""
import hashlib
import secrets
import numpy as np
import torch
from Crypto.Hash import RIPEMD160
import base58
from ecdsa import SigningKey, SECP256k1


def check_gpu_available():
    """
    GPUが利用可能かチェック
    
    Returns:
        bool: GPUが利用可能な場合True
    """
    return torch.cuda.is_available()


def diagnose_gpu():
    """
    GPU環境の診断情報を表示
    
    Returns:
        dict: 診断情報
    """
    info = {
        'torch_version': torch.__version__,
        'cuda_available': torch.cuda.is_available(),
        'cuda_version': None,
        'cuda_device_count': 0,
        'device_name': None,
        'error_message': None
    }
    
    try:
        if torch.cuda.is_available():
            info['cuda_version'] = torch.version.cuda
            info['cuda_device_count'] = torch.cuda.device_count()
            info['device_name'] = torch.cuda.get_device_name(0)
        else:
            # CUDAが利用できない理由を調査
            try:
                import subprocess
                result = subprocess.run(['nvidia-smi'], capture_output=True, text=True, timeout=5)
                if result.returncode == 0:
                    info['error_message'] = 'nvidia-smiは動作しますが、PyTorchがCUDAを検出できません。PyTorchのCUDA版をインストールしてください。'
                else:
                    info['error_message'] = 'nvidia-smiが実行できません。NVIDIAドライバーがインストールされていない可能性があります。'
            except FileNotFoundError:
                info['error_message'] = 'nvidia-smiが見つかりません。NVIDIAドライバーがインストールされていない可能性があります。'
            except Exception as e:
                info['error_message'] = f'nvidia-smiの実行中にエラー: {str(e)}'
    except Exception as e:
        info['error_message'] = f'診断中にエラー: {str(e)}'
    
    return info


def get_gpu_info():
    """
    GPU情報を取得
    
    Returns:
        dict: GPU情報（名前、メモリなど）
    """
    if not torch.cuda.is_available():
        return None
    
    return {
        'device_name': torch.cuda.get_device_name(0),
        'device_count': torch.cuda.device_count(),
        'memory_total': torch.cuda.get_device_properties(0).total_memory / (1024**3),  # GB
    }


def generate_private_keys_batch(batch_size: int, device='cuda'):
    """
    GPUでバッチ単位で秘密鍵を生成
    
    Args:
        batch_size: バッチサイズ
        device: デバイス（'cuda' または 'cpu'）
    
    Returns:
        torch.Tensor: [batch_size, 32] の秘密鍵テンソル
    """
    # CPUで暗号学的に安全な乱数を生成してからGPUに転送
    # 注意: GPU上での乱数生成は暗号学的に安全ではないため、CPUで生成
    private_keys = torch.randint(0, 256, (batch_size, 32), dtype=torch.uint8, device='cpu')
    # より安全な乱数生成（CPU上で）
    for i in range(batch_size):
        private_keys[i] = torch.tensor(list(secrets.token_bytes(32)), dtype=torch.uint8)
    
    return private_keys.to(device)


def private_key_to_public_key_cpu(private_key_bytes: bytes, compressed: bool = False):
    """
    CPUで秘密鍵から公開鍵を導出（secp256k1）
    この関数は個別の秘密鍵に対して呼び出されます
    
    Args:
        private_key_bytes: 32バイトの秘密鍵
        compressed: 圧縮公開鍵を使用するか
    
    Returns:
        bytes: 公開鍵
    """
    sk = SigningKey.from_string(private_key_bytes, curve=SECP256k1)
    vk = sk.get_verifying_key()
    
    point = vk.pubkey.point
    x = point.x()
    y = point.y()
    
    x_bytes = x.to_bytes(32, byteorder='big')
    y_bytes = y.to_bytes(32, byteorder='big')
    
    if compressed:
        prefix = b'\x02' if (y % 2 == 0) else b'\x03'
        pub_key_bytes = prefix + x_bytes
    else:
        pub_key_bytes = b'\x04' + x_bytes + y_bytes
    
    return pub_key_bytes


def hash160_gpu(public_keys: torch.Tensor, device='cuda'):
    """
    GPUでバッチ単位でHash160（SHA256 → RIPEMD160）を計算
    
    Args:
        public_keys: [batch_size, key_length] の公開鍵テンソル
        device: デバイス
    
    Returns:
        torch.Tensor: [batch_size, 20] のHash160結果
    """
    batch_size = public_keys.shape[0]
    
    # SHA256をGPUで計算
    # PyTorchにはSHA256が直接ないため、CPUで計算する必要がある
    # ただし、バッチ処理で並列化できる
    hash160_results = torch.zeros((batch_size, 20), dtype=torch.uint8, device='cpu')
    
    # CPUで並列処理（マルチプロセスまたはベクトル化）
    public_keys_cpu = public_keys.cpu().numpy()
    
    for i in range(batch_size):
        pub_key_bytes = bytes(public_keys_cpu[i].tolist())
        sha256_hash = hashlib.sha256(pub_key_bytes).digest()
        ripemd160 = RIPEMD160.new()
        ripemd160.update(sha256_hash)
        hash160_results[i] = torch.tensor(list(ripemd160.digest()), dtype=torch.uint8)
    
    return hash160_results.to(device)


def base58check_encode_batch(hash160_batch: torch.Tensor):
    """
    バッチ単位でBase58Checkエンコード（CPUで処理）
    
    Args:
        hash160_batch: [batch_size, 20] のHash160テンソル
    
    Returns:
        list: Base58Checkエンコードされたアドレスのリスト
    """
    batch_size = hash160_batch.shape[0]
    addresses = []
    
    hash160_batch_cpu = hash160_batch.cpu().numpy()
    
    for i in range(batch_size):
        hash160_bytes = bytes(hash160_batch_cpu[i].tolist())
        address = base58check_encode_single(b'\x00', hash160_bytes)
        addresses.append(address)
    
    return addresses


def base58check_encode_single(version: bytes, payload: bytes) -> str:
    """
    単一のBase58Checkエンコード
    
    Args:
        version: バージョンバイト
        payload: ペイロード
    
    Returns:
        str: Base58Checkエンコードされた文字列
    """
    data = version + payload
    checksum = hashlib.sha256(hashlib.sha256(data).digest()).digest()[:4]
    return base58.b58encode(data + checksum).decode('ascii')


def private_key_to_address_batch_gpu(private_keys: torch.Tensor, compressed: bool = False, device='cuda'):
    """
    GPUでバッチ単位でBitcoinアドレスを生成
    
    Args:
        private_keys: [batch_size, 32] の秘密鍵テンソル
        compressed: 圧縮公開鍵を使用するか
        device: デバイス
    
    Returns:
        list: Bitcoinアドレスのリスト
    """
    batch_size = private_keys.shape[0]
    addresses = []
    
    # CPUに転送して処理（公開鍵導出はCPUで行う）
    private_keys_cpu = private_keys.cpu()
    
    for i in range(batch_size):
        private_key_bytes = bytes(private_keys_cpu[i].numpy().tolist())
        
        # 公開鍵導出（CPU）
        public_key = private_key_to_public_key_cpu(private_key_bytes, compressed=compressed)
        
        # Hash160（CPU）
        sha256_hash = hashlib.sha256(public_key).digest()
        ripemd160 = RIPEMD160.new()
        ripemd160.update(sha256_hash)
        hash160_bytes = ripemd160.digest()
        
        # Base58Checkエンコード（CPU）
        address = base58check_encode_single(b'\x00', hash160_bytes)
        addresses.append(address)
    
    return addresses


def private_key_to_wif(private_key: bytes, compressed: bool = False, testnet: bool = False) -> str:
    """
    秘密鍵をWIF形式に変換（CPU版と同じ）
    """
    version = b'\xef' if testnet else b'\x80'
    data = version + private_key
    
    if compressed:
        data += b'\x01'
    
    checksum = hashlib.sha256(hashlib.sha256(data).digest()).digest()[:4]
    return base58.b58encode(data + checksum).decode('ascii')

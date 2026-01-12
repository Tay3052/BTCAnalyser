"""
Bitcoin Legacy Address (P2PKH) 生成ユーティリティ
"""
import hashlib
import secrets
from Crypto.Hash import RIPEMD160
import base58
from ecdsa import SigningKey, SECP256k1


def generate_private_key():
    """
    暗号学的に安全な32バイト（256bit）の秘密鍵を生成
    
    Returns:
        bytes: 32バイトの秘密鍵
    """
    return secrets.token_bytes(32)


def private_key_to_public_key(private_key: bytes, compressed: bool = False):
    """
    秘密鍵から公開鍵を導出（secp256k1）
    
    Args:
        private_key: 32バイトの秘密鍵
        compressed: Trueの場合、圧縮公開鍵（33バイト）、Falseの場合、非圧縮公開鍵（65バイト）
    
    Returns:
        bytes: 公開鍵
    """
    # ecdsaライブラリを使用
    sk = SigningKey.from_string(private_key, curve=SECP256k1)
    vk = sk.get_verifying_key()
    
    # 公開鍵の座標を取得
    point = vk.pubkey.point
    x = point.x()
    y = point.y()
    
    # 座標を32バイトのバイト列に変換
    x_bytes = x.to_bytes(32, byteorder='big')
    y_bytes = y.to_bytes(32, byteorder='big')
    
    if compressed:
        # 圧縮公開鍵: 0x02 or 0x03 + x座標（32バイト）
        # y座標が偶数の場合は0x02、奇数の場合は0x03
        prefix = b'\x02' if (y % 2 == 0) else b'\x03'
        pub_key_bytes = prefix + x_bytes
    else:
        # 非圧縮公開鍵: 0x04 + x座標（32バイト）+ y座標（32バイト）
        pub_key_bytes = b'\x04' + x_bytes + y_bytes
    
    return pub_key_bytes


def hash160(data: bytes) -> bytes:
    """
    SHA256の後にRIPEMD160を適用（Hash160）
    
    Args:
        data: ハッシュ化するデータ
    
    Returns:
        bytes: 20バイトのハッシュ値
    """
    sha256_hash = hashlib.sha256(data).digest()
    ripemd160 = RIPEMD160.new()
    ripemd160.update(sha256_hash)
    return ripemd160.digest()


def base58check_encode(version: bytes, payload: bytes) -> str:
    """
    Base58Checkエンコード
    
    Args:
        version: バージョンバイト（Legacyアドレスの場合は0x00）
        payload: エンコードするデータ（Hash160）
    
    Returns:
        str: Base58Checkエンコードされた文字列
    """
    # バージョンバイト + ペイロード
    data = version + payload
    
    # チェックサム計算（SHA256を2回適用し、最初の4バイトを取得）
    checksum = hashlib.sha256(hashlib.sha256(data).digest()).digest()[:4]
    
    # データ + チェックサムをBase58エンコード
    return base58.b58encode(data + checksum).decode('ascii')


def private_key_to_wif(private_key: bytes, compressed: bool = False, testnet: bool = False) -> str:
    """
    秘密鍵をWIF（Wallet Import Format）形式に変換
    
    Args:
        private_key: 32バイトの秘密鍵
        compressed: 圧縮公開鍵を使用するか
        testnet: テストネットかどうか
    
    Returns:
        str: WIF形式の秘密鍵
    """
    # バージョンバイト
    # メインネット: 0x80, テストネット: 0xef
    version = b'\xef' if testnet else b'\x80'
    
    # バージョン + 秘密鍵
    data = version + private_key
    
    # 圧縮公開鍵を使用する場合は0x01を追加
    if compressed:
        data += b'\x01'
    
    # チェックサム計算
    checksum = hashlib.sha256(hashlib.sha256(data).digest()).digest()[:4]
    
    # Base58エンコード
    return base58.b58encode(data + checksum).decode('ascii')


def private_key_to_address(private_key: bytes, compressed: bool = False) -> str:
    """
    秘密鍵からBitcoin Legacyアドレス（P2PKH）を生成
    
    Args:
        private_key: 32バイトの秘密鍵
        compressed: 圧縮公開鍵を使用するか（デフォルト: False）
    
    Returns:
        str: Bitcoin Legacyアドレス（1始まり）
    """
    # 1. 公開鍵導出
    public_key = private_key_to_public_key(private_key, compressed=compressed)
    
    # 2. Hash160（SHA256 → RIPEMD160）
    hash160_bytes = hash160(public_key)
    
    # 3. Base58Checkエンコード（バージョンバイト0x00）
    address = base58check_encode(b'\x00', hash160_bytes)
    
    return address

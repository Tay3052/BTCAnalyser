"""
Bitcoin Vanity Address Generator のテストコード
"""
import unittest
import os
import sys

# 親ディレクトリをパスに追加
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from btc_utils import (
    generate_private_key,
    private_key_to_public_key,
    hash160,
    base58check_encode,
    private_key_to_wif,
    private_key_to_address
)


class TestBTCUtils(unittest.TestCase):
    """Bitcoinユーティリティ関数のテスト"""
    
    def test_generate_private_key(self):
        """秘密鍵生成のテスト"""
        key = generate_private_key()
        self.assertEqual(len(key), 32, "秘密鍵は32バイトである必要があります")
        
        # 複数回生成して異なる値が生成されることを確認
        key2 = generate_private_key()
        self.assertNotEqual(key, key2, "異なる秘密鍵が生成される必要があります")
    
    def test_private_key_to_public_key(self):
        """公開鍵導出のテスト"""
        private_key = generate_private_key()
        
        # 非圧縮公開鍵
        pub_key_uncompressed = private_key_to_public_key(private_key, compressed=False)
        self.assertEqual(len(pub_key_uncompressed), 65, "非圧縮公開鍵は65バイトである必要があります")
        self.assertEqual(pub_key_uncompressed[0], 0x04, "非圧縮公開鍵は0x04で始まる必要があります")
        
        # 圧縮公開鍵
        pub_key_compressed = private_key_to_public_key(private_key, compressed=True)
        self.assertEqual(len(pub_key_compressed), 33, "圧縮公開鍵は33バイトである必要があります")
        self.assertIn(pub_key_compressed[0], [0x02, 0x03], "圧縮公開鍵は0x02または0x03で始まる必要があります")
    
    def test_hash160(self):
        """Hash160のテスト"""
        test_data = b"test data"
        result = hash160(test_data)
        
        self.assertEqual(len(result), 20, "Hash160の結果は20バイトである必要があります")
        
        # 同じ入力に対して同じ結果が得られることを確認
        result2 = hash160(test_data)
        self.assertEqual(result, result2, "同じ入力に対して同じハッシュが得られる必要があります")
    
    def test_base58check_encode(self):
        """Base58Checkエンコードのテスト"""
        version = b'\x00'
        payload = b'\x00' * 20  # 20バイトのゼロ
        
        encoded = base58check_encode(version, payload)
        
        self.assertIsInstance(encoded, str, "Base58Checkエンコードの結果は文字列である必要があります")
        self.assertTrue(len(encoded) > 0, "エンコード結果は空であってはいけません")
        
        # 既知の値でテスト（Bitcoinアドレス "1111111111111111111114oLvT2" は20バイトのゼロ）
        # 注意: これは簡易テストです
    
    def test_private_key_to_wif(self):
        """WIF変換のテスト"""
        private_key = generate_private_key()
        
        # メインネット、非圧縮
        wif = private_key_to_wif(private_key, compressed=False, testnet=False)
        self.assertTrue(wif.startswith('5') or wif.startswith('K') or wif.startswith('L'), 
                       "メインネットのWIFは5, K, またはLで始まる必要があります")
        
        # テストネット、非圧縮
        wif_testnet = private_key_to_wif(private_key, compressed=False, testnet=True)
        self.assertTrue(wif_testnet.startswith('9') or wif_testnet.startswith('c'), 
                       "テストネットのWIFは9またはcで始まる必要があります")
    
    def test_private_key_to_address(self):
        """アドレス生成のテスト"""
        private_key = generate_private_key()
        
        address = private_key_to_address(private_key, compressed=False)
        
        # Legacyアドレスは1で始まる
        self.assertTrue(address.startswith('1'), "Legacyアドレスは1で始まる必要があります")
        
        # Base58文字セットに含まれる文字のみ
        base58_chars = set('123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz')
        self.assertTrue(all(c in base58_chars for c in address), 
                       "アドレスはBase58文字セットのみを含む必要があります")
        
        # アドレス長は26-35文字
        self.assertGreaterEqual(len(address), 26, "アドレス長は26文字以上である必要があります")
        self.assertLessEqual(len(address), 35, "アドレス長は35文字以下である必要があります")
        
        # 同じ秘密鍵から同じアドレスが生成されることを確認
        address2 = private_key_to_address(private_key, compressed=False)
        self.assertEqual(address, address2, "同じ秘密鍵から同じアドレスが生成される必要があります")


if __name__ == '__main__':
    unittest.main()

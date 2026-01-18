#!/usr/bin/env python3
"""
Bluetooth Keeper - Bluetoothスピーカー接続維持アプリ
極小音量で音を流し続けることで、自動切断を防止する
"""

import argparse
import os
import subprocess
import sys
import threading
from pathlib import Path
from typing import Optional

import numpy as np
import pystray
import sounddevice as sd
import yaml
from PIL import Image, ImageDraw


# デフォルト設定
DEFAULT_CONFIG = {
    "audio": {
        "volume": -60,
        "frequency": 1000,
        "wave_type": "noise",
        "device_id": None,
        "sample_rate": 44100,
        "buffer_size": 512,
    }
}


def get_config_path() -> Path:
    """設定ファイルのパスを取得"""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent / "config.yaml"
    return Path(__file__).parent / "config.yaml"


class AudioGenerator:
    """音声生成クラス - NumPy配列を再利用してメモリ効率を向上"""

    def __init__(
        self,
        wave_type: str,
        frequency: float,
        sample_rate: int,
        buffer_size: int,
        volume_db: float,
    ):
        self.wave_type = wave_type
        self.frequency = frequency
        self.sample_rate = sample_rate
        self.buffer_size = buffer_size
        self.volume = self._db_to_amplitude(volume_db)
        self.phase = 0.0

        # バッファを事前に確保（メモリアロケーション削減）
        self._buffer = np.zeros(buffer_size, dtype=np.float32)

        # ノイズ用の固定シード乱数生成器（再現性のため）
        self._rng = np.random.default_rng(seed=42)

        # 超低周波の場合は周波数を20Hzに設定
        if wave_type == "lowfreq":
            self.frequency = 20.0

    @staticmethod
    def _db_to_amplitude(db: float) -> float:
        """dBを振幅に変換"""
        return 10 ** (db / 20)

    def generate(self) -> np.ndarray:
        """音声データを生成"""
        if self.wave_type == "noise":
            return self._generate_noise()
        elif self.wave_type == "sine":
            return self._generate_sine()
        elif self.wave_type == "lowfreq":
            return self._generate_sine()
        else:
            return self._generate_noise()

    def _generate_noise(self) -> np.ndarray:
        """ホワイトノイズを生成"""
        noise = self._rng.standard_normal(self.buffer_size).astype(np.float32)
        np.multiply(noise, self.volume, out=self._buffer)
        return self._buffer

    def _generate_sine(self) -> np.ndarray:
        """正弦波を生成"""
        t = np.arange(self.buffer_size) / self.sample_rate + self.phase
        np.sin(2 * np.pi * self.frequency * t, out=self._buffer)
        self._buffer *= self.volume
        self.phase += self.buffer_size / self.sample_rate
        # 位相のオーバーフロー防止
        if self.phase > 1.0:
            self.phase -= 1.0
        return self._buffer


class BluetoothKeeper:
    """メインアプリケーションクラス"""

    def __init__(self, config_path: Optional[Path] = None):
        self.config_path = config_path or get_config_path()
        self.config = self._load_config()
        self.stream: Optional[sd.OutputStream] = None
        self.generator: Optional[AudioGenerator] = None
        self.enabled = True
        self._lock = threading.Lock()

    def _load_config(self) -> dict:
        """設定ファイルを読み込む。エラー時はデフォルト値を使用"""
        config = {"audio": DEFAULT_CONFIG["audio"].copy()}

        if self.config_path.exists():
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    user_config = yaml.safe_load(f)
                if user_config and "audio" in user_config:
                    config["audio"].update(user_config["audio"])
            except Exception:
                pass

        return config

    def reload_config(self) -> None:
        """設定ファイルを再読み込みして適用"""
        with self._lock:
            was_enabled = self.enabled and self.stream is not None
            if was_enabled:
                self._stop_audio()
            self.config = self._load_config()
            if was_enabled:
                self._start_audio()

    def _audio_callback(
        self, outdata: np.ndarray, frames: int, time_info, status
    ) -> None:
        """オーディオコールバック - 最小限の処理で効率化"""
        if self.generator and self.enabled:
            audio_data = self.generator.generate()
            outdata[:, 0] = audio_data
        else:
            outdata.fill(0)

    def _start_audio(self) -> None:
        """音声出力を開始（内部用）"""
        if self.stream is not None:
            return

        audio_config = self.config["audio"]

        self.generator = AudioGenerator(
            wave_type=audio_config["wave_type"],
            frequency=audio_config["frequency"],
            sample_rate=audio_config["sample_rate"],
            buffer_size=audio_config["buffer_size"],
            volume_db=audio_config["volume"],
        )

        device_id = audio_config["device_id"]

        self.stream = sd.OutputStream(
            samplerate=audio_config["sample_rate"],
            blocksize=audio_config["buffer_size"],
            device=device_id,
            channels=1,
            dtype=np.float32,
            callback=self._audio_callback,
        )
        self.stream.start()

    def _stop_audio(self) -> None:
        """音声出力を停止（内部用）"""
        if self.stream:
            try:
                self.stream.stop()
                self.stream.close()
            except Exception:
                pass
            self.stream = None
            self.generator = None

    def start(self) -> None:
        """音声出力を開始"""
        with self._lock:
            self.enabled = True
            self._start_audio()

    def stop(self) -> None:
        """音声出力を停止"""
        with self._lock:
            self._stop_audio()

    def toggle(self) -> bool:
        """有効/無効を切り替え。新しい状態を返す"""
        with self._lock:
            if self.enabled and self.stream is not None:
                self._stop_audio()
                self.enabled = False
            else:
                self.enabled = True
                self._start_audio()
            return self.enabled

    def is_enabled(self) -> bool:
        """現在有効かどうかを返す"""
        return self.enabled and self.stream is not None


def create_icon_image(enabled: bool) -> Image.Image:
    """タスクトレイ用アイコンを生成"""
    size = 64
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)

    # 背景円
    bg_color = (34, 139, 34) if enabled else (128, 128, 128)  # 緑 or グレー
    draw.ellipse([4, 4, size - 4, size - 4], fill=bg_color)

    # スピーカーアイコン風の図形
    draw.polygon([(18, 24), (28, 24), (38, 16), (38, 48), (28, 40), (18, 40)], fill="white")

    # 音波（有効時のみ）
    if enabled:
        draw.arc([40, 20, 52, 44], -60, 60, fill="white", width=3)
        draw.arc([46, 16, 62, 48], -60, 60, fill="white", width=3)

    return image


class TrayApp:
    """タスクトレイアプリケーション"""

    def __init__(self, config_path: Optional[Path] = None):
        self.keeper = BluetoothKeeper(config_path=config_path)
        self.icon: Optional[pystray.Icon] = None

    def _update_icon(self) -> None:
        """アイコンを現在の状態に更新"""
        if self.icon:
            self.icon.icon = create_icon_image(self.keeper.is_enabled())

    def _on_open_config(self, icon, item) -> None:
        """設定ファイルを開く"""
        config_path = self.keeper.config_path
        if sys.platform == "win32":
            os.startfile(config_path)
        elif sys.platform == "darwin":
            subprocess.run(["open", config_path])
        else:
            subprocess.run(["xdg-open", config_path])

    def _on_reload_config(self, icon, item) -> None:
        """設定を再読み込み"""
        self.keeper.reload_config()
        self._update_icon()

    def _on_toggle(self, icon, item) -> None:
        """有効/無効を切り替え"""
        self.keeper.toggle()
        self._update_icon()

    def _on_quit(self, icon, item) -> None:
        """終了"""
        self.keeper.stop()
        icon.stop()

    def _get_toggle_text(self, item) -> str:
        """トグルメニューのテキストを取得"""
        return "Disable" if self.keeper.is_enabled() else "Enable"

    def run(self) -> None:
        """タスクトレイアプリを起動"""
        # 音声出力を開始
        self.keeper.start()

        # メニューを作成
        menu = pystray.Menu(
            pystray.MenuItem("Open Config", self._on_open_config),
            pystray.MenuItem("Reload Config", self._on_reload_config),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(
                self._get_toggle_text,
                self._on_toggle,
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Quit", self._on_quit),
        )

        # アイコンを作成
        self.icon = pystray.Icon(
            name="BluetoothKeeper",
            icon=create_icon_image(True),
            title="Bluetooth Keeper",
            menu=menu,
        )

        # 実行（ブロッキング）
        self.icon.run()


def list_devices() -> None:
    """利用可能なオーディオデバイスを一覧表示"""
    print("Available audio devices:")
    print("-" * 60)
    devices = sd.query_devices()
    for i, device in enumerate(devices):
        if device["max_output_channels"] > 0:
            default_marker = ""
            if i == sd.default.device[1]:
                default_marker = " [DEFAULT]"
            print(f"  ID {i}: {device['name']}{default_marker}")
    print("-" * 60)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Bluetooth Keeper - Bluetoothスピーカー接続維持アプリ"
    )
    parser.add_argument(
        "--list-devices",
        action="store_true",
        help="利用可能なオーディオデバイスを一覧表示",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=None,
        help="設定ファイルのパス（デフォルト: config.yaml）",
    )

    args = parser.parse_args()

    if args.list_devices:
        list_devices()
        return

    # タスクトレイアプリとして起動
    app = TrayApp(config_path=args.config)
    app.run()


if __name__ == "__main__":
    main()

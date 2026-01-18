# Bluetooth Keeper

Bluetoothスピーカーの自動切断を防止するための常駐アプリです。
極小音量で音を流し続けることで、PCとBluetoothスピーカーの接続を維持します。

## 機能

- 極小音量（人間の耳にはほぼ聞こえないレベル）で連続的に音声を出力
- ホワイトノイズ、正弦波、超低周波から選択可能
- 設定ファイルで音量・デバイス・音の種類をカスタマイズ
- Windows起動時の自動起動に対応
- 低CPU・低メモリで長時間稼働

## 動作環境

- Windows 10/11 (64bit)
- Python 3.9以上

## インストール

```bash
uv sync
```

## 使い方

### 基本的な起動

```bash
uv run python main.py
```

停止するには `Ctrl+C` を押してください。

### デバイス一覧の表示

```bash
uv run python main.py --list-devices
```

出力例:
```
Available audio devices:
------------------------------------------------------------
  ID 0: Microsoft Sound Mapper - Output
  ID 1: Speakers (Realtek Audio) [DEFAULT]
  ID 2: Bluetooth Speaker
------------------------------------------------------------
```

### 設定ファイルの指定

```bash
uv run python main.py --config /path/to/config.yaml
```

## 設定

`config.yaml` を編集して動作をカスタマイズできます。

```yaml
audio:
  volume: -100          # 音量 (dB): 0でフル音量、-80でほぼ無音
  frequency: 1000      # 周波数 (Hz): 正弦波モードで使用
  wave_type: "noise"   # "noise" / "sine" / "lowfreq"
  device_id: null      # デバイスID (null=自動選択)
  sample_rate: 44100   # サンプリングレート
  buffer_size: 512     # バッファサイズ
```

### 音の種類

| wave_type | 説明 |
|-----------|------|
| `noise` | ホワイトノイズ（推奨） |
| `sine` | 正弦波（frequencyで周波数指定） |
| `lowfreq` | 超低周波（20Hz） |

### 音量の目安

| dB | 説明 |
|----|------|
| -60 | 極小音量（推奨） |
| -70 | ほぼ無音 |
| -80 | 完全に聞こえない |

## Windows自動起動

### 登録

```bash
uv run python install_startup.py install
```

### 解除

```bash
uv run python install_startup.py uninstall
```

### 状態確認

```bash
uv run python install_startup.py status
```

## EXEファイルの作成

PyInstallerで単一のEXEファイルを作成できます。

```bash
uv sync --group build
uv run pyinstaller --onefile --noconsole main.py --name BluetoothKeeper
```

生成されたEXEは `dist/BluetoothKeeper.exe` に出力されます。

## トラブルシューティング

### 音が聞こえる場合

`config.yaml` の `volume` を `-70` 〜 `-80` に下げてください。

### デバイスが見つからない場合

1. `python main.py --list-devices` でデバイス一覧を確認
2. `config.yaml` の `device_id` を `null` にして自動検出

### CPU負荷が高い場合

`config.yaml` の `buffer_size` を `1024` または `2048` に増やしてください。

### Bluetoothスピーカーに出力されない場合

1. Bluetoothスピーカーが接続されていることを確認
2. `--list-devices` でBluetoothスピーカーのIDを確認
3. `config.yaml` の `device_id` にそのIDを設定

## ライセンス

MIT License

"""設定値の集約。"""
import os

from dotenv import load_dotenv

load_dotenv()

SLACK_BOT_TOKEN = os.environ["SLACK_BOT_TOKEN"]
SLACK_APP_TOKEN = os.environ["SLACK_APP_TOKEN"]

# タイマー設定(分)
WORK_MINUTES = 25
BREAK_MINUTES = 5

# 表示更新間隔(秒)
UPDATE_INTERVAL_NORMAL = 60   # 通常時
UPDATE_INTERVAL_FAST = 15     # 残り FAST_THRESHOLD 秒以下のとき
FAST_THRESHOLD = 120          # 高頻度更新に切り替える残り秒数

# ワーカースレッドのループ間隔(秒)
TICK_INTERVAL = 2

# プログレスバーの長さ(文字数)
BAR_LENGTH = 12

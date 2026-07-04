"""ポモドーロの状態管理とワーカースレッド。"""
import threading
import time

from slack_sdk.errors import SlackApiError

import blocks
import config

STATE_IDLE = "idle"
STATE_RUNNING = "running"
STATE_PAUSED = "paused"

TYPE_WORK = "work"
TYPE_BREAK = "break"


class PomodoroSession:
    """1セッション分の状態。同時セッションは1つに制限する。"""

    def __init__(self, client):
        self.client = client
        self.lock = threading.Lock()
        self.state = STATE_IDLE
        self.session_type = TYPE_WORK
        self.total_seconds = config.WORK_MINUTES * 60
        self.end_at = None            # running 時の終了予定 epoch 秒
        self.remaining_paused = None  # paused 時の残り秒(確定値)
        self.channel = None
        self.ts = None                # タイマーメッセージの ts
        self.user_id = None           # 終了通知でメンションする相手
        self.pomodoro_count = 0
        self._last_render = 0.0

    # ---- 表示 ----------------------------------------------------------

    def _current_blocks(self) -> list:
        if self.state == STATE_RUNNING:
            remaining = int(self.end_at - time.time())
            return blocks.running_blocks(
                self.session_type, remaining, self.total_seconds, self.pomodoro_count
            )
        if self.state == STATE_PAUSED:
            return blocks.paused_blocks(
                self.session_type, self.remaining_paused, self.total_seconds, self.pomodoro_count
            )
        return blocks.idle_blocks(self.pomodoro_count)

    def render(self, blocks_override: list | None = None) -> None:
        """タイマーメッセージを chat.update で書き換える。lock 取得済みで呼ぶこと。"""
        if not self.channel or not self.ts:
            return
        body = blocks_override if blocks_override is not None else self._current_blocks()
        try:
            self.client.chat_update(
                channel=self.channel,
                ts=self.ts,
                text="ポモドーロタイマー",
                blocks=body,
            )
            self._last_render = time.time()
        except SlackApiError as e:
            error = e.response.get("error", "")
            if error == "message_not_found":
                # メッセージが消されていたら新規投稿して ts を差し替える
                res = self.client.chat_postMessage(
                    channel=self.channel,
                    text="ポモドーロタイマー",
                    blocks=body,
                )
                self.ts = res["ts"]
            elif error == "ratelimited":
                retry_after = int(e.response.headers.get("Retry-After", 5))
                self._last_render = time.time() + retry_after
            # それ以外は次の tick に任せる

    # ---- 操作(ハンドラから呼ぶ) --------------------------------------

    def post_panel(self, channel: str, user_id: str, minutes: int | None = None) -> None:
        """/pomo: タイマーメッセージを新規投稿する。"""
        with self.lock:
            self.state = STATE_IDLE
            self.session_type = TYPE_WORK
            self.total_seconds = (minutes or config.WORK_MINUTES) * 60
            self.end_at = None
            self.remaining_paused = None
            self.channel = channel
            self.user_id = user_id
            res = self.client.chat_postMessage(
                channel=channel,
                text="ポモドーロタイマー",
                blocks=blocks.idle_blocks(self.pomodoro_count),
            )
            self.ts = res["ts"]

    def start(self, session_type: str = TYPE_WORK) -> None:
        with self.lock:
            self.session_type = session_type
            if session_type == TYPE_WORK and self.total_seconds != config.WORK_MINUTES * 60:
                pass  # /pomo で分数指定があればそれを維持
            elif session_type == TYPE_WORK:
                self.total_seconds = config.WORK_MINUTES * 60
            else:
                self.total_seconds = config.BREAK_MINUTES * 60
            self.end_at = time.time() + self.total_seconds
            self.remaining_paused = None
            self.state = STATE_RUNNING
            self.render()

    def pause(self) -> None:
        with self.lock:
            if self.state != STATE_RUNNING:
                return
            self.remaining_paused = max(0, int(self.end_at - time.time()))
            self.state = STATE_PAUSED
            self.render()

    def resume(self) -> None:
        with self.lock:
            if self.state != STATE_PAUSED:
                return
            self.end_at = time.time() + self.remaining_paused
            self.remaining_paused = None
            self.state = STATE_RUNNING
            self.render()

    def reset(self) -> None:
        with self.lock:
            self.state = STATE_IDLE
            self.session_type = TYPE_WORK
            self.total_seconds = config.WORK_MINUTES * 60
            self.end_at = None
            self.remaining_paused = None
            self.render()

    # ---- ワーカースレッド ----------------------------------------------

    def _finish(self) -> None:
        """時間切れ処理。lock 取得済みで呼ぶこと。"""
        finished_type = self.session_type
        if finished_type == TYPE_WORK:
            self.pomodoro_count += 1
            final = blocks.work_done_blocks(self.pomodoro_count)
            notice = f"<@{self.user_id}> 🍅 {self.total_seconds // 60}分の作業が完了しました!"
        else:
            final = blocks.break_done_blocks(self.pomodoro_count)
            notice = f"<@{self.user_id}> ☕ 休憩終了です。作業に戻りましょう"
        self.state = STATE_IDLE
        self.end_at = None
        self.total_seconds = config.WORK_MINUTES * 60
        self.render(blocks_override=final)
        # chat.update だけでは通知が飛ばないため、別途メンション付きで投稿する
        try:
            self.client.chat_postMessage(channel=self.channel, text=notice)
        except SlackApiError:
            pass

    def worker_loop(self) -> None:
        """数秒間隔で起き、表示更新と終了判定を行う。デーモンスレッドで回す。"""
        while True:
            time.sleep(config.TICK_INTERVAL)
            with self.lock:
                if self.state != STATE_RUNNING:
                    continue
                now = time.time()
                remaining = self.end_at - now
                if remaining <= 0:
                    self._finish()
                    continue
                interval = (
                    config.UPDATE_INTERVAL_FAST
                    if remaining <= config.FAST_THRESHOLD
                    else config.UPDATE_INTERVAL_NORMAL
                )
                if now - self._last_render >= interval:
                    self.render()

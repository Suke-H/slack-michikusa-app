"""Block Kit の組み立て。状態を受け取り blocks のリストを返す純粋関数のみ。"""
import config


def _mmss(seconds: int) -> str:
    seconds = max(0, int(seconds))
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


def _progress_bar(remaining: int, total: int) -> str:
    if total <= 0:
        return "░" * config.BAR_LENGTH
    elapsed_ratio = 1 - (max(0, remaining) / total)
    filled = round(elapsed_ratio * config.BAR_LENGTH)
    filled = min(config.BAR_LENGTH, max(0, filled))
    return "█" * filled + "░" * (config.BAR_LENGTH - filled)


def _context(pomodoro_count: int) -> dict:
    tomatoes = "🍅" * pomodoro_count if pomodoro_count else "まだありません"
    return {
        "type": "context",
        "elements": [
            {"type": "mrkdwn", "text": f"本日の完了: {tomatoes}"},
        ],
    }


def _button(text: str, action_id: str, style: str | None = None) -> dict:
    btn = {
        "type": "button",
        "text": {"type": "plain_text", "text": text, "emoji": True},
        "action_id": action_id,
    }
    if style:
        btn["style"] = style
    return btn


def idle_blocks(pomodoro_count: int) -> list:
    return [
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"🍅 *ポモドーロタイマー*\n準備完了です({config.WORK_MINUTES}分)",
            },
        },
        _context(pomodoro_count),
        {
            "type": "actions",
            "elements": [_button("▶ 開始", "pomo_start", "primary")],
        },
    ]


def running_blocks(session_type: str, remaining: int, total: int, pomodoro_count: int) -> list:
    title = "🍅 *作業中*" if session_type == "work" else "☕ *休憩中*"
    bar = _progress_bar(remaining, total)
    return [
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"{title}\n`{bar}` 残り *{_mmss(remaining)}*",
            },
        },
        _context(pomodoro_count),
        {
            "type": "actions",
            "elements": [
                _button("⏸ 一時停止", "pomo_pause"),
                _button("⏹ リセット", "pomo_reset", "danger"),
            ],
        },
    ]


def paused_blocks(session_type: str, remaining: int, total: int, pomodoro_count: int) -> list:
    title = "🍅 作業" if session_type == "work" else "☕ 休憩"
    bar = _progress_bar(remaining, total)
    return [
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"⏸ *一時停止中*({title})\n`{bar}` 残り *{_mmss(remaining)}*",
            },
        },
        _context(pomodoro_count),
        {
            "type": "actions",
            "elements": [
                _button("▶ 再開", "pomo_resume", "primary"),
                _button("⏹ リセット", "pomo_reset", "danger"),
            ],
        },
    ]


def work_done_blocks(pomodoro_count: int) -> list:
    return [
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"✅ *{config.WORK_MINUTES}分完了!* お疲れさまでした",
            },
        },
        _context(pomodoro_count),
        {
            "type": "actions",
            "elements": [
                _button(f"☕ 休憩を開始({config.BREAK_MINUTES}分)", "pomo_break", "primary"),
                _button("▶ 次の作業へ", "pomo_start"),
            ],
        },
    ]


def break_done_blocks(pomodoro_count: int) -> list:
    return [
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": "🔔 *休憩終了です*",
            },
        },
        _context(pomodoro_count),
        {
            "type": "actions",
            "elements": [
                _button("▶ 作業を再開", "pomo_start", "primary"),
            ],
        },
    ]

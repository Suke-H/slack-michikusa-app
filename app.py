"""エントリーポイント。Bolt の初期化・ハンドラ登録・Socket Mode 起動のみ。"""
import threading

from slack_bolt import App
from slack_bolt.adapter.socket_mode import SocketModeHandler

import config
import timer

app = App(token=config.SLACK_BOT_TOKEN)
session = timer.PomodoroSession(app.client)


@app.command("/pomo")
def handle_pomo(ack, command):
    ack()
    minutes = None
    arg = (command.get("text") or "").strip()
    if arg.isdigit():
        minutes = max(1, min(120, int(arg)))
    session.post_panel(
        channel=command["channel_id"],
        user_id=command["user_id"],
        minutes=minutes,
    )


@app.action("pomo_start")
def handle_start(ack, body):
    ack()
    session.user_id = body["user"]["id"]
    session.start(timer.TYPE_WORK)


@app.action("pomo_break")
def handle_break(ack, body):
    ack()
    session.user_id = body["user"]["id"]
    session.start(timer.TYPE_BREAK)


@app.action("pomo_pause")
def handle_pause(ack):
    ack()
    session.pause()


@app.action("pomo_resume")
def handle_resume(ack):
    ack()
    session.resume()


@app.action("pomo_reset")
def handle_reset(ack):
    ack()
    session.reset()


if __name__ == "__main__":
    worker = threading.Thread(target=session.worker_loop, daemon=True)
    worker.start()
    SocketModeHandler(app, config.SLACK_APP_TOKEN).start()

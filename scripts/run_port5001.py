"""Run the app on port 5001 (5000 is taken by macOS AirPlay)."""
import app as app_module

app_module.socketio.run(app_module.app, debug=False, host="0.0.0.0", port=5001)

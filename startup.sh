#!/bin/bash
python bot.py &
exec uvicorn service:app --host 0.0.0.0 --port 8000

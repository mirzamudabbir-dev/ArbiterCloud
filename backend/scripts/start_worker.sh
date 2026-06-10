#!/bin/sh
exec rq worker --url "$REDIS_URL" optimizer validation calibration
